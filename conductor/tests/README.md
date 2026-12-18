# tests

Tests for the backend: the `conductor` CLI and the session hook. Standard library only, no installs.

Run them from the Conductor folder:

```
python3 -m unittest discover -s tests
```

About 60 tests, around 10 seconds. Every one must pass before and after any change to `bin/`, `hooks/` or (later) `core/`.

## What's here
- `helpers.py`: the harness. Each test gets a throwaway Conductor home (CONDUCTOR_HOME in a temp folder), so the live `state/`, `config.json` and `context/` are never touched. `claude` and `osascript` are swapped for stand-ins that only record how they were called, so no test starts a real session, spends tokens or opens a Terminal window.
- `test_hook.py`: session records, the lock ladder, notices handed to the main agent (Bob) or Steve.
- `test_workers.py`: budget modes and caps, spawn, progress/done/ask/tell, kill, clear, dead-process cleanup.
- `test_cli.py`: the dashboard's `json` feed (every key the app reads), say, notes, locks, settings, playbooks, plugins, context buckets, Steve, History and Usage feeds.

## What's not here (on purpose)
Stage 3 (2026-12-18) added `MainAgent` in `test_cli.py`: drops go to the open main agent or open them with the task, `start`/`claim`/`live` handle one main agent, and the Orchestrator's commands are gone. The Swift app has its own render flags (see the dashboard guide), not tests here.

## Writing a new test
Subclass `ConductorTest`. Use `self.cli(...)` / `self.cli_json(...)` to run a command, `self.hook(event, session_id, ...)` to fire the hook, `self.start_session(...)` and `self.make_worker(...)` to set up state, and `self.calls("claude")` to see what would have been launched.
