#!/usr/bin/env bash
# SessionStart hook: open each Claude Code session with what is already
# outstanding, so the model knows the backlog without being told.
#
# Once per session — not per turn. A per-turn hook on a list like this fires
# constantly and trains you to ignore it.
#
#   ~/.claude/settings.json
#   {
#     "hooks": {
#       "SessionStart": [
#         { "hooks": [ { "type": "command",
#                        "command": "~/.local/bin/loose-ends-session-start" } ] }
#       ]
#     }
#   }
#
# Tune what it surfaces with LOOSE_ENDS_HOOK_ARGS, e.g. "--stale" for only the
# items that have been rotting, or "-n 3" for a shorter nudge.
set -uo pipefail

command -v loose-ends >/dev/null 2>&1 || exit 0

list=$(NO_COLOR=1 loose-ends ${LOOSE_ENDS_HOOK_ARGS:--n 5} 2>/dev/null) || exit 0
case "$list" in *"0 open item(s)"*) exit 0 ;; esac

python3 - "$list" <<'PY'
import json, sys
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "SessionStart",
    "additionalContext":
        "Outstanding loose ends (the shared to-do list; `loose-ends` for the "
        "full list, `loose-ends next` for one item). Do not act on these "
        "unless asked — they are background context.\n\n" + sys.argv[1],
}}))
PY
