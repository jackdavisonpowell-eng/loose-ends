# Loose ends: the shared to-do list

Paste this into your agent's system prompt, your project `CLAUDE.md`, or
`~/.claude/CLAUDE.md`. It is the whole integration.

---

## Loose ends — the shared to-do list

One list, shared by me and every agent session: `loose-ends` on the command
line. It is a single markdown file, so there is no server to be up and no state
to be in sync.

Every item says **who** can finish it and **how we'd prove it's done**:
`agent` (an agent can finish it alone), `decide` (needs one answer from me),
`human` (needs my hands: buying, driving, emailing, plugging in). The tool
refuses a new item without both, and refuses `done` without proof.

- **Leaving anything half-done, blocked, or "later"?** Before ending the turn:
  `loose-ends add "<what>" --who agent|decide|human --done-when "<check that proves it>" -d "<where to pick up / what was already tried>" -t <tag>`.
  The details are written for someone with none of this conversation's
  context. The done-when is a check anyone can run or see: "the server
  reports v2.3.1", "`dig @10.0.0.2 example.com` answers", not "it works".
- **Finished one?** `loose-ends done <id> --proof "<real output, commit, version>"`.
  Paste what proves it, not a summary of what you did.
- **Asked "what's unfinished" / "what should I work on"?** Run `loose-ends`
  and answer from it. `loose-ends next` if I want one thing.
- **Told to clear the list?** Work only `loose-ends list --who agent --details`,
  top down. For each: do it, run its done-when check, close it with that output
  as proof. Can't prove it? Leave it open and add what you tried with
  `loose-ends set <id> -d "..." --append`. Never close `human` items, never guess
  `decide` items: collect the decide questions and ask me all of them at the end.
  Items with no who or no done-when: propose one (`set <id> --who ... --done-when ...`)
  only when it's obvious, otherwise ask.
- **Don't duplicate.** Check `loose-ends list -q <keyword>` first and extend a
  near-match with `loose-ends set <id> -d "..." --append`.
- **Priorities:** `-p urgent` only for this-week blockers, `-p someday` for
  ideas. Don't inflate.
- **On another machine:** `ssh <box> loose-ends add "..."` — same list.

Tag with the project or area (`-t infra`, `-t some-repo`). `loose-ends json`
for programmatic reads (it includes `who`, `done_when` and `proof`).
