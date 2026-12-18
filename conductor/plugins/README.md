# Plugins

Optional add-ons for Claude Dashboard. Each folder here is one plugin with a `plugin.json`. The dashboard's **Plugins** page (top left) lists them by section. Installed ones have Open. `catalog.json` lists known plugins that aren't installed here, shown greyed. Opening one never changes the main dashboard window.

## Ports (2026-12-18)
A plugin plugs into core through ports. Every port is optional; core reads them in `core/ports.py` and never imports or runs a plugin's code there. **Deleting any plugin folder never breaks the app** (`tests/test_plugins.py` checks every plugin). Its context folder stays.

| Port | Put in the plugin folder | What core does with it |
|---|---|---|
| manifest | `plugin.json` | lists it on the Plugins page (keys below) |
| workers | `playbooks/<name>/PLAYBOOK.md` | lists it in `conductor playbooks` and DIRECTORY.md, spawns it like a core playbook. A core playbook with the same id wins. |
| context | `context-template/<bucket>/README.md` (`# Title`, `Use for: …`) | `conductor examples` creates `context/<bucket>/` with that README if missing. Never overwrites or deletes. `"learn": false` in plugin.json makes the plugin's buckets plain context (no Learn). |
| tools | `tools/<name>.py`, its docstring's first line = how to run it | lists each one in the brief of this plugin's Workers, to run before doing the job by hand (after any core `tools/` scripts its playbook names in a `tools:` header). Files starting with `_` are helpers, not listed. `conductor tools` shows them all. |
| skills | `skills/<name>/SKILL.md`, and/or `"skills": ["<name>"]` | a `skills/` folder is loaded (`--plugin-dir`) only for this plugin's Workers; named skills are listed in their brief. Either keeps skills on even if the playbook says `skills: none`. |

Playbooks Bob uses on their own (proofread, voice-pass, model-formatting and the rest) live in core `playbooks/`; a plugin lists them in `workers` to show them.

Shipped (2026-12-18): **Writing**, **Modeling**, **Equity Research**, **PowerPoint** (work: each brings its Context folder; their Workers' playbooks are in core `playbooks/`), **Studying** and **Recruiting** (their own Desktop folders, no Context folder), **Morning Brief** and **AI Check** (launchers).

**Added vs installed (2026-12-18):** a plugin folder here is *installed*; the user *adds* it on the Plugins page (Add button, or `conductor plugins add <id>`; `remove` takes it off). config.json `plugins_added` lists the added ones; a new install starts with `["ai-check"]`, and a config without the key counts every installed plugin as added. Only added plugins bring context folders, Workers and tools (`ports.added()`). Removing never deletes a folder or file.

## plugin.json keys
- `name`, `icon` (an SF Symbol name), `section` (`professional`, `studying` or `general`), `order` within the section, `about` (one line).
- `opens`: `app` (launch the macOS app at `app`) or `window` (a dashboard window; `view` names it: `work`, `ai-check`, `recruiting`; `data` is a script in this folder that prints JSON).
- `buckets`: context buckets its window shows, in order (may include a core bucket or another plugin's). `workers`: playbook ids its window shows by role.
- `learn`: `false` for plain-context buckets (Context folders that `conductor learn` never writes notes into). `skills`: skill names its Workers use.
- `folder_config` + `folder_default`: the plugin's own folder, a config.json key with a default (Studying: `studying_folder`, `~/Desktop/Studying`; Recruiting: `recruiting_folder`, `~/Desktop/Recruiting`). The plugin opens either way; its window sets the folder up. Personal paths live in config.json, never in this folder.
- `setup`: `terms` (Studying: `conductor plugins setup studying --system semester|quarter [--summer] [--folder P]` makes `Classes/<F26|W27|S27|Su27>`, `Classes/Archive/`, `Extracurricular/`) or `track` (Recruiting: `conductor plugins setup recruiting --track "<what you're recruiting for>" [--folder P]` saves `recruiting_track` and starts `Technical Prep Items/Technical Prep.md` from `tracker-template.md` with the areas in `tracks.json`).
- `requires`: a file under the plugin folder or the tool folder that must exist (else the plugin shows greyed). `needs_config`: a config.json key that must point to an existing folder, else the plugin is hidden (older form of `folder_config`).

Plugins only read, except their setup, which only creates folders and a starter tracker and never overwrites or moves a file. None of them send anything or touch a calendar, Reminders or notes.
