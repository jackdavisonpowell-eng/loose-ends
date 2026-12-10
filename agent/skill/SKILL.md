---
name: loose-ends
description: Read, file, and close items on the shared loose-ends to-do list — the one both the user and every agent session write to. Use when the user asks what is unfinished, what to work on, or what the loose ends are; when they ask to add, close, re-rank, or search a to-do; and before ending a turn that leaves work half-done, blocked, or deferred.
---

# Loose ends

A to-do list shared by the user and every agent session, stored as one markdown
file. `loose-ends` is on the PATH. There is no server; the file is the API.

## Reading it

```sh
loose-ends                       # the top of the list, most urgent first
loose-ends -a                    # all of it
loose-ends next                  # exactly one item, with its notes
loose-ends list -q <keyword>     # search text and details
loose-ends list --tag <tag>
loose-ends --stale               # open 14+ days — the stuff that is rotting
loose-ends stats                 # tiers, ages, repeat offenders
loose-ends json                  # machine-readable
```

Answer "what's unfinished?" from `loose-ends`, not from memory. If the user
wants one thing to do, use `loose-ends next`.

## Filing an item

Before ending a turn that leaves anything half-done, blocked, or deferred:

```sh
loose-ends add "<what needs doing>" \
  --who agent|decide|human \
  --done-when "<a check anyone can run or see that proves it's finished>" \
  -d "<where to pick up, what was already tried, what to avoid>" \
  -t <tag> [-p urgent|high|normal|low|someday]
```

`--who` and `--done-when` are required for a new item; the tool refuses
without them. `agent` = an agent can finish it alone. `decide` = it needs one
answer from the user. `human` = it needs the user's hands (buying, driving,
emailing, unplugging). A good done-when is a check, not a feeling:
"`curl :8080/health` returns ok", not "it works".

The details are the point. Write them for someone with none of this
conversation's context — that is who reads them, often weeks later. Include
file paths, commands, and what has already been ruled out.

Check for a near-match first (`loose-ends list -q <keyword>`). If one exists,
extend it instead of filing a second:

```sh
loose-ends set <id> -d "<new context>" --append
```

Exact-duplicate text is deduplicated automatically and bumps a `×N` counter.

## Closing and re-ranking

```sh
loose-ends done <id> [<id> ...] --proof "<real output, commit, version>"
                                  # ids may be any unique prefix; proof required
loose-ends prio <id> high
loose-ends reopen <id>
loose-ends rm <id>                # only when it was filed in error
```

The proof is what the done-when check actually showed: paste the output,
the commit or the version, not a summary of what you did.

Close items as soon as they are actually finished — a stale list stops getting
read. Never `rm` something just because it looks old; `prio <id> someday` parks
it instead.

## Clearing the list

When told to clear or work through the list:

1. `loose-ends list --who agent --details` — the only items you work.
2. For each, top down: do it, run its done-when check, close it with that
   output as `--proof`. If you can't prove it, leave it open and append what
   you tried (`loose-ends set <id> -d "..." --append`).
3. Never close `--who human` items. Never guess `--who decide` items: gather
   their questions and ask the user all of them at the end.
4. Items with no who or done-when (`loose-ends list --who none`): set them
   only when it's obvious, otherwise ask.
5. End with a report: closed (with proof), failed (with what you tried),
   questions for the user.

## Conventions

- `-p urgent` is for this-week blockers only. Don't inflate priorities.
- Tag by project or area so the list can be sliced (`-t infra`, `-t <repo>`).
- On another machine: `ssh <box> loose-ends add "..."` writes to the same list.
- If a command warns about sync-conflict copies, run `loose-ends merge`.
