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
| `UsageTab.swift` | Usage tab: tiles and charts |
| `ContextTab.swift` | Context tab: buckets with Learn |
| `HistoryTab.swift` | History tab |
| `Plugins.swift` | Plugins page, `PluginWindows` (one window per plugin), the work plugin window (Studying) |
| `Recruiting.swift` | Recruiting window: technical prep card + pipeline |
| `AICheck.swift` | AI Check window |
| `Settings.swift` | Settings (gear) and Quick Start (?) |
| `Notifications.swift` | notifications and in-app banners |
| `AppDelegate.swift` | menu bar item, dashboard window, app lifecycle, hotkeys |
| `Main.swift` | entry point and the test flags (`--render-*`, `--menubar-test`, `--hotkey-test <out>`, `--watch-test`, ...) |

**Refreshing (2026-12-18):** `Store` watches `state/` (FSEvents) and refreshes when something there changes, at most once
every 2 s, plus a 15 s fallback for things outside `state/` (dead processes, the budget reading, "ago" labels). Caches
(`reply_cache.json`, `cost_cache.json`), Worker logs, `run/` and `backups/` are ignored. The CLI skips writes that
wouldn't change a file, so reading the feed never wakes the app. `--watch-test` checks all of that.

New screen: add a file here (the build picks up every `Sources/*.swift`), keep shared bits in `Components.swift`.
