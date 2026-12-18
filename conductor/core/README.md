# core

The Conductor backend, as a Python package (standard library only). `bin/conductor` is a 14-line launcher for
`core/cli.py`. Agents, the hook and the dashboard all go through `conductor`; nothing imports `core` from outside it
except that launcher.

Built out in stages (design: `steve/plans/2026-12-17-backend-rebuild-design.md`).

| Module | Job | Imports from |
|---|---|---|
| `config.py` | paths, `config.json` (`cfg()`), display names, colors, model labels, `die()` | nothing of ours |
| `store.py` | reading/writing `state/` (atomic JSON files) and the two event feeds | config |
| `platform_mac.py` | everything Mac-specific: Terminal windows/tabs, launch scripts, background `claude` runs | store |
| `budget.py` | budget mode (conserve / normal / burn) and the Worker cap | config, store |
| `ports.py` | the plugin registry: the one place core reads `plugins/<id>/` (manifest, playbooks, context templates, tools, skills); `installed()` = on disk, `added()` = on the user's list (`plugins_added`); also lists core `tools/` with the same lister | config |
| `playbooks.py` | reading PLAYBOOK.md headers (core `playbooks/`, then each plugin's), writing `DIRECTORY.md` | config, ports |
| `cost.py` | reply costs from session transcripts (cached) | config, store |
| `registry.py` | sessions and Workers on record, `refresh()` (dead processes, archiving, old-file pruning) | config, store, cost |
| `locks.py` | file locks: listing, releasing | config, store |
| `history.py` | History rows, `tidy()` (one readable line, no model), the overlap check | config, store, registry |
| `usage.py` | usage totals by period, each main agent's share of the window, monthly alerts | config, store, budget, cost, registry |
| `models.py` | which Claude models this login can use: a one-word check per model, cached in `state/models.json` | config, store |
| `settings.py` | the Settings sheet's data (models limited to usable ones) and look-alike color warnings | config, playbooks, models |
| `context.py` | the context folder's buckets (You + the plugins' context port), READMEs, INDEX.md, the no-model drop matcher | config, ports |
| `plugins.py` | the Plugins page's list (availability, Workers by role) and the not-yet-installed catalog, Studying's term setup | config, store, playbooks, ports |
| `workers.py` | starting/stopping Workers (with the core tools their playbook names and their plugin's tools and skills), passing their start/end updates to their owner | most of the above |
| `cli.py` | every `conductor` command (`cmd_<name>`), the `COMMANDS` table and `main()`: parse, call the modules above, print | all of the above |

Plugin ports (stage 4, 2026-12-18): a plugin folder brings its own playbooks, context template, tools and skills;
`ports.py` reads them and nothing in core imports a plugin. See `plugins/README.md`; `tests/test_plugins.py` deletes
each plugin in turn and checks nothing breaks. Orchestrator Bob's routing and Worker borrowing were removed in stage 3 (2026-12-18). The commands moved from
`bin/conductor` into `cli.py` the same day. A command that re-runs the CLI (Settings' color check, a Worker's question
chat) uses `cli.CLI`, the path of `bin/conductor`. To add a command: write `cmd_<name>(a)` in `cli.py` with a one-line
docstring (it becomes its `conductor help` line) and add it to `COMMANDS`; put any logic it needs in the module it
belongs to.

Who's who: `registry.is_main(session)` is the one test for the main agent (role `main`, or `conductor` on sessions from
before 2026-12-18); `live_main()` and `live_dev()` return the open main agent and Steve; `alive_parent(sid)` says whether
a Worker's owner is still open; `session_name(sid)` gives an owner's display name.

## Rules
- Imports only point down the table: a module never imports one listed below it. No circular imports.
- Only `ports.py` reads a plugin's folder (`plugins.py` adds the availability checks; `conductor plugins --data` runs a window plugin's read-only data script). Core never imports plugin code.
- Only `store.py` writes files in `state/` (atomically, and only when the content changes, so the app's watcher isn't woken for nothing) and appends the feeds; other modules name their own folders through `d()`. Only `platform_mac.py` uses AppleScript or Terminal.
- A Windows port would add `platform_windows.py` with the same functions, and nothing else would change.
- No behavior changes during a move: `python3 -m unittest discover -s tests` must pass before and after.

## Playbook header fields (read by `playbooks.py`)
```
---
role: Proofreader          # name shown on the dashboard
model: haiku               # haiku | sonnet | opus (or a full model id)
skills: none               # optional: start the Worker without the skills list (~6k tokens less every turn)
color: "#E0408F"
use_when: One line the main agent reads to pick this playbook.
hidden: true               # optional: left out of DIRECTORY.md
---
```
Set `skills: none` unless the playbook may use a skill (deck-polish and writeup-formatting can use the pptx/docx
skills). A plugin that declares skills (or ships a `skills/` folder) keeps them on for its Workers anyway.
