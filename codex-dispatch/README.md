# codex-dispatch

[中文](./README.zh.md)

A Claude Code skill: Claude plans and reviews, Codex (gpt-6.3-astra) does one bounded task at a time.

## Why

Every model call re-reads the whole conversation. In one session where I let Astra look at its own renders and keep going, context grew from 20k to 245k tokens:

| | One free-running session | 20 dispatched tasks |
|---|---|---|
| Model calls | 163 | 152 |
| Input tokens | 21.6M | 3.5M |
| Average context per call | 132k | 23k |
| At API list prices | ~$13 | ~$6.6 |

The work was not the same, so read this as cost per call, not as a benchmark. Cached tokens are cheap, which is why 6x fewer tokens is only about 2x less money. Claude's side (briefs, reviews) is extra and not in the table.

None of the 20 tasks hit a limit. The saving came from small tasks in fresh sessions; the limits are insurance.

## Try it

```bash
git clone https://github.com/y4h2/public-skills.git
cp -R public-skills/codex-dispatch ~/.claude/skills/
cd ~/.claude/skills/codex-dispatch

python3 scripts/session_usage.py                 # where did your own Codex tokens go?
bash examples/slugify/check.sh                   # fails: the bug is there
python3 scripts/dispatch.py run examples/slugify # uses a little Codex quota
```

Then tell Claude Code: "send this to Codex".

- [SKILL.md](./SKILL.md): what to send, what to keep, steps, limits, safety notes
- [templates/](./templates/): the brief, and the rules put in front of every brief
- [examples/slugify/](./examples/slugify/): a complete small task
