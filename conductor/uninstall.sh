#!/bin/bash
# Removes what install.sh set up, and nothing else: the hook entries in ~/.claude/settings.json, the claude wrapper block
# in your shell file, the `conductor` link, the Desktop/Context link, the start-at-login item and the dashboard app (moved
# to the Trash). This folder, with your context files, state and config.json, is left as it is: delete it yourself
# afterwards if you want it gone. Each file it changes is backed up next to itself first.
# Usage: bash uninstall.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="${CONDUCTOR_APP_DIR:-/Applications/Claude Apps}"

SETTINGS="$HOME/.claude/settings.json"
if [ -f "$SETTINGS" ]; then
  python3 - "$SETTINGS" <<'EOF'
import json, shutil, sys, time
path = sys.argv[1]
try:
    with open(path) as f: s = json.load(f)
except ValueError as e:
    sys.exit(f"{path} isn't valid JSON ({e}); remove the conductor_hook.py entries by hand.")
n = 0
for ev, lst in (s.get("hooks") or {}).items():
    for g in lst:
        keep = [h for h in g.get("hooks", []) if "conductor_hook.py" not in h.get("command", "")]
        n += len(g.get("hooks", [])) - len(keep); g["hooks"] = keep
    lst[:] = [g for g in lst if g.get("hooks")]
s["hooks"] = {k: v for k, v in (s.get("hooks") or {}).items() if v}
if not s["hooks"]: s.pop("hooks")
if n:
    shutil.copy(path, path + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w") as f: json.dump(s, f, indent=2)
print(f"Removed {n} Conductor hook entr{'y' if n == 1 else 'ies'} from {path}." if n else "No Conductor hooks in settings.json.")
EOF
fi

for rc in "$HOME/.zshrc" "$HOME/.bash_profile" "$HOME/.bashrc"; do
  [ -f "$rc" ] && grep -q ">>> conductor >>>" "$rc" || continue
  python3 - "$rc" <<'EOF'
import re, shutil, sys, time
rc = sys.argv[1]
with open(rc) as f: s = f.read()
shutil.copy(rc, rc + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
with open(rc, "w") as f: f.write(re.sub(r"\n?# >>> conductor >>>.*?# <<< conductor <<<\n?", "\n", s, flags=re.S))
print(f"Removed the claude wrapper from {rc} (open a new terminal for plain claude).")
EOF
done

remove_link() {   # only a link that points into this folder
  if [ -L "$1" ] && case "$(readlink "$1")" in "$HERE"/*) true;; *) false;; esac; then rm "$1" && echo "Removed the link $1"; fi
}
remove_link "$HOME/.local/bin/conductor"
remove_link "$HOME/Desktop/Context"

AGENT="$HOME/Library/LaunchAgents/com.claudetools.conductor.plist"
if [ -f "$AGENT" ]; then
  launchctl bootout "gui/$(id -u)/com.claudetools.conductor" 2>/dev/null || true
  rm "$AGENT" && echo "Claude Dashboard no longer starts at login."
fi

if [ -d "$APP_DIR/Claude Dashboard.app" ]; then mkdir -p "$HOME/.Trash"
  osascript -e 'tell application "Claude Dashboard" to quit' >/dev/null 2>&1 || pkill -x "Claude Dashboard" || true
  mv "$APP_DIR/Claude Dashboard.app" "$HOME/.Trash/Claude Dashboard $(date +%Y%m%d-%H%M%S).app" && echo "Moved Claude Dashboard to the Trash."
fi

echo "Done. Your files are still in $HERE (context/, state/, config.json). Delete that folder yourself if you want them gone."
