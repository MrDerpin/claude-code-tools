
# >>> conductor >>>
# Plain `claude` opens the main agent (Opus, with its manual, named from config.json main_name, Bob by default) when it
# isn't open yet. When it is, you get an ordinary session plus a one-line tip. Anything with arguments (claude -p ...,
# --resume, automations) runs plain claude, so scheduled jobs are unaffected. `command claude` = plain claude.
# install.sh rewrites this block; remove it to turn the wrapper off.
claude() {
  if [ $# -eq 0 ] && [ -z "$CLAUDECODE" ]; then
    if "__HOME__/bin/conductor" live 2>/dev/null; then
      echo "Tip: the main agent is already open, so this is an ordinary session. Hand it work from the dashboard, or run: conductor start"
      command claude
      return
    fi
    local cfg; cfg=$(python3 -c 'import json,sys
try: c = json.load(open(sys.argv[1]))
except Exception: c = {}
print(c.get("conductor_model") or "claude-opus-5-5", c.get("main_name") or "Bob", sep="\t")' "__HOME__/config.json" 2>/dev/null)
    local model="${cfg%%	*}" name="${cfg#*	}"
    [ -z "$cfg" ] && model=claude-opus-5-5 && name=Bob
    CONDUCTOR_ROLE=main CONDUCTOR_RANK=0 CONDUCTOR_NAME="$name" CONDUCTOR_HOME="__HOME__" command claude \
      --model "$model" -n "$name" --append-system-prompt-file "__HOME__/CONDUCTOR.md"
    return
  fi
  command claude "$@"
}
# <<< conductor <<<
