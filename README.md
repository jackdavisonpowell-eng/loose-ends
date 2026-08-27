# loose-ends

**A to-do list that both you and your AI agents can write to.**

The entire store is one markdown file. No server, no database, no daemon.

That constraint is the design. An agent appends to it over SSH at the end of a
task, you edit it by hand in Obsidian or vim, Syncthing or Dropbox carries it
between machines — and neither side needs to know the other exists. The file is
the API.

```
$ loose-ends add "ship the portfolio repos" -p high -t portfolio -d "four repos + profile readme"
added cfff0c5f: ship the portfolio repos

$ loose-ends add "buy milk" -t errands
added 1a487c26: buy milk

$ loose-ends add "buy milk" -t errands
bumped 1a487c26: buy milk          # same text = same item, filed twice

$ loose-ends

## HIGH
[h] cfff0c5f  ship the portfolio repos  (claude, 2026-08-27) #portfolio

## NORMAL
[n] 1a487c26  buy milk  (claude, 2026-08-27 x2) #errands
-- 2 open item(s)  (/home/you/loose-ends.md)
```

And the file it maintains stays something a human wants to look at:

```markdown
## Open (2)

- [ ] `1a487c26` buy milk — _claude, 2026-08-27_ #errands ×2
- [ ] `73c5f503` a line typed by hand in an editor — _user, 2026-08-27_

## Done (1)

- [x] `cfff0c5f` **[high]** ship the portfolio repos — _claude, 2026-08-27 → done 2026-08-27_ #portfolio
    ↳ four repos + profile readme
```

## The part I actually care about

**It round-trips through a human.** Type a bare `- [ ] fix the thing` line under
`## Open` in any editor. The next command parses it, adopts it, and assigns it
a stable id — derived from a hash of the text, so the same line always gets the
same id even before anything has been written back. Nothing is lost for being
in the wrong format, and you never have to learn the format to use the tool.

**Adding the same thing twice is not an error, it is a signal.** Agents forget
what they already filed. Rather than deduplicate silently or accumulate noise,
identical text bumps a `×N` counter and merges the tags and details. An item
filed four times is telling you something.

**Concurrency is handled where it actually matters.** Writes take an exclusive
`flock` on a lockfile that deliberately lives outside the synced folder — a
lock inside a Syncthing directory is a lock that gets replicated to machines it
does not apply to. Writes then go through a temp file and an atomic `os.replace`,
so a sync tool watching the directory never sees a half-written list.

## Install

```sh
git clone https://github.com/jackdavisonpowell-eng/loose-ends
cd loose-ends
install -m755 loose-ends ~/.local/bin/
```

Python 3.9+, standard library only. Unix-like OS (uses `fcntl` for locking).

## Usage

```sh
loose-ends                             # open items, highest priority first
loose-ends list --done                 # what you finished
loose-ends list -q deploy --details    # search text and details
loose-ends list --source claude        # only what the agents filed
loose-ends add "text" -p urgent -t infra -d "where to pick up"
loose-ends done a1b2                   # ids may be any unique prefix
loose-ends prio a1b2 someday
loose-ends set a1b2 -d "more context" --append
loose-ends json                        # for scripts and agents
```

Priority tiers, in sort order: `urgent` > `high` > `normal` > `low` > `someday`.

`LOOSE_ENDS_FILE` chooses where the list lives — point it at your notes vault
and the list shows up as a normal note, frontmatter and all.

## Wiring it to an agent

The reason this exists. Add a rule to your agent's system prompt or `CLAUDE.md`:

> Leaving anything half-done, blocked, or "later"? Run
> `loose-ends add "…" -d "where to pick up / what was tried" -t <tag>`
> before ending the turn.

Then `loose-ends` in the morning is a list of every thread an agent dropped,
in its own words, with a note on where to resume — instead of you trying to
remember what four sessions across three machines were each in the middle of.

`loose-ends json` gives agents a clean read path, and because the store is just
a file, an agent on another box only needs `ssh box loose-ends add "..."`.

## License

MIT — see [LICENSE](LICENSE).
