
# >>> conductor >>>
# Plain `claude` always opens a Conductor (lead session, Opus, with its manual). If one is already open, the new one
# is "Conductor 2" (same rank) for a parallel project. Max 3 Conductors. Anything with arguments (claude -p ..., --resume, automations)
# runs plain claude, so scheduled jobs are unaffected. `command claude` = plain claude. Remove this block to turn it off.
claude() {
  if [ $# -eq 0 ] && [ -z "$CLAUDECODE" ]; then
    local n; n=$("__HOME__/bin/conductor" count 2>/dev/null || echo 0)
    if [ "$n" -ge 3 ] 2>/dev/null; then echo "3 Conductors are already open (the max). Use one of those, or close one first."; return 1; fi
    local name="Conductor"; [ "$n" -gt 0 ] 2>/dev/null && name="Conductor $((n + 1))"
    CONDUCTOR_ROLE=conductor CONDUCTOR_RANK=0 CONDUCTOR_NAME="$name" CONDUCTOR_HOME="__HOME__" command claude \
      --model "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("conductor_model","claude-opus-5-5"))' "__HOME__/config.json" 2>/dev/null || echo claude-opus-5-5)" \
      -n "$name" --append-system-prompt-file "__HOME__/CONDUCTOR.md"
    return
  fi
  command claude "$@"
}
# <<< conductor <<<
