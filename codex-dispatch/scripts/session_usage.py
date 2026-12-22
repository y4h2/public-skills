#!/usr/bin/env python3
"""Where did a Codex session's tokens go? Reads local logs only, no network.

  session_usage.py                 the 10 largest sessions of the last 7 days
  session_usage.py <id or path>    one session in detail

Dollar figures use API list prices for gpt-6.3-astra (per 1M: input $8, cached
$0.40, output $40) to weigh token types against each other. They are not what a
ChatGPT plan charges, and how a plan weighs cached tokens is not published here.
"""
import json, os, sys, time
from pathlib import Path

SESSIONS = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
PRICE = {"new input": 8.0, "re-read (cached)": 0.40, "output": 40.0}


def load(path):
    total, ctx, images = None, [], 0
    for line in open(path):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        p = o.get("payload") or {}
        t = p.get("type") or ""
        if t == "token_count":
            info = p.get("info") or {}
            u = info.get("total_token_usage")
            if u and u != total:
                total = u
                ctx.append((info.get("last_token_usage") or {}).get("input_tokens", 0))
        elif t.endswith("_output"):
            images += line.count("data:image/")
    if not total:
        return None
    cached = total.get("cached_input_tokens", 0)
    parts = {"new input": total["input_tokens"] - cached, "re-read (cached)": cached,
             "output": total["output_tokens"]}
    return {"path": path, "input": total["input_tokens"], "parts": parts, "ctx": ctx, "images": images,
            "usd": {k: v * PRICE[k] / 1e6 for k, v in parts.items()}}


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        return print(__doc__)
    if len(sys.argv) > 1:
        q = sys.argv[1]
        path = Path(q) if Path(q).is_file() else next(iter(SESSIONS.glob(f"*/*/*/*{q}*.jsonl")), None)
        s = load(path) if path else None
        if not s:
            sys.exit("no such session, or it has no usage records")
        c = s["ctx"]
        print(f"{Path(s['path']).name}\ncalls {len(c)}, input {s['input']:,}, images opened {s['images']}")
        print(f"context per call: first {c[0]:,}, average {sum(c) // len(c):,}, max {max(c):,}")
        usd = sum(s["usd"].values()) or 1
        for k, v in s["parts"].items():
            print(f"  {k:<17}{v:>12,} tokens  ${s['usd'][k]:.2f}  ({s['usd'][k] / usd:.0%})")
        return
    since = time.time() - 7 * 86400
    rows = [s for f in SESSIONS.glob("*/*/*/*.jsonl") if f.stat().st_mtime > since for s in [load(f)] if s]
    print(f"{'calls':>6}{'input':>13}{'avg context':>13}{'images':>8}{'API $':>8}  session")
    for s in sorted(rows, key=lambda s: -sum(s["usd"].values()))[:10]:
        c = s["ctx"]
        print(f"{len(c):>6}{s['input']:>13,}{sum(c) // len(c):>13,}{s['images']:>8}"
              f"{sum(s['usd'].values()):>8.2f}  {Path(s['path']).stem[-36:]}")


if __name__ == "__main__":
    main()
