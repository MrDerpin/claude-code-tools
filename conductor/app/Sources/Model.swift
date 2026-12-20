// Paths, the CLI bridge (runCLI), the data types parsed from `conductor json`, and the Store that keeps them fresh.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications
import CoreServices

// MARK: - Paths

let toolFolder: String = {
    if let f = Bundle.main.object(forInfoDictionaryKey: "ToolFolder") as? String, !f.isEmpty {
        return (f as NSString).expandingTildeInPath
    }
    return NSHomeDirectory() + "/Conductor"
}()
let cliPath = toolFolder + "/bin/conductor"

@discardableResult
func runCLI(_ args: [String]) -> Data { runCLIResult(args).out }

/// Like runCLI, but also returns the exit status and stderr (for Settings, which shows the CLI's refusal text).
func runCLIResult(_ args: [String]) -> (ok: Bool, out: Data, err: String) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    p.arguments = ["python3", cliPath] + args
    var env = ProcessInfo.processInfo.environment
    env["PATH"] = NSHomeDirectory() + "/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    p.environment = env
    let out = Pipe(), err = Pipe()
    p.standardOutput = out
    p.standardError = err
    do { try p.run() } catch { return (false, Data(), "Couldn't run the conductor command.") }
    var e = Data()   // stderr is drained on its own thread so a long error can't fill the pipe and stall the CLI
    let errDone = DispatchSemaphore(value: 0)
    DispatchQueue.global().async { e = err.fileHandleForReading.readDataToEndOfFile(); errDone.signal() }
    let data = out.fileHandleForReading.readDataToEndOfFile()
    errDone.wait()
    p.waitUntilExit()
    return (p.terminationStatus == 0, data, String(data: e, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "")
}

// MARK: - Model (loosely parsed so a missing field never breaks the UI)

typealias J = [String: Any]
extension Dictionary where Key == String, Value == Any {
    func s(_ k: String) -> String { self[k] is NSNull ? "" : ((self[k] as? String) ?? (self[k].map { "\($0)" } ?? "")) }   // JSON null = ""
    func d(_ k: String) -> Double? { (self[k] as? NSNumber)?.doubleValue }
    func i(_ k: String) -> Int? { (self[k] as? NSNumber)?.intValue }
    func b(_ k: String) -> Bool { (self[k] as? Bool) ?? false }
}

struct Worker: Identifiable {
    let id, role, color, model, status, task, activity, progress, summary, playbook, parent, question: String
    let rank: Int; let spawnedAt: Double; let headless, hasResult: Bool; let cost: Double
    let changes: Int   // files it changed that can still be reviewed (WorkerChanges.swift)
    let reviewable: Int   // changed, or reverted with Undo still possible: the Changes button shows while this is above 0
    var live: Bool { ["starting", "working", "idle"].contains(status) }
    var active: Bool { live || status == "needs_you" }   // still running or waiting on an answer: it can be stopped
    init(_ j: J) {
        id = j.s("id"); role = j.s("role"); color = j.s("color"); model = j.s("model_label"); status = j.s("status")
        task = j.s("task"); activity = j.s("activity"); progress = j.s("progress"); summary = j.s("summary")
        playbook = j.s("playbook"); parent = j.s("parent"); question = j.s("question"); rank = j.i("rank") ?? 0; spawnedAt = j.d("spawned_at") ?? 0
        headless = j.b("headless"); hasResult = j.b("has_result"); cost = j.d("cost_cost") ?? 0
        changes = j.i("changes") ?? 0
        reviewable = j.i("reviewable") ?? changes   // older feeds don't send it
    }
}

struct Session: Identifiable {
    let id, model, status, activity, cwd, say, name: String
    let activityAt: Double
    let share: Double?
    let active: Bool   // working / needs you, or one of its Workers is running
    init(_ j: J) {
        share = j.d("usage_share"); active = j.b("active")
        id = j.s("id"); model = j.s("model_label"); status = j.s("status"); activity = j.s("activity")
        cwd = j.s("cwd_short"); say = j.s("say"); name = j.s("name"); activityAt = j.d("activity_at") ?? 0
    }
}

struct Event: Identifiable {
    let id = UUID(); let t: Double; let who, text, color: String
    init(_ j: J) { t = j.d("t") ?? 0; who = j.s("who"); text = j.s("text"); color = j.s("color") }
}

struct LockInfo: Identifiable {
    let id = UUID(); let path, who: String; let rank: Int
    init(_ j: J) { path = j.s("path_short"); who = j.s("who"); rank = j.i("rank") ?? 0 }
}

struct Budget {
    var used: Double?; var minutesLeft: Int?; var mode = "normal"; var why = ""; var cap = 3
    init() {}
    init(_ j: J) { used = j.d("used"); minutesLeft = j.i("minutes_left"); mode = j.s("mode"); why = j.s("why"); cap = j.i("cap") ?? 3 }
}

struct ExampleKind: Identifiable {
    let id: String; let title: String; let desc: String; let path: String; let files: Int; let state: String; let notesAt: Double?
    let custom: Bool; let learn: Bool
    let health: String; let healthReason: String; let canLearnNow: Bool   // context health (2026-12-18): "ok", "empty", "out of date"...
    var nested: Bool { id.contains("/") }   // any sub-bucket (none since t43 folded writing/formatting into writing)
    init(_ j: J) {
        id = j.s("kind"); title = j.s("title"); desc = j.s("desc"); path = j.s("path"); files = j.i("files") ?? 0
        state = j.s("state"); notesAt = j.d("notes_at")
        custom = (j["custom"] as? Bool) ?? false; learn = (j["learn"] as? Bool) ?? true
        health = j.s("health").isEmpty ? "ok" : j.s("health"); healthReason = j.s("health_reason"); canLearnNow = j.b("can_learn")
    }
}

struct AppSettings {
    var mainName = "Bob"
    var devName = "Steve"
    var colors: [String: String] = ["main": "#D97757", "worker": "#228B22", "dev": "#00A2FF"]
    var roles: [(id: String, role: String, color: String)] = []
    var notif: [String: Bool] = ["enabled": true, "finished": true, "needs_you": true, "usage": true]
    var warnings: [String] = []
    var mainModel = "", devModel = ""                       // model ids from Settings (2026-12-18)
    var mainModelLabel = "", devModelLabel = ""             // "Opus 5.5"
    var modelChoices: [(id: String, label: String, usable: Bool)] = []   // only models this login can use (core/models.py)
    var modelsChecked: Double = 0
    var userName = "", userPronouns = ""   // what agents call the user (2026-12-18)
    var secContact = ""                    // sec_user_agent: name + email the Model Builder sends to SEC EDGAR (2026-12-19)
    var setupDone = true                   // false: the app shows the setup window (Welcome.swift); true until the feed says otherwise
    init() {}
    init(_ j: J) {
        let m = j["models"] as? J ?? [:]
        userName = j.s("user_name"); userPronouns = j.s("user_pronouns"); secContact = j.s("sec_user_agent"); setupDone = (j["setup_done"] as? Bool) ?? true
        mainModel = m.s("main"); devModel = m.s("dev"); mainModelLabel = m.s("main_label"); devModelLabel = m.s("dev_label")
        modelChoices = ((j["model_choices"] as? [J]) ?? []).map { (id: $0.s("id"), label: $0.s("label"), usable: ($0["usable"] as? Bool) ?? true) }
        modelsChecked = j.d("models_checked") ?? 0
        if !j.s("main_name").isEmpty { mainName = j.s("main_name") }
        if !j.s("dev_name").isEmpty { devName = j.s("dev_name") }
        for (k, v) in (j["colors"] as? [String: String]) ?? [:] { colors[k] = v }
        roles = ((j["roles"] as? [J]) ?? []).map { (id: $0.s("id"), role: $0.s("role"), color: $0.s("color")) }
        for (k, v) in (j["notifications"] as? [String: Bool]) ?? [:] { notif[k] = v }
        warnings = ((j["warnings"] as? [J]) ?? []).map { $0.s("text") }
    }
}

struct UsageAlert { let id, title, body: String; let at: Double }

struct Snapshot {
    var settings = AppSettings()
    var usageAlerts: [UsageAlert] = []
    var examples: [ExampleKind] = []
    var examplesPath = toolFolder + "/context"   // the CLI sends the real path ("examples_path")
    var canLearn: Bool { examples.contains { $0.state == "ready" || $0.state == "stale" } }
    var now: Double = Date().timeIntervalSince1970
    var main: Session?             // the main agent, Bob (nil = not open); one main agent since 2026-12-18
    var mainName = "Bob"
    var dev: Session?              // Steve, the developer (nil = not open)
    var devStarting = false        // his Terminal is opening and his session isn't up yet (2026-12-05)
    var devName = "Steve"
    var maxWorkers = 6
    var roles: [(String, String)] = []   // (role, hex color) of each Worker playbook, for the Activity legend
    var workers: [Worker] = []
    var solo: [Session] = []
    var locks: [LockInfo] = []
    var events: [Event] = []
    var budget = Budget()
    var loaded = false
    var reviewWaiting: [ReviewWaiting] = []   // cleared Workers whose edits still wait for review (WorkerChanges.swift)
    var liveWorkers: [Worker] { workers.filter { $0.live } }
}

struct UsageRow: Identifiable {
    let id = UUID(); let wid, role, color, model, status, task: String; let t, cost, opus, saved: Double; let tokens: Int
    init(_ j: J) {
        wid = j.s("id"); role = j.s("role"); color = j.s("color"); model = j.s("model_label"); status = j.s("status")
        task = j.s("task"); t = j.d("t") ?? 0; cost = j.d("cost") ?? 0; opus = j.d("opus_cost") ?? 0
        saved = j.d("saved") ?? 0; tokens = j.i("tokens") ?? 0
    }
}
struct DayBar: Identifiable { let id: String; let label: String; let cost: Double; let tokens: Int }
struct ChartPoint: Identifiable { let id: Int; let label: String; let full: String; let cost: Double; let tokens: Int }
struct Usage {
    var totals: [String: (cost: Double, tokens: Int)] = [:]
    var days: [DayBar] = []
    var series: [String: [ChartPoint]] = [:]
    var rows: [UsageRow] = []
    var workersCost = 0.0, workersSaved = 0.0
    var mainCost: Double?
    var byPlugin: [PluginCost] = []   // last 7 days, `usage --by-plugin` (UsageTab.swift)
    var loaded = false, ledgerFound = true
}

final class Store: ObservableObject {
    @Published var usage = Usage()
    @Published var history: [HistoryRow] = []
    @Published var historyLoaded = false
    private var lastHistory = Date.distantPast
    @Published var pendingDrop: [URL] = []   // files dropped on the Dock icon, waiting for the drop sheet
    @Published var cliError = ""   // set when `conductor json` fails; the dashboard shows it in a red strip
    @Published var tab = 0   // opens on the Agents tab (the Orchestrator Bob tab was removed 2026-12-18)
    @Published var composing = false   // the "Type a task…" sheet (no files)
    @Published var sheet: AppSheet?    // Settings / Quick Start / setup / Plugins / a Worker's Changes
    /// Some sheet is on the dashboard (one of `sheet`, or the drop / typed-task sheet): don't put another one over it.
    var sheetUp: Bool { sheet != nil || !pendingDrop.isEmpty || composing }
    private var lastUsage = Date.distantPast
    @Published var snap = Snapshot()
    @Published var plugins: [PluginInfo] = []   // Plugins menu; reloaded every ~30 s and after each change (reloadPlugins)
    private var lastPlugins = Date.distantPast   // main thread only, like pluginGen
    private var pluginGen = 0
    @Published var tick = false  // flips every 2 s on its own timer (no CLI call); animates working Workers
    var onChange: ((Snapshot) -> Void)?
    private var timer: Timer?, tickTimer: Timer?
    private let q = DispatchQueue(label: "conductor.poll")
    private var stream: FSEventStreamRef?
    private var lastRefresh = Date.distantPast
    private var pending = false
    private(set) var refreshCount = 0   // for --watch-test

    /// Stage 5 (2026-12-18): instead of running `conductor json` every 2 s, watch state/ and refresh when something there
    /// changes, at most once every 2 s (so a busy session never costs more than the old polling), plus a 15 s fallback
    /// for what doesn't touch state/: dead processes, the budget reading, "ago" labels. Caches, Worker logs and launch
    /// scripts are ignored (they change without anything on screen changing). The CLI writes state/ only when a value
    /// actually changes (store.write_json), so reading the feed can't wake the app again.
    static let fallback: TimeInterval = 15, minGap: TimeInterval = 2
    static let ignored = ["/reply_cache.json", "/cost_cache.json", "/logs/", "/run/", "/backups/", "/.watch-", "/plugin-downloads/"]

    func start() {
        refresh()
        watchState()
        timer = Timer.scheduledTimer(withTimeInterval: Store.fallback, repeats: true) { [weak self] _ in self?.refresh() }
        tickTimer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in   // animates working robots only
            guard let self = self else { return }
            if self.snap.workers.contains(where: { $0.status == "working" }) || self.tick { self.tick.toggle() }
        }
    }

    /// Something in state/ changed (main thread): refresh now, or once the 2 s gap since the last refresh is up.
    func stateChanged() {
        let wait = Store.minGap - Date().timeIntervalSince(lastRefresh)
        if wait <= 0 { refresh(); return }
        guard !pending else { return }
        pending = true
        DispatchQueue.main.asyncAfter(deadline: .now() + wait) { [weak self] in self?.pending = false; self?.refresh() }
    }

    private func watchState() {
        let dir = toolFolder + "/state"
        try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
        var ctx = FSEventStreamContext(version: 0, info: Unmanaged.passUnretained(self).toOpaque(), retain: nil, release: nil, copyDescription: nil)
        let cb: FSEventStreamCallback = { _, info, _, paths, _, _ in
            guard let info = info else { return }
            let store = Unmanaged<Store>.fromOpaque(info).takeUnretainedValue()
            let ps = (unsafeBitCast(paths, to: NSArray.self) as? [String]) ?? []
            if ps.contains(where: { p in !Store.ignored.contains(where: { p.contains($0) }) }) {
                DispatchQueue.main.async { store.stateChanged() }
            }
        }
        let flags = UInt32(kFSEventStreamCreateFlagFileEvents | kFSEventStreamCreateFlagNoDefer | kFSEventStreamCreateFlagUseCFTypes)
        stream = FSEventStreamCreate(nil, cb, &ctx, [dir] as CFArray, FSEventStreamEventId(kFSEventStreamEventIdSinceNow), 0.3, flags)
        if let s = stream { FSEventStreamSetDispatchQueue(s, DispatchQueue.main); FSEventStreamStart(s) }
    }

    func refresh() {
        lastRefresh = Date(); refreshCount += 1
        let tab = self.tab   // read on the main thread; the work below runs on the poll queue
        if Date().timeIntervalSince(lastPlugins) > 30 { reloadPlugins() }
        q.async {
            let res = runCLIResult(["json"])
            guard let j = (try? JSONSerialization.jsonObject(with: res.out)) as? J else {
                // python3 missing, a wrong tool folder or a crash: say so instead of showing "not open" forever
                let why = res.err.split(separator: "\n").last.map(String.init) ?? ""
                DispatchQueue.main.async { self.cliError = why.isEmpty ? "The conductor command gave no answer." : why }
                return
            }
            DispatchQueue.main.async { if !self.cliError.isEmpty { self.cliError = "" } }
            var s = Snapshot()
            s.loaded = true
            s.now = j.d("now") ?? Date().timeIntervalSince1970
            if let m = j["main"] as? J { s.main = Session(m) }
            if !j.s("main_name").isEmpty { s.mainName = j.s("main_name") }
            if let dv = j["dev"] as? J { s.dev = Session(dv) }
            s.devStarting = (j["dev_starting"] as? Bool) ?? false
            if !j.s("dev_name").isEmpty { s.devName = j.s("dev_name") }
            s.maxWorkers = j.i("max_workers") ?? 6
            if let st = j["settings"] as? J { s.settings = AppSettings(st) }
            s.usageAlerts = (((j["usage_alerts"] as? J)?["alerts"] as? [J]) ?? []).map { UsageAlert(id: $0.s("id"), title: $0.s("title"), body: $0.s("body"), at: $0.d("at") ?? 0) }
            s.roles = ((j["playbooks"] as? [J]) ?? []).map { ($0.s("role"), $0.s("color")) }
            s.workers = ((j["workers"] as? [J]) ?? []).map(Worker.init)
            s.reviewWaiting = ((j["review_waiting"] as? [J]) ?? []).map(ReviewWaiting.init)
            s.solo = ((j["solo"] as? [J]) ?? []).map(Session.init)
            s.locks = ((j["locks"] as? [J]) ?? []).map(LockInfo.init)
            s.events = ((j["events"] as? [J]) ?? []).map(Event.init)
            if let b = j["budget"] as? J { s.budget = Budget(b) }
            s.examples = ((j["examples"] as? [J]) ?? []).map(ExampleKind.init)
            if let ep = j["examples_path"] as? String { s.examplesPath = ep }
            if tab == 1 && Date().timeIntervalSince(self.lastUsage) > 15 { self.loadUsage() }
            if tab == 3 && Date().timeIntervalSince(self.lastHistory) > 6 { self.loadHistory() }
            DispatchQueue.main.async {
                applyTheme(s.settings)
                self.snap = s
                self.onChange?(s)
            }
        }
    }

    /// Main thread. Every plugin-list load goes through here, off the main thread; a load that finishes after a newer one
    /// started (or after a change began, see changePlugins) is dropped, so an older list never lands over a fresher one.
    func reloadPlugins(then: (() -> Void)? = nil) {
        pluginGen += 1; lastPlugins = Date()
        let gen = pluginGen
        DispatchQueue.global().async {
            let ps = loadPlugins()
            DispatchQueue.main.async {
                if gen == self.pluginGen { self.plugins = ps }
                then?()
            }
        }
    }
    /// Main thread. Runs a command that changes the plugin list (add, remove, uninstall), then reloads the list and the
    /// feed; `done` gets the command's result once the new list is in.
    func changePlugins(_ args: [String], done: @escaping ((ok: Bool, out: Data, err: String)) -> Void) {
        pluginGen += 1   // loads already running started before the change: drop them
        DispatchQueue.global().async {
            let r = runCLIResult(args)
            DispatchQueue.main.async { self.reloadPlugins { self.refresh(); done(r) } }
        }
    }

    /// Runs on the poll queue. Usage only refreshes while the Usage tab is open (every ~15 s).
    func loadUsage() {
        lastUsage = Date()
        guard let j = (try? JSONSerialization.jsonObject(with: runCLI(["usage", "--json"]))) as? J else { return }
        var u = Usage(); u.loaded = true
        for (k, v) in (j["totals"] as? [String: J]) ?? [:] { u.totals[k] = (v.d("cost") ?? 0, v.i("tokens") ?? 0) }
        u.days = ((j["days"] as? [J]) ?? []).map { DayBar(id: $0.s("date"), label: $0.s("label"), cost: $0.d("cost") ?? 0, tokens: $0.i("tokens") ?? 0) }
        u.rows = ((j["workers"] as? [J]) ?? []).map(UsageRow.init)
        for (k, v) in (j["series"] as? [String: [J]]) ?? [:] {
            u.series[k] = v.enumerated().map { ChartPoint(id: $0.offset, label: $0.element.s("label"), full: $0.element.s("full"),
                                                          cost: $0.element.d("cost") ?? 0, tokens: $0.element.i("tokens") ?? 0) }
        }
        u.workersCost = j.d("workers_cost") ?? 0; u.workersSaved = j.d("workers_saved") ?? 0
        u.mainCost = (j["main_cost"] as? J)?.d("cost")
        u.ledgerFound = j.b("ledger_found")
        u.byPlugin = PluginCost.load()
        DispatchQueue.main.async { self.usage = u }
    }
    func refreshUsageNow() { q.async { self.loadUsage() } }

    /// Runs on the poll queue. History only refreshes while the History tab is open (every ~6 s).
    func loadHistory() {
        lastHistory = Date()
        guard let j = (try? JSONSerialization.jsonObject(with: runCLI(["history", "--json"]))) as? J else { return }
        let rows = ((j["rows"] as? [J]) ?? []).map(HistoryRow.init)
        DispatchQueue.main.async { self.history = rows; self.historyLoaded = true }
    }
    func refreshHistoryNow() { q.async { self.loadHistory() } }

    func teach(_ urls: [URL], note: String) { act(["teach", "--note", note] + urls.map { $0.path }) }
    func teach(_ urls: [URL], note: String, into: String) { act(["teach", "--note", note, "--into", into] + urls.map { $0.path }) }
    func teach(_ urls: [URL], note: String, newSection: String) { act(["teach", "--note", note, "--new", newSection] + urls.map { $0.path }) }
    typealias TeachCheck = (match: String?, sections: [(name: String, title: String)], candidates: [String], suggested: String)
    /// Deterministic match of a description to the sections (no model call), run off the main thread; `done` gets nil
    /// if the CLI failed.
    func checkTeach(note: String, done: @escaping (TeachCheck?) -> Void) {
        q.async {
            var r: TeachCheck? = nil
            if let j = (try? JSONSerialization.jsonObject(with: runCLI(["teach", "--check", "--note", note]))) as? J {
                let secs = ((j["sections"] as? [J]) ?? []).map { (name: $0.s("name"), title: $0.s("title")) }
                let m = j.s("match")
                r = (m.isEmpty ? nil : m, secs, ((j["candidates"] as? [J]) ?? []).map { $0.s("name") }, j.s("suggested_name"))
            }
            DispatchQueue.main.async { done(r) }
        }
    }

    /// A small, clear check ("proofread this" on a .docx) goes straight to a suggestions-only Worker instead of the main
    /// agent (core/drop_rules.py, 2026-12-18); the CLI's line saying so shows as a banner. toMain forces the main agent.
    func drop(_ urls: [URL], note: String, toMain: Bool = false) {
        var args = ["drop"]
        if !note.trimmingCharacters(in: .whitespaces).isEmpty { args += ["--note", note] }
        if toMain { args.append("--to-bob") }
        args += urls.map { $0.path }
        q.async {
            let out = String(data: runCLI(args), encoding: .utf8) ?? ""
            let line = out.split(separator: "\n").map(String.init).last { $0.contains("(suggestions only)") }
            DispatchQueue.main.async {
                if let line = line {
                    let text = line.replacingOccurrences(of: #"^Got it \(t\d+\)\. "#, with: "", options: .regularExpression)
                    Banners.shared.show(id: "drop-routed", title: "Sent to a Worker", body: text) {}
                }
                self.refresh()
            }
        }
    }

    func act(_ args: [String]) {
        q.async { runCLI(args); DispatchQueue.main.async { self.refresh() } }
    }
    /// Like act, but a refusal from the CLI (e.g. a model the login can't use) is shown, and `failed` runs so the
    /// control can go back to the saved value.
    func actShowingRefusal(_ args: [String], failed: @escaping () -> Void = {}) {
        q.async {
            let r = runCLIResult(args)
            DispatchQueue.main.async {
                if !r.ok {
                    failed()
                    let a = NSAlert(); a.messageText = "Not saved"
                    a.informativeText = r.err.isEmpty ? "The conductor command refused the change." : r.err
                    a.runModal()
                }
                self.refresh()
            }
        }
    }
}
