---
description: Clear the loose-ends list - work every agent item, prove each one, bring back the questions
argument-hint: "[max items, default all] [tag]"
---

Clear the shared loose-ends list. Arguments: `$ARGUMENTS` (an optional number = stop after that
many items; an optional word = only items with that tag). Spare usage is the budget: spend it on
items that really get finished, never on busywork.

## 1. Look

```sh
loose-ends stats
loose-ends list --who none --details      # not triaged yet
loose-ends list --who agent --details     # your work, most urgent first
loose-ends list --who decide --details    # questions you will hand back
```

Triage the `--who none` items first: set `--who` and `--done-when` with `loose-ends set <id>`
only when it is obvious from the item and its notes. Otherwise it becomes a question for the
user. A who and done-when you guessed wrong makes the next run worse.

## 2. Work the agent items, top down

For each `--who agent` item:

1. Re-read its notes. Check live first: it may already be done (then prove that and close it).
2. Do it, following your normal project rules (back up before changing anything live,
   verify after, commit). One item at a time; finish and check it before the next.
3. Run its done-when check for real, and close it with what the check printed:
   `loose-ends done <id> --proof "<the actual output, commit or version>"`
4. Can't finish or can't prove it? Leave it open and record what you tried and where to pick up:
   `loose-ends set <id> -d "<what you tried, what blocked it>" --append`.
   If it needs an answer or the user's hands, `loose-ends set <id> --who decide` (or `human`)
   and add the question to the notes.
5. Bigger than about 20 minutes? Don't half-do it. File its concrete next steps as new
   `--who agent` items with their own done-when, say so in the report, move on.

Hard rules:

- Never close an item whose done-when you did not actually run. "I did it" is not proof.
- Never touch `--who human` items. Never guess a `--who decide` answer.
- Anything that costs money, involves other people, or can't be undone is a question, even
  if the item is marked agent.
- Stop when you hit the item limit from the arguments, or when the user says stop.

## 3. Report

End with one short report:

- **Closed:** id, item, the proof.
- **Not finished:** id, item, what you tried, what it needs.
- **Questions:** every open `--who decide` item's question (from its notes), numbered, each
  answerable in a few words. Include questions from your own triage.
- **List now:** the `loose-ends stats` who counts, before and after.

Then run `command -v loose-ends-notify`. If it prints a path, send the questions there so they
reach the user's phone (`loose-ends-notify < questions.txt`) and say in the report that you did;
if it fails, say so. Don't skip this step silently. When the user answers,
write each answer into that item's notes, flip it to `--who agent` (or close it if the answer
was "no"), and it is fair game for the next run.
