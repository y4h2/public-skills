---
name: task-kickoff
description: Before a multi-step task, settle the goal, what counts as done, what must not be touched, what the agent may decide alone, and a budget, in one round of questions. Write it down as a task card, then work from the card without stopping for every choice; report at 80% of the budget and stop at 100%. Use when starting a multi-step task, writing a brief for a sub-session, or setting a token or credit budget. Triggers: "kick off", "set a budget", "ask me everything first", "开工", "先把问题问清楚", "定个预算". Skip it for tasks of one or two steps.
---

# Task kickoff

Ask once at the start, then work. The card answers most "should I…?" questions later.

## 1. Draft first, then ask

Fill [assets/task-card.md](assets/task-card.md) from what the user said and the project files. Ask only about blanks and guesses. Decide who does what: work with a numeric spec and an automatic check can go to Codex (see [codex-dispatch](../codex-dispatch/)); work judged by eye, or still vague, stays with Claude.

## 2. One question card, at most 4 questions

Put your drafted answer first and mark it "(Recommended)".

1. **Goal and done**: two or three versions of different size.
2. **Boundaries** (multi-select): what the agent may decide alone. State the "do not touch" list in the question itself.
3. **Quota**: "at most 3 / 5 / 10 points of the weekly quota". One point is 1% of a week. Show how much is used and when it resets.
4. **Credits and attempts**: a cap per paid service, and how many approaches to try on one problem (3 is a good default).

If everything is already clear, skip the questions and write the card. If the user is away, use the recommended values and mark them "not confirmed".

## 3. Save the card

In the brief for a sub-session, in the task's own folder if it has one, otherwise `.task/task-card.md` (keep it out of git).

## 4. While working

- Several options work: take the recommended one, add a line to the decision log, go on.
- Same problem, new approach: log it. At the attempt cap, stop and rethink the route instead of patching again.
- Always ask first: installing, publishing, pushing, deleting data, messaging other people, spending beyond the card.
- **80% of a budget**: report where things stand and what is left. **100%**: stop and say what remains.
- At the end: one report, the done list ticked off, the decision log attached.

## 5. Reading the budget

- Codex: weekly usage is in its local session logs. `codex-dispatch` can refuse to start past a line: `dispatch.py run <task> --weekly-stop 90`.
- Claude: read the usage page or a usage tool if the session has one. If you cannot read it, ask the user for the number. Do not guess.
- Paid services: write down the balance before starting, and the listed price of every paid action.

This skill is instructions, not enforcement. The agent can only stop between steps, and the weekly number is for the whole account, so parallel tasks show up in it too.
