#!/usr/bin/env bash
# Install claude-code-house-rules into ~/.claude/house-rules (or $HOUSE_RULES_HOME).
#   ./install.sh                 copy hooks and tools, create config.json and RULES.md if missing
#   ./install.sh --settings      also merge the hooks into ~/.claude/settings.json (a backup is kept)
#   ./install.sh --dry-run       show what would be copied and merged, change nothing
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${HOUSE_RULES_HOME:-$HOME/.claude/house-rules}"
command -v python3 >/dev/null || { echo "python3 is required"; exit 1; }
if [ "${1:-}" = "--dry-run" ]; then
  echo "would copy $(ls "$SRC"/hooks/*.py | wc -l | tr -d ' ') hooks and $(ls "$SRC"/tools/*.py | wc -l | tr -d ' ') tools to $DEST"
  [ -f "$DEST/config.json" ] || echo "would create $DEST/config.json and $DEST/RULES.md from examples/"
  echo "would merge these hook groups into $HOME/.claude/settings.json (only with --settings):"
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1]))["hooks"]; [print("  %-17s %s" % (e, h["command"].split("/")[-1])) for e,g in d.items() for x in g for h in x["hooks"]]' "$SRC/examples/settings.json"
  exit 0
fi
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
