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
# The folder's path goes inside double quotes in the hook command and the shell block (2026-12-20 audit)
case "$HERE" in *'"'*|*'$'*|*'`'*|*\\*|*$'\n'*)
  echo "This folder's path has a quote, \$, backtick, backslash or line break in it. Move it somewhere plain, e.g. ~/Conductor."; exit 1;;
esac
command -v claude >/dev/null || { echo "Install Claude Code first: https://code.claude.com"; exit 1; }
command -v swiftc >/dev/null || { echo "Install the Xcode command line tools first: xcode-select --install"; exit 1; }

chmod +x "$HERE/bin/conductor"
mkdir -p "$HOME/.local/bin" "$HERE/state"
# The `conductor` command for your own terminal. Another program by that name is left alone: the dashboard, Bob, Steve and
# Workers always use this folder's bin/conductor directly, so only typing it yourself would reach the other one.
LINK="$HOME/.local/bin/conductor"
if [ -L "$LINK" ] && [ -f "$(dirname "$(dirname "$(readlink "$LINK")")")/CONDUCTOR.md" ] || [ ! -e "$LINK" -a ! -L "$LINK" ]; then
  ln -sfn "$HERE/bin/conductor" "$LINK"
else
  echo "You already have a different program at $LINK, so it was left alone. The dashboard works anyway; to type Conductor's commands yourself, use $HERE/bin/conductor."
fi
[ -f "$HERE/config.json" ] || cp "$HERE/config.example.json" "$HERE/config.json"
chmod 600 "$HERE/config.json"; mkdir -p "$HERE/state"; chmod 700 "$HERE/state"   # owner only: config has the SEC contact, state/ the transcripts
# Remember where Claude Code is: the app starts the CLI with a short PATH that may not include it (nvm, volta, npm).
python3 - "$HERE/config.json" "$(dirname "$(command -v claude)")" <<'PYEOF'
import json, sys
p, d = sys.argv[1], sys.argv[2]
with open(p) as f: c = json.load(f)
if c.get("claude_dir") != d:
    c["claude_dir"] = d
    with open(p, "w") as f: json.dump(c, f, indent=2); f.write("\n")
PYEOF
"$HERE/bin/conductor" examples >/dev/null   # creates context/ with you/; each plugin you add on the Plugins page brings its folder
# The context folder shows on the Desktop as "Context": a link, so the app never needs macOS's Desktop permission.
OLD_CTX="$(readlink "$HOME/Desktop/Context" 2>/dev/null || true)"
if [ -L "$HOME/Desktop/Context" ] && { [ "$OLD_CTX" = "$HERE/context" ] || [ -f "$(dirname "$OLD_CTX")/CONDUCTOR.md" ] || [ ! -e "$OLD_CTX" ]; }; then
  # a link from an earlier install (maybe of a copy that moved, or one since deleted): point it here
  [ "$OLD_CTX" = "$HERE/context" ] || { ln -sfn "$HERE/context" "$HOME/Desktop/Context"; echo "Pointed Desktop/Context at $HERE/context."; }
elif [ -e "$HOME/Desktop/Context" ]; then
  echo "You already have a Desktop folder called Context, so it was left alone. Your Conductor context is in $HERE/context."
else
  mkdir -p "$HOME/Desktop" && ln -s "$HERE/context" "$HOME/Desktop/Context" && echo "Your Context folder is on the Desktop."
fi

# Register the hook for every Claude Code session (idempotent; keeps your other hooks; replaces a Conductor hook that
# points at another folder). The command does nothing if the hook file is gone, so deleting or moving this folder
# can never block your Claude Code sessions.
SETTINGS="$HOME/.claude/settings.json"
mkdir -p "$HOME/.claude"; [ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
python3 - "$SETTINGS" "$HERE/hooks/conductor_hook.py" <<'EOF'
import json, shutil, sys, time
path, hook = sys.argv[1], sys.argv[2]
try:
    with open(path) as f: s = json.load(f)
except ValueError as e:
    sys.exit(f"{path} isn't valid JSON ({e}). Fix it (or move it aside) and run install.sh again.")
cmd = {"type": "command", "command": f'test -f "{hook}" || exit 0; python3 -I "{hook}"', "timeout": 5}
hooks = s.setdefault("hooks", {})
changed = False
for ev in ["SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Notification", "Stop", "SessionEnd"]:
    lst = hooks.setdefault(ev, [])
    for g in lst:   # drop Conductor hooks that aren't exactly this one (an older command, or another folder)
        keep = [h for h in g.get("hooks", []) if "conductor_hook.py" not in h.get("command", "") or h.get("command") == cmd["command"]]
        if len(keep) != len(g.get("hooks", [])): g["hooks"] = keep; changed = True
    lst[:] = [g for g in lst if g.get("hooks")]
    if not any(h.get("command") == cmd["command"] for g in lst for h in g.get("hooks", [])):
        lst.append({"matcher": "*", "hooks": [cmd]} if ev in ("PreToolUse", "PostToolUse", "PostToolUseFailure") else {"hooks": [cmd]}); changed = True
if changed:
    shutil.copy(path, path + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
    with open(path, "w") as f: json.dump(s, f, indent=2)
    print("Hook registered in", path, "(the old file is backed up next to it)")
else: print("Hook already registered.")
EOF

# Shell wrapper: plain `claude` opens the main agent when it isn't open yet. An older copy of the block is replaced.
# macOS Terminal starts login shells: zsh reads ~/.zshrc, bash reads ~/.bash_profile (not ~/.bashrc).
SHELL_RC="$HOME/.zshrc"; [ "${SHELL##*/}" = "bash" ] && SHELL_RC="$HOME/.bash_profile"
touch "$SHELL_RC"
# The block is filled in by Python, not sed, so a folder name with & or # in it can't break it; an existing block is
# replaced only when it differs (e.g. this folder moved).
python3 - "$SHELL_RC" "$HERE/shell/claude-wrapper.sh" "$HERE" <<'PYEOF'
import re, shutil, sys, time
rc, tpl, here = sys.argv[1:4]
with open(tpl) as f: block = f.read().replace("__HOME__", here).strip("\n") + "\n"
with open(rc) as f: s = f.read()
pat = re.compile(r"\n?# >>> conductor >>>.*?# <<< conductor <<<\n?", re.S)
m = pat.search(s)
if m and m.group(0).strip("\n") == block.strip("\n"): sys.exit(0)
shutil.copy(rc, rc + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
s = pat.sub(lambda _: "\n" + block, s) if m else s.rstrip("\n") + "\n\n" + block
with open(rc, "w") as f: f.write(s)
print(("Updated" if m else "Added") + f" the claude wrapper in {rc} (open a new terminal to use it).")
PYEOF

echo "Checking which Claude models your plan includes (a one-word request to each)..."
"$HERE/bin/conductor" models --refresh || echo "Couldn't check. Open claude once to log in, then run: conductor models --refresh"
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
  echo "Claude Dashboard will start at login. To turn that off, delete $AGENT"
fi
bash "$HERE/app/build.sh" "$APP_DIR"
echo
echo "Done. Look for ○ in the menu bar (● = Bob open, 2● = two Workers running)."
echo "Type claude in a new terminal to open Bob, the lead agent (command claude = plain Claude Code)."
echo "Writing, Modeling, Slides and AI Check come added. The first three each have a folder in the Context folder on your Desktop. Drop a few samples"
echo "of your own work in, then click Learn on the Context tab. Add more on the dashboard's Plugins page (Studying, Recruiting"
echo "and Reading list use their own folders, which their windows help you set up)."
echo "The usage budget and monthly usage alerts read the Claude Usage tool's rate_limits.json (this installer doesn't set that up:"
echo "install Claude Usage too). Set rate_limits_path in config.json if yours lives elsewhere."
echo "Optional, for the Word, PowerPoint, Excel and PDF scripts Workers use: pip3 install python-docx python-pptx openpyxl lxml pymupdf"
echo "The dashboard opens a short setup window the first time: your Claude login, your name, plugins and five quick questions."
echo "More in $HERE/QUICKSTART.md (the ? button). To remove Claude Dashboard: bash $HERE/uninstall.sh"
