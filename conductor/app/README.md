# Claude Dashboard (the Mac app)

Menu bar item + dashboard window for Conductor. SwiftUI, standard frameworks only. Build: `bash app/build.sh` (compiles
`Sources/*.swift` into `/Applications/Claude Apps/Claude Dashboard.app` and restarts it). The app never writes state:
it reads `conductor json` and runs `conductor` commands for every button.

| File | What's in it |
|---|---|
| `Model.swift` | paths, `runCLI`, the types parsed from `conductor json`, and `Store` (watches `state/`, refreshes, runs actions) |
| `Theme.swift` | colors, theme, the little Claude figure (also the app icon) |
| `Components.swift` | small shared views and formatters: `Card`, `StatusPill`, `ago`, `money`, `tokens` |
| `Dashboard.swift` | the window's tab bar and tab container |
| `AgentsTab.swift` | Agents tab: drop zone, capacity, Bob's and Steve's rows, Workers, Inbox, activity, locks |
| `WorkerChanges.swift` | a Worker's "Changes (N)" button and sheet: files it changed, diffs, Accept / Revert |
| `UsageTab.swift` | Usage tab: tiles, charts, cost by plugin |
| `ContextTab.swift` | Context tab: buckets with Learn, health badges |
| `HistoryTab.swift` | History tab |
| `Plugins.swift` | Plugins page, `PluginWindows` (one window per plugin), the work plugin window (Studying, Writing, Modeling, Slides, Reading list) |
| `PluginInstall.swift` | the Plugins page's sheets: Add from Link… (preview, then add) and Connectors… (status dots, Refresh) |
| `Recruiting.swift` | Recruiting window: technical prep card + pipeline |
| `AICheck.swift` | AI Check window |
| `Settings.swift` | Settings (gear) and Quick Start (?) |
| `Welcome.swift` | the first-run setup window (login, name, plugins, five questions), shown while `setup_done` is false; Settings > Run setup again |
| `Notifications.swift` | notifications and in-app banners |
| `AppDelegate.swift` | menu bar item, dashboard window, app lifecycle |
| `Main.swift` | entry point and the test flags (below) |

**Refreshing (2026-12-18):** `Store` watches `state/` (FSEvents) and refreshes when something there changes, at most once
every 2 s, plus a 15 s fallback for things outside `state/` (dead processes, the budget reading, "ago" labels). Caches
(`reply_cache.json`, `cost_cache.json`), Worker logs, `run/` and `backups/` are ignored. The CLI skips writes that
wouldn't change a file, so reading the feed never wakes the app. `--watch-test` checks all of that.

**Test flags** (run the binary in the app bundle, `"/Applications/Claude Apps/Claude Dashboard.app/Contents/MacOS/Claude Dashboard" <flag>`; each draws offscreen and exits, and AppKit controls show as yellow placeholders in `--render-*` PNGs):
`--render-agents out.png`, `--render-usage out.png`, `--render-context out.png`, `--render-history out.png [--open-first]`,
`--render-plugins out.png`, `--render-plugin-sheet page|install|connectors out.png [link]`, `--render-settings out.png [--dark]`,
`--render-welcome out.png [--step 0-4] [--dark]`, `--render-header out.png`, `--render-recruiting out.png [--dark]`,
`--render-changes <worker id> out.png`, `--render-aicheck out.png file… [--synth]`, `--menubar-test out.png` (the menu bar
item at 4x), `--watch-test` (the state/ watcher), `--notify-test` (posts one test banner), `--icon out.png [size] [--bg #hex --fg #hex]`.

New screen: add a file here (the build picks up every `Sources/*.swift`), keep shared bits in `Components.swift`.
