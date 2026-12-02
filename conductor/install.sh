#!/bin/bash
# Installs Conductor on a Mac: puts the `conductor` command on PATH, registers the hook in ~/.claude/settings.json
# (after backing it up), and builds Conductor.app (menu bar item + dashboard).
# Usage: bash install.sh            (run from the folder you want Conductor to live in, e.g. ~/Conductor)
# Needs: macOS 13+, Claude Code, python3, Xcode command line tools (swiftc).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
case "$HERE" in "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*)
  echo "Move this folder out of Desktop/Documents/Downloads first (macOS blocks background access there), e.g. to ~/Conductor."; exit 1;;
esac
command -v claude >/dev/null || { echo "Install Claude Code first: https://code.claude.com"; exit 1; }
command -v swiftc >/dev/null || { echo "Install the Xcode command line tools first: xcode-select --install"; exit 1; }

chmod +x "$HERE/bin/conductor"
mkdir -p "$HOME/.local/bin" "$HERE/state"
ln -sf "$HERE/bin/conductor" "$HOME/.local/bin/conductor"
[ -f "$HERE/config.json" ] || cp "$HERE/config.example.json" "$HERE/config.json"
"$HERE/bin/conductor" examples >/dev/null   # creates examples/ (writing, formatting, models, decks) with READMEs

# Register the hook for every Claude Code session (idempotent; keeps your other hooks).
SETTINGS="$HOME/.claude/settings.json"
mkdir -p "$HOME/.claude"; [ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
cp "$SETTINGS" "$SETTINGS.backup-$(date +%Y%m%d-%H%M%S)"
python3 - "$SETTINGS" "$HERE/hooks/conductor_hook.py" <<'EOF'
import json, sys
path, hook = sys.argv[1], sys.argv[2]
s = json.load(open(path))
cmd = {"type": "command", "command": f'python3 -I "{hook}"', "timeout": 5}
hooks = s.setdefault("hooks", {})
for ev in ["SessionStart", "UserPromptSubmit", "PreToolUse", "Notification", "Stop", "SessionEnd"]:
    lst = hooks.setdefault(ev, [])
    if any("conductor_hook.py" in h.get("command", "") for g in lst for h in g.get("hooks", [])): continue
    lst.append({"matcher": "*", "hooks": [cmd]} if ev == "PreToolUse" else {"hooks": [cmd]})
json.dump(s, open(path, "w"), indent=2)
print("Hook registered in", path)
EOF

# Shell wrapper: plain `claude` opens the Conductor when none is running (so the Conductor is the first session).
SHELL_RC="$HOME/.zshrc"; [ -n "${BASH_VERSION:-}" ] && [ "${SHELL##*/}" = "bash" ] && SHELL_RC="$HOME/.bashrc"
if ! grep -q ">>> conductor >>>" "$SHELL_RC" 2>/dev/null; then
  cp "$SHELL_RC" "$SHELL_RC.backup-$(date +%Y%m%d-%H%M%S)" 2>/dev/null || true
  sed "s#__HOME__#$HERE#g" "$HERE/shell/claude-wrapper.sh" >> "$SHELL_RC"
  echo "Added the claude wrapper to $SHELL_RC (open a new terminal to use it)."
fi

"$HERE/bin/conductor" playbooks --write >/dev/null
APP_DIR="${CONDUCTOR_APP_DIR:-/Applications/Claude Apps}"

# Start the menu bar app at login (skip with CONDUCTOR_NO_LOGIN=1)
if [ -z "${CONDUCTOR_NO_LOGIN:-}" ]; then
  AGENT="$HOME/Library/LaunchAgents/com.claudetools.conductor.plist"; mkdir -p "$HOME/Library/LaunchAgents"
  cat > "$AGENT" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.claudetools.conductor</string>
  <key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-g</string><string>-a</string><string>$APP_DIR/Conductor.app</string></array>
  <key>RunAtLoad</key><true/>
</dict></plist>
PLIST
  echo "Conductor will start at login. To turn that off: launchctl bootout gui/\$(id -u)/com.claudetools.conductor and delete $AGENT"
fi
bash "$HERE/app/build.sh" "$APP_DIR"
echo
echo "Done. Look for ○ in the menu bar (● = Conductor open, 2● = two Workers running)."
echo "Type claude in a new terminal: every session is a Conductor (command claude = plain Claude Code)."
echo "Add samples of your own work to $HERE/examples, then choose Learn From My Examples in the menu."
echo "The usage budget reads the Claude Usage tool's rate_limits.json; set rate_limits_path in config.json if yours lives elsewhere."
