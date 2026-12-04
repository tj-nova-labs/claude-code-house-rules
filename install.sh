#!/usr/bin/env bash
# Install claude-code-house-rules into ~/.claude/house-rules (or $HOUSE_RULES_HOME).
#   ./install.sh                 copy hooks and tools, create config.json and RULES.md if missing
#   ./install.sh --settings      also merge the hooks into ~/.claude/settings.json (a backup is kept)
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${HOUSE_RULES_HOME:-$HOME/.claude/house-rules}"
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
mkdir -p "$DEST/hooks" "$DEST/tools" "$DEST/state"
cp "$SRC"/hooks/*.py "$DEST/hooks/"
cp "$SRC"/tools/*.py "$DEST/tools/"
[ -f "$DEST/config.json" ] || cp "$SRC/examples/config.json" "$DEST/config.json"
[ -f "$DEST/RULES.md" ] || cp "$SRC/examples/RULES.md" "$DEST/RULES.md"
echo "installed to $DEST"
if [ "${1:-}" = "--settings" ]; then
  python3 - "$SRC/examples/settings.json" "$HOME/.claude/settings.json" "$DEST" <<'PY'
import json, os, shutil, sys, time
src, dst, dest = sys.argv[1], sys.argv[2], sys.argv[3]
add = json.load(open(src))["hooks"]
cur = json.load(open(dst)) if os.path.exists(dst) else {}
if os.path.exists(dst):
    shutil.copy(dst, dst + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
hooks = cur.setdefault("hooks", {})
home = os.path.expanduser("~/.claude/house-rules")
n = 0
for event, groups in add.items():
    have = json.dumps(hooks.get(event, []))
    for g in groups:
        for h in g["hooks"]:
            h["command"] = h["command"].replace("~/.claude/house-rules", dest if dest != home else "~/.claude/house-rules")
        if all(h["command"] not in have for h in g["hooks"]):
            hooks.setdefault(event, []).append(g)
            n += 1
os.makedirs(os.path.dirname(dst), exist_ok=True)
json.dump(cur, open(dst, "w"), indent=2)
print("merged %d hook group(s) into %s (backup kept next to it)" % (n, dst))
PY
else
  echo "next: add the hooks from examples/settings.json to ~/.claude/settings.json, or rerun with --settings"
fi
