# Wiring loose-ends to an agent

Three ways in, cheapest first. They stack, but the first one alone is most of
the value.

## 1. The prompt rule (works with any agent)

Copy [`CLAUDE.md`](CLAUDE.md) into your project `CLAUDE.md`, your
`~/.claude/CLAUDE.md`, or any agent's system prompt. That's the whole
integration: the agent files what it couldn't finish before ending a turn, and
answers "what's unfinished?" from the list instead of from memory.

## 2. The skill (Claude Code)

```sh
mkdir -p ~/.claude/skills/loose-ends
cp skill/SKILL.md ~/.claude/skills/loose-ends/
```

Same workflow, but loaded on demand instead of sitting in every prompt. Prefer
this over pasting the long version into `CLAUDE.md` if you are watching context
size — keep a one-line pointer in `CLAUDE.md` and let the skill carry the rest.

## 3. The session-start hook (Claude Code)

```sh
install -m755 hooks/session-start.sh ~/.local/bin/loose-ends-session-start
```

then in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command",
                     "command": "~/.local/bin/loose-ends-session-start" } ] }
    ]
  }
}
```

Every new session opens knowing the top 5 outstanding items. Set
`LOOSE_ENDS_HOOK_ARGS` to change what it surfaces (`--stale`, `-n 3`, `--tag
infra`).

**Once per session, deliberately.** A `Stop` or `Notification` hook on a list
like this fires every few seconds across concurrent sessions and you will turn
it off within a day.

## Agents on other machines

The store is a file, so there is no service to expose:

```sh
ssh otherbox loose-ends add "left the migration half-applied" -d "step 3 of 7, rerun with --resume" -t db
```

Point every machine's `~/.config/loose-ends/config` at the same synced path and
they are all writing to one list. If two machines write while offline, the sync
tool leaves a conflict copy and `loose-ends` merges it back on the next write —
`loose-ends merge` does it on demand.
