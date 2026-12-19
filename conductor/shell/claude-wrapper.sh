
# >>> conductor >>>
# Plain `claude` opens the main agent (`conductor start --here`: his model from Settings, his manual, the added plugins' skills) when it
# isn't open yet. When it is, you get an ordinary session plus a one-line tip. Anything with arguments (claude -p ...,
# --resume, automations) runs plain claude, so scheduled jobs are unaffected. `command claude` = plain claude.
# install.sh rewrites this block; remove it to turn the wrapper off.
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac   # where `conductor` is linked
claude() {
  if [ ! -x "__HOME__/bin/conductor" ]; then command claude "$@"; return; fi   # Conductor moved or removed: plain claude
  if [ $# -eq 0 ] && [ -z "$CLAUDECODE" ]; then
    if "__HOME__/bin/conductor" live 2>/dev/null; then
      echo "Tip: the main agent is already open, so this is an ordinary session. Hand it work from the dashboard, or run: conductor start"
      command claude
      return
    fi
    "__HOME__/bin/conductor" start --here   # Bob in this terminal: his model, manual and the added plugins' skills
    return
  fi
  command claude "$@"
}
# <<< conductor <<<
