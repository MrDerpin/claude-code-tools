#!/bin/bash
# Installs Conductor on a Mac: puts the `conductor` command on PATH, registers the hook in ~/.claude/settings.json
# (after backing it up), and builds Claude Dashboard.app (menu bar item + dashboard).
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
"$HERE/bin/conductor" examples >/dev/null   # creates context/ with you/; each plugin you add on the Plugins page brings its folder
# The context folder shows on the Desktop as "Context": a link, so the app never needs macOS's Desktop permission.
if [ ! -e "$HOME/Desktop/Context" ] && [ ! -L "$HOME/Desktop/Context" ]; then
  ln -s "$HERE/context" "$HOME/Desktop/Context" && echo "Your Context folder is on the Desktop."
fi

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

# Shell wrapper: plain `claude` opens the main agent when it isn't open yet. An older copy of the block is replaced.
SHELL_RC="$HOME/.zshrc"; [ -n "${BASH_VERSION:-}" ] && [ "${SHELL##*/}" = "bash" ] && SHELL_RC="$HOME/.bashrc"
WRAPPER="$(sed "s#__HOME__#$HERE#g" "$HERE/shell/claude-wrapper.sh")"
if ! grep -q ">>> conductor >>>" "$SHELL_RC" 2>/dev/null; then
  cp "$SHELL_RC" "$SHELL_RC.backup-$(date +%Y%m%d-%H%M%S)" 2>/dev/null || true
  printf '%s\n' "$WRAPPER" >> "$SHELL_RC"
  echo "Added the claude wrapper to $SHELL_RC (open a new terminal to use it)."
elif grep -q "next-name" "$SHELL_RC"; then   # the block from before 2026-12-18 (several Controllers)
  cp "$SHELL_RC" "$SHELL_RC.backup-$(date +%Y%m%d-%H%M%S)"
  WRAPPER="$WRAPPER" python3 - "$SHELL_RC" <<'PYEOF'
import os, re, sys
p = sys.argv[1]; s = open(p).read()
block = "\n" + os.environ["WRAPPER"].strip("\n") + "\n"
s = re.sub(r"\n?# >>> conductor >>>.*?# <<< conductor <<<\n?", lambda m: block, s, flags=re.S)   # a function keeps backslashes as written
open(p, "w").write(s)
PYEOF
  echo "Updated the claude wrapper in $SHELL_RC (open a new terminal to use it)."
fi

echo "Checking which Claude models your plan includes (a one-word request to each)..."
"$HERE/bin/conductor" models --refresh | sed -n '2,3p' || true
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
  <key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-g</string><string>-a</string><string>$APP_DIR/Claude Dashboard.app</string></array>
  <key>RunAtLoad</key><true/>
</dict></plist>
PLIST
  echo "Conductor will start at login. To turn that off: launchctl bootout gui/\$(id -u)/com.claudetools.conductor and delete $AGENT"
fi
bash "$HERE/app/build.sh" "$APP_DIR"
echo
echo "Done. Look for ○ in the menu bar (● = Bob open, 2● = two Workers running)."
echo "Type claude in a new terminal to open Bob, the lead agent (command claude = plain Claude Code)."
echo "Add plugins (Writing, Modeling, PowerPoint, Studying, Recruiting...) on the dashboard's Plugins page; each one adds its"
echo "folder to the Context folder on your Desktop. Drop 2–3 samples of your own work in, then click Learn on the Context tab."
echo "The usage budget and monthly usage alerts read the Claude Usage tool's rate_limits.json (this installer doesn't set that up:"
echo "install Claude Usage too). Set rate_limits_path in config.json if yours lives elsewhere."
echo "New here? Read $HERE/QUICKSTART.md (the dashboard shows it on first launch)."
