# Conductor

See the repository's README.md (one folder up) and QUICKSTART.md here for what it is and how to install it. `CONDUCTOR.md` is the lead session's manual, `playbooks/` holds the worker briefs, `bin/conductor` is the CLI, `hooks/conductor_hook.py` the session hook, `app/` the menu bar app + dashboard. `CONDUCTOR.md` and `playbooks/_worker-base.md` are loaded into every session, so keep them short; details go in `directory/*.md` guides (`conductor guide <name>`). After changing the Swift, run `bash app/build.sh`. After editing playbooks, run `conductor playbooks --write`.
