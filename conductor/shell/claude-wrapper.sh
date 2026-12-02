
# >>> conductor >>>
# Plain `claude` always opens a Conductor (lead session, Opus, with its manual), named Ted, George or Jeff (the first
# free name; max 3). Anything with arguments (claude -p ..., --resume, automations) runs plain claude, so scheduled jobs
# are unaffected. `command claude` = plain claude. Remove this block to turn it off.
claude() {
  if [ $# -eq 0 ] && [ -z "$CLAUDECODE" ]; then
    local name; name=$("__HOME__/bin/conductor" next-name 2>/dev/null)
    if [ -z "$name" ]; then echo "3 Conductors are already open (Ted, George and Jeff). Use one of them, or close one first."; return 1; fi
    CONDUCTOR_ROLE=conductor CONDUCTOR_RANK=0 CONDUCTOR_NAME="$name" CONDUCTOR_HOME="__HOME__" command claude \
      --model "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("conductor_model","claude-opus-5-5"))' "__HOME__/config.json" 2>/dev/null || echo claude-opus-5-5)" \
      -n "$name" --append-system-prompt-file "__HOME__/CONDUCTOR.md"
    return
  fi
  command claude "$@"
}
# <<< conductor <<<
