# loose-ends

**A to-do list that both you and your AI agents can write to.**

The entire store is one markdown file. No server, no database, no daemon.

That constraint is the design. An agent appends to it over SSH at the end of a
task, you edit it by hand in Obsidian or vim, Syncthing or Dropbox carries it
between machines — and neither side needs to know the other exists. The file is
the API.

```
$ loose-ends add "ship the portfolio repos" -p high -t portfolio --who agent \
    --done-when "all four repos public on GitHub" -d "four repos + profile readme"
added cfff0c5f: ship the portfolio repos

$ loose-ends add "buy milk" -t errands --who human --done-when "milk in the fridge"
added 1a487c26: buy milk

$ loose-ends add "buy milk" -t errands
bumped 1a487c26 (×2): buy milk        # same text = same item, filed twice

$ loose-ends add "fix the flaky deploy"
refused: a new loose end needs --who agent|decide|human and --done-when "how we'd prove it's finished"

$ loose-ends

## HIGH
[h] cfff0c5f  agent       2d  ship the portfolio repos  (claude, 2026-08-25) #portfolio

## NORMAL
[n] 1a487c26  human    today  buy milk  (claude, 2026-08-27 ×2) #errands

-- 2 open item(s)
   /home/you/loose-ends.md
```

And the file it maintains stays something a human wants to look at:

```markdown
## Open (2)

- [ ] `1a487c26` (human) buy milk — _claude, 2026-08-27_ #errands ×2
    ↳ done when: milk in the fridge
- [ ] `73c5f503` a line typed by hand in an editor — _user, 2026-08-27_

## Done (1)

- [x] `cfff0c5f` **[high]** (agent) ship the portfolio repos — _claude, 2026-08-25 → done 2026-08-27_ #portfolio
    ↳ four repos + profile readme
    ↳ done when: all four repos public on GitHub
    ↳ proof: gh repo list shows all four, visibility PUBLIC
```

## The parts I actually care about

**An agent can clear it without faking it.** Tell an agent "clear my loose
ends" and the easy failure is busywork: it ticks off whatever is simplest, or
closes things by declaring them done. So every item says who can finish it
(`agent`, `decide` = needs one answer from you, `human` = needs your hands)
and how you'd prove it's finished. A new item without both is refused, and
`done` without `--proof` is refused. An agent works `list --who agent` only,
closes each item with the output of its check, and hands you the `decide`
questions at the end. When two synced copies disagree on who, `human` wins,
so a merge never hands an agent something you kept for yourself.

**It round-trips through a human.** Type a bare `- [ ] fix the thing` line under
`## Open` in any editor. The next command parses it, adopts it, and assigns it
a stable id — derived from a hash of the text, so the same line always gets the
same id even before anything has been written back. Add a `## Notes` section of
your own and the tool writes around it. Nothing is lost for being in the wrong
format, and you never have to learn the format to use the tool.

**A write never edits an item it wasn't asked to touch.** Every command rewrites
the whole file, so this is a property that has to be defended, not assumed. It
has a test: bystander items must come out byte-identical, down to notes that
repeat a line on purpose.

**Adding the same thing twice is not an error, it is a signal.** Agents forget
what they already filed. Rather than deduplicate silently or accumulate noise,
identical text bumps a `×N` counter and merges the tags and details. An item
filed four times is telling you something, and `loose-ends stats` surfaces it.

**Sync conflicts are recovered, not just avoided.** Writes take an exclusive
`flock` on a lockfile that deliberately lives outside the synced folder — a lock
inside a Syncthing directory is a lock that gets replicated to machines it does
not apply to. But a lock cannot help across machines: if two boxes write while
offline, your sync tool drops a `…sync-conflict-….md` next to the list and, by
default, nobody ever reads it again. So `loose-ends` looks for those copies on
every write, merges them back in field by field, and renames them aside. The
merge is order-independent, so two machines that both recover the same pair land
on identical files. The archive file gets the same treatment whenever `archive`
or `merge` runs. This is the part most one-file tools get wrong.

**It stays short enough to read.** A list of 116 items is a list you stop
opening. The bare command shows the top slice and tells you what it held back;
`stats` shows the shape; `next` gives you exactly one thing; `archive` retires
old finished items to a second file so the live one stays small.

## Install

```sh
git clone https://github.com/jackdavisonpowell-eng/loose-ends
cd loose-ends
make install            # or: install -m755 loose-ends ~/.local/bin/
```

Python 3.9+, standard library only. Linux, macOS and Windows (on Windows run it as `python loose-ends`).
`make test` runs the suite; it needs nothing but Python.

## Usage

```sh
loose-ends                             # the top of the list, most urgent first
loose-ends -a                          # all of it
loose-ends next                        # one item, with its notes and its id

loose-ends add "text" --who agent --done-when "the check" -p urgent -t infra -d "where to pick up"
loose-ends add "text" --who human --done-when "the check" -d -   # details from stdin
loose-ends done a1b2 --proof "what the check showed"             # ids: any unique prefix
loose-ends set a1b2 --who decide --done-when "a better check"
loose-ends prio a1b2 someday
loose-ends set a1b2 -d "more context" --append
loose-ends reopen a1b2 / rm a1b2

loose-ends list --done                 # what you finished
loose-ends list -q deploy --details    # search text and details
loose-ends list --source claude        # only what the agents filed
loose-ends list --who agent --details  # what an agent may work on, with checks
loose-ends list --who none             # not triaged yet
loose-ends --stale                     # open 14+ days, oldest first
loose-ends --stale 60                  # open 60+ days

loose-ends stats                       # tiers, who, ages, repeat offenders, tags
loose-ends archive --days 30           # retire old done items (--dry-run first)
loose-ends merge                       # adopt sync-conflict copies now
loose-ends json --all                  # for scripts and agents
loose-ends path                        # where the list actually is
```

Priority tiers, in sort order: `urgent` > `high` > `normal` > `low` > `someday`.
Who: `agent` (an agent finishes it alone), `decide` (needs one answer from you),
`human` (needs your hands). Lines from older versions, or typed by hand, have no
who until you `set` one; they still list and sort as before.

## Where the list lives

In order: `$LOOSE_ENDS_FILE`, then `file =` in `~/.config/loose-ends/config`,
then `~/loose-ends.md`.

```ini
# ~/.config/loose-ends/config
file    = ~/Notes/Infrastructure/Loose Ends.md
archive = ~/Notes/Infrastructure/Loose Ends Archive.md
```

A relative path in the config is taken relative to your home directory, never
the directory you happen to run the command from. `#` starts a comment, at the
start of a line or after a space; quote a path that contains ` #` itself.

Point it at your notes vault and the list shows up as a normal note,
frontmatter and all. `-f/--file` overrides for one invocation.

## Wiring it to an agent

The reason this exists. Copy [`agent/CLAUDE.md`](agent/CLAUDE.md) into your
agent's system prompt or project `CLAUDE.md`. The short version:

> **Leaving anything half-done, blocked, or "later"?** Run
> `loose-ends add "…" --who agent|decide|human --done-when "<check>" -d "where to pick up / what was tried" -t <tag>`
> before ending the turn.
> **Finished one?** `loose-ends done <id> --proof "<what the check showed>"`.
> **Asked what's unfinished?** Run `loose-ends` and answer from it.
> **Told to clear the list?** Only `--who agent` items, prove each one, ask the
> `decide` questions at the end, never touch `human` items.

Then `loose-ends` in the morning is every thread an agent dropped, in its own
words, with a note on where to resume — instead of you trying to remember what
four sessions across three machines were each in the middle of.

For Claude Code specifically, [`agent/`](agent/) also ships:

- `agent/skill/SKILL.md` — drop into `.claude/skills/loose-ends/` and the model
  loads the workflow on demand instead of carrying it in every prompt.
- `agent/commands/loose-ends-run.md` — a `/loose-ends-run` command: works every
  `--who agent` item, closes each with the output of its check, and ends with
  one report plus the `decide` questions. Drop into `.claude/commands/`.
- `agent/hooks/session-start.sh` — a `SessionStart` hook that opens each session
  with the few things already outstanding. Once per session, not per turn.

`loose-ends json` is the clean read path for agents, and because the store is
just a file, an agent on another box only needs `ssh box loose-ends add "..."`.

## License

MIT — see [LICENSE](LICENSE).
