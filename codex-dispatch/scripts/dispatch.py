#!/usr/bin/env python3
"""Hand one bounded task to Codex, with hard limits enforced from outside.

  dispatch.py run <task-dir> [--max-tokens N] [--max-calls N] [--timeout SEC]
                             [--fix-rounds N] [--max-images N] [--effort medium]
                             [--weekly-stop PERCENT]
  dispatch.py report <task-dir>

<task-dir>/task.md      the brief (see templates/task.md)
<task-dir>/work/        the only place Codex may write
<task-dir>/check.sh     optional; runs OUTSIDE the Codex sandbox after each round.
                        Exit 0 = pass. Otherwise its last lines go back to Codex.
<task-dir>/feedback.md  optional wording for that message: {tail} {round} {rounds}
<task-dir>/runs/        event streams, last messages, summary.json

`codex exec` has no flag for a token, call or time limit, so this script watches
the session log and kills the process group when a limit is crossed. The log is
written after each call, so a run can overshoot by about one call.

--weekly-stop refuses to start when the last weekly usage Codex logged is at or
above PERCENT. That reading is only as fresh as your latest local Codex session.

Exit codes: 0 passed, 1 check still failing, 2 stopped by a limit, 3 codex failed,
4 not started because of --weekly-stop.
"""
import argparse, json, os, queue, signal, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SESSIONS = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
# Features a one-shot coding task does not need; each adds tool definitions to every call.
DISABLE = ["browser_use", "computer_use", "image_generation", "goals", "multi_agent",
           "plugins", "apps", "in_app_browser"]


def find_log(thread_id):
    return next(iter(SESSIONS.glob(f"*/*/*/*{thread_id}*.jsonl")), None)


def scan(path):
    """Cumulative usage of one session. A resumed session keeps the same log."""
    s = {"input": 0, "cached": 0, "output": 0, "calls": 0, "images": 0, "tool_calls": 0}
    last = None
    for line in open(path):
        try:
            o = json.loads(line)
        except ValueError:
            continue  # last line may be half-written
        p = o.get("payload") or {}
        t = p.get("type") or ""
        if t == "token_count":
            u = (p.get("info") or {}).get("total_token_usage")
            if u and u != last:
                last = u
                s["calls"] += 1
                s["input"], s["cached"], s["output"] = (
                    u.get("input_tokens", 0), u.get("cached_input_tokens", 0), u.get("output_tokens", 0))
        elif o.get("type") == "response_item":
            if t in ("function_call", "custom_tool_call"):
                s["tool_calls"] += 1
            elif t.endswith("_output"):
                s["images"] += line.count("data:image/")
    return s


def weekly_used():
    """Latest weekly usage percent in the local logs, or None. A window that has since reset is ignored."""
    logs = sorted(SESSIONS.glob("*/*/*/*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
    best = None
    for f in logs[:20]:
        for line in open(f):
            if '"rate_limits"' not in line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            for w in ((o.get("payload") or {}).get("rate_limits") or {}).values():
                if isinstance(w, dict) and w.get("window_minutes") == 10080:
                    if w.get("resets_at") and w["resets_at"] < time.time():
                        continue
                    at = o.get("timestamp", "")
                    if best is None or at > best[0]:
                        best = (at, w["used_percent"])
    return best[1] if best else None


def over_limit(s, a):
    if s["input"] > a.max_tokens:
        return f"tokens: {s['input']} > {a.max_tokens}"
    if s["calls"] > a.max_calls:
        return f"calls: {s['calls']} > {a.max_calls}"
    if s["images"] > a.max_images:
        return f"images: {s['images']} > {a.max_images}"
    return None


def stop(proc):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return  # already gone; macOS reports EPERM for an exited group
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            pass


def run_round(cmd, prompt, out, work, a, thread):
    t0 = time.time()
    log, killed, stats = (find_log(thread) if thread else None), None, {}
    with open(out / "events.jsonl", "w") as ev, open(out / "stderr.txt", "w") as err:
        proc = subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=err, text=True, start_new_session=True)
        lines = queue.Queue()

        def pump():
            for ln in proc.stdout:
                lines.put(ln)
            lines.put(None)
        threading.Thread(target=pump, daemon=True).start()
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        done = False
        while not (done and proc.poll() is not None):
            try:
                ln = lines.get(timeout=1)
                if ln is None:
                    done = True
                else:
                    ev.write(ln)
                    try:
                        o = json.loads(ln)
                    except ValueError:
                        o = {}
                    if o.get("type") == "thread.started":
                        thread = o["thread_id"]
                    continue
            except queue.Empty:
                pass
            log = log or (find_log(thread) if thread else None)
            if log:
                stats = scan(log)
                killed = over_limit(stats, a)
            if time.time() - t0 > a.timeout:
                killed = f"time: over {a.timeout}s"
            if killed:
                stop(proc)
                break
        proc.wait()
    log = log or (find_log(thread) if thread else None)
    if log:
        stats = scan(log)
    return {"thread_id": thread, "log": str(log) if log else None, "rc": proc.returncode,
            "killed": killed, "seconds": round(time.time() - t0, 1), **stats}


def command(a, last, thread):
    opts = ["-m", a.model, "-c", f'model_reasoning_effort="{a.effort}"',
            "-c", 'approval_policy="never"', "-c", 'sandbox_mode="workspace-write"',
            "--skip-git-repo-check", "--ignore-user-config"]
    for f in DISABLE:
        opts += ["--disable", f]
    opts += ["--json", "-o", str(last)]
    return ["codex", "exec"] + (["resume"] + opts + [thread, "-"] if thread else opts + ["-"])


def check(task, a):
    try:
        r = subprocess.run(["bash", str(task / "check.sh")], cwd=task, capture_output=True,
                           text=True, timeout=a.timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return 124, f"check.sh did not finish within {a.timeout}s"


def cmd_run(a):
    task = Path(a.task).resolve()
    if a.weekly_stop is not None:
        used = weekly_used()
        print(f"weekly usage: {'unknown' if used is None else f'{used:g}%'}, stop line {a.weekly_stop:g}%")
        if used is None or used >= a.weekly_stop:
            print("not started")
            return 4
    work, runs = task / "work", task / "runs"
    work.mkdir(exist_ok=True)
    prompt = (ROOT / "templates/preamble.md").read_text() + "\n\n---\n\n" + (task / "task.md").read_text()
    summary = {"task": task.name, "model": a.model, "effort": a.effort, "rounds": [],
               "limits": {k: getattr(a, k) for k in
                          ("max_tokens", "max_calls", "max_images", "timeout", "fix_rounds")}}
    thread, code = None, 0
    for n in range(a.fix_rounds + 1):
        out = runs / f"round{n}"
        out.mkdir(parents=True, exist_ok=True)
        r = run_round(command(a, out / "last.md", thread), prompt, out, work, a, thread)
        thread = r["thread_id"]
        summary["rounds"].append(r)
        print(f"[round {n}] {r['seconds']}s, cumulative: calls={r.get('calls')} "
              f"input={r.get('input')} output={r.get('output')} images={r.get('images')}", flush=True)
        if r["killed"]:
            print("stopped by limit:", r["killed"])
            code = 2
            break
        if r["rc"] != 0 or not thread:
            print(f"codex failed, see {out}/stderr.txt")
            code = 3
            break
        if not (task / "check.sh").exists():
            break
        rc, text = check(task, a)
        (out / "check.txt").write_text(text)
        r["check_rc"] = rc
        print(f"[round {n}] check.sh exit {rc}", flush=True)
        code = 0 if rc == 0 else 1
        if rc == 0:
            break
        tail = "\n".join(text.strip().splitlines()[-a.tail:])
        fb = task / "feedback.md"
        tpl = fb.read_text() if fb.exists() else (
            "check.sh failed. The end of its output is below. Fix only what makes it fail: no refactoring, "
            "no new features. If you think the check itself is wrong, say so instead of working around it. "
            "Then report again in the delivery format.\n\n{tail}\n")
        prompt = (tpl.replace("{round}", str(n + 1)).replace("{rounds}", str(a.fix_rounds))
                  .replace("{tail}", tail))
    summary["exit"] = code
    (runs / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    return code


def cmd_report(a):
    print((Path(a.task) / "runs/summary.json").read_text())
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("task")
    r.add_argument("--model", default="gpt-6.3-astra")
    r.add_argument("--effort", default="medium")
    r.add_argument("--max-tokens", type=int, default=1_500_000, help="input tokens incl. cached, whole task")
    r.add_argument("--max-calls", type=int, default=25, help="model calls, whole task")
    r.add_argument("--max-images", type=int, default=0, help="images Codex may open, whole task")
    r.add_argument("--timeout", type=int, default=900, help="seconds per round")
    r.add_argument("--fix-rounds", type=int, default=2)
    r.add_argument("--weekly-stop", type=float, help="do not start at or above this weekly usage percent")
    r.add_argument("--tail", type=int, default=60, help="lines of check output sent back")
    r.set_defaults(fn=cmd_run)
    p = sub.add_parser("report")
    p.add_argument("task")
    p.set_defaults(fn=cmd_report)
    a = ap.parse_args()
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
