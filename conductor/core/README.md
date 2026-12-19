# core

The Conductor backend, as a Python package (standard library only). `bin/conductor` is a 14-line launcher for
`core/cli.py`. Agents, the hook and the dashboard all go through `conductor`; nothing imports `core` from outside it
except that launcher.

Built out in stages (design: `steve/plans/2026-12-17-backend-rebuild-design.md`).

| Module | Job | Imports from |
|---|---|---|
| `config.py` | paths, `config.json` (`cfg()`, `save_config()`: 2-space indent, non-ASCII kept), display names, colors, model labels, `die()` | nothing of ours |
| `store.py` | reading/writing `state/` (atomic JSON files) and the two event feeds | config |
| `platform_mac.py` | everything Mac-specific: Terminal windows/tabs, launch scripts, background `claude` runs | store |
| `budget.py` | budget mode (conserve / normal / burn) and the Worker cap | config, store |
| `ports.py` | the plugin registry: the one place core reads `plugins/<id>/` (manifest, playbooks, context templates, tools, skills); `installed()` = on disk, `added()` = on the user's list (`plugins_added`); also lists core `tools/` with the same lister | config |
| `playbooks.py` | reading PLAYBOOK.md headers (core `playbooks/`, then each plugin's), writing `DIRECTORY.md` | config, ports |
| `cost.py` | reply costs from session transcripts (cached) | config, store |
| `snapshots.py` | copies of the files a Worker changes (state/snapshots/<id>/; names never repeat, copies never overwritten), their diffs, revert/undo (an undo never loses later edits) and accept (`conductor changes/revert/accept`), what's still reviewable | config, store |
| `registry.py` | sessions and Workers on record, `refresh()` (dead processes, archiving, old-file pruning) | config, store, cost |
| `locks.py` | file locks: listing, releasing | config, store |
| `drop_rules.py` | which dashboard drops skip the main agent for a suggestions-only Worker (a rule table, no model) | config |
| `history.py` | History rows, `tidy()` (one readable line, no model), the overlap check | config, store, registry |
| `usage.py` | usage totals by period, each main agent's share of the window, monthly alerts, cost per plugin and the weekly recap | config, store, budget, ports, playbooks, cost, registry |
| `models.py` | which Claude models this login can use: a one-word check per model, cached in `state/models.json` | config, store |
| `outcome.py` | final reports by Haiku: the hook starts `conductor _final_report` when Bob ends a work turn without one; one headless call turns his last reply into the status line and History outcome | config, store |
| `connectors.py` | the MCP connectors the user's Claude has (`claude mcp list`, cached in `state/connectors.json`), matching a plugin's `connectors` (exact names only; a name or `{name, tools, deny}`), the `--allowedTools` / `--disallowedTools` patterns for its Workers | store |
| `settings.py` | the Settings sheet's data (models limited to usable ones) and look-alike color warnings | config, playbooks, models |
| `context.py` | the context folder's buckets (You + the plugins' context port), READMEs, INDEX.md, the no-model drop matcher, each bucket's health | config, ports |
| `plugins.py` | the Plugins page's list (availability, Workers by role, needs setup) and the not-yet-installed catalog, add/remove (ids in any case), Studying's term setup | config, playbooks, ports, connectors |
| `plugin_install.py` | installing from a link: fetch (`git clone --depth 1` into `state/plugin-downloads/`), the plain-English preview (never raises), install (`.source.json`, `--commit` pinning, a minimal `.claude-plugin/plugin.json`), uninstall (to the Trash). Reads a downloaded folder before it's a plugin; never runs anything from it, and refuses anything Claude Code would load besides skills | config, store, connectors, context, playbooks, plugins, ports |
| `welcome.py` | the app's first-run setup window: `welcome status` (login, models, name, plugins, the five questions) and `welcome save` (name, plugins, answers into context/you/About me.md (replacing an earlier setup section), `setup_done`) | config, models, plugins, settings |
| `workers.py` | starting/stopping Workers (with the core tools their playbook names and their plugin's tools and skills), passing their end updates to their owner | most of the above |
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
tools: proof_check, fix_dashes   # optional: tools/ scripts named in the Worker's brief (`conductor tools`)
---
```
Set `skills: none` unless the playbook may use a skill (deck-polish and writeup-formatting can use the pptx/docx
skills). A plugin that declares skills (or ships a `skills/` folder) keeps them on for its Workers anyway.
