# Loose ends: the shared to-do list

Paste this into your agent's system prompt, your project `CLAUDE.md`, or
`~/.claude/CLAUDE.md`. It is the whole integration.

---

## Loose ends — the shared to-do list

One list, shared by me and every agent session: `loose-ends` on the command
line. It is a single markdown file, so there is no server to be up and no state
to be in sync.

- **Leaving anything half-done, blocked, or "later"?** Run
  `loose-ends add "<what>" -d "<where to pick up / what was already tried>" -t <tag>`
  BEFORE ending the turn. That includes work something else blocked you from
  finishing. The details field is the whole value — write it for someone with
  none of this conversation's context, because that is exactly who reads it.
- **Asked "what's unfinished" / "what should I work on" / "what are my loose
  ends"?** Run `loose-ends` and answer from it. `loose-ends next` if I want one
  thing. Mark finished items `loose-ends done <id>`.
- **Don't duplicate.** Identical text is deduplicated automatically (it bumps a
  `×N` counter), but check `loose-ends list -q <keyword>` first for near-matches
  and extend the existing item with `loose-ends set <id> -d "..." --append`
  rather than filing a second one.
- **Priorities:** `-p urgent` only for this-week blockers. `-p someday` for
  ideas. Default is fine for everything else. Don't inflate.
- **On another machine:** `ssh <box> loose-ends add "..."` — same list.

Tag with the project or area so the list can be sliced later (`-t infra`,
`-t some-repo`). `loose-ends json` if you need to read it programmatically.
