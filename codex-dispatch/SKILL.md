---
name: codex-dispatch
description: Claude plans and reviews, Codex (gpt-6.3-astra) executes one bounded task at a time. Write a brief with checkable numbers, run it through dispatch.py with limits on tokens, calls, time and images, send back only the check script's output, then review once. Use when handing code generation, a reproducible bug fix, a parametric rewrite or a one-look review to Codex without letting it loop. Triggers: "send this to Codex", "let Astra write it", "codex exec", "派给 Codex", "让 Astra 写", "派活".
---

# Codex dispatch

`$D` below is this skill's directory. Needs `codex` logged in, Python 3.9+, macOS or Linux.

| Who | Does | Does not |
|---|---|---|
| Claude | splits the work, writes the brief and check.sh, looks at the result, decides what is next | write long generated code by hand |
| Codex | writes the code from the brief, self-checks, reports | open images, widen the scope, iterate on its own |
| dispatch.py | enforces limits, runs check.sh, returns its output, at most 2 fix rounds | judge quality |

## What to send

**Send:** long code with a numeric spec; bugs with a reproducing command; turning hand-tuned values into a few parameters; adding to an existing project when "what must not change" can be asserted; a review that looks at a fixed set of images once.

**Keep:** "make it look a bit more like this" loops; fine-grained error chasing (it will hard-code a table to win the score); vague exploration; edits of a few lines.

## Steps

1. Create `<task>/task.md` from `$D/templates/task.md`, put input files in `<task>/work/`, write `<task>/check.sh` (exit 0 = pass; print what failed, with coordinates, line numbers or values).
2. Run check.sh on the unmodified input first. It must fail for the reason you expect. A wrong check wastes every round after it.
3. Run it in the background: `python3 $D/scripts/dispatch.py run <task>`
4. Read `<task>/runs/summary.json` and `runs/round*/last.md`, then the diff. If the result is visual, look at one combined image yourself.
5. If it is still off, turn what you see into numbers and open a **new** task. Resuming drags the old context along; a fresh task does not. Never forward "a bit more like the picture".
6. Add a line to your own ledger: task type, calls, tokens, check passed, looks right, send this type again or not.

## Limits

| Task | Flags |
|---|---|
| default | `--max-tokens 1500000 --max-calls 25 --timeout 900 --fix-rounds 2 --max-images 0` |
| review | `--max-images 6 --max-calls 6 --fix-rounds 0 --max-tokens 300000`, and say in the brief which images may be read |
| parametric rewrite | `--fix-rounds 1` |
| bug fix | `--max-calls 20` |

Tokens, calls and images count over the whole task, the timeout per round. Add `--weekly-stop 90` to refuse new tasks once 90% of the weekly quota is used.

## Know before running

- **check.sh runs outside the Codex sandbox**, with your permissions, and usually executes code Codex just wrote. Read that code first if the inputs are not trusted.
- `--ignore-user-config` skips your Codex MCP servers and plugins, which shrinks every call.
- Programs that need the GPU (Blender on macOS, for one) crash inside the sandbox. Run them from check.sh.
- Do not add `--ephemeral`: the limits are read from the session log.
- Flags were tested with codex-cli 0.177.3. If Codex rejects a `--disable` name, edit `DISABLE` in dispatch.py.
