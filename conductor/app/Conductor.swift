// Conductor: menu bar item + dashboard for the Conductor system (~/Conductor).
// Menu bar: an orange dot while the Conductor is open, then "2●" for two live Workers (in the menu bar's own color).
// Click it for a quick menu; "Open Dashboard" (or clicking the robot in the Dock) shows the window.
// All data comes from `conductor json` (bin/conductor), polled every 2 seconds. This app never writes state itself;
// buttons run the CLI (start, kill, clear, focus).
// Build: bash build.sh
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts

// MARK: - Paths

let toolFolder: String = {
    if let f = Bundle.main.object(forInfoDictionaryKey: "ToolFolder") as? String, !f.isEmpty {
        return (f as NSString).expandingTildeInPath
    }
    return NSHomeDirectory() + "/Conductor"
}()
let cliPath = toolFolder + "/bin/conductor"

@discardableResult
func runCLI(_ args: [String]) -> Data {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    p.arguments = ["python3", cliPath] + args
    var env = ProcessInfo.processInfo.environment
    env["PATH"] = NSHomeDirectory() + "/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    p.environment = env
    let out = Pipe()
    p.standardOutput = out
    p.standardError = Pipe()
    do { try p.run() } catch { return Data() }
    let data = out.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return data
}

// MARK: - Model (loosely parsed so a missing field never breaks the UI)

typealias J = [String: Any]
extension Dictionary where Key == String, Value == Any {
    func s(_ k: String) -> String { (self[k] as? String) ?? (self[k].map { "\($0)" } ?? "") }
    func d(_ k: String) -> Double? { (self[k] as? NSNumber)?.doubleValue }
    func i(_ k: String) -> Int? { (self[k] as? NSNumber)?.intValue }
    func b(_ k: String) -> Bool { (self[k] as? Bool) ?? false }
}

struct Worker: Identifiable {
    let id, role, color, model, status, task, activity, progress, summary, playbook, parent: String
    let rank: Int; let spawnedAt: Double; let headless, hasResult: Bool; let cost: Double
    var live: Bool { ["starting", "working", "idle"].contains(status) }
    init(_ j: J) {
        id = j.s("id"); role = j.s("role"); color = j.s("color"); model = j.s("model_label"); status = j.s("status")
        task = j.s("task"); activity = j.s("activity"); progress = j.s("progress"); summary = j.s("summary")
        playbook = j.s("playbook"); parent = j.s("parent"); rank = j.i("rank") ?? 0; spawnedAt = j.d("spawned_at") ?? 0
        headless = j.b("headless"); hasResult = j.b("has_result"); cost = j.d("cost_cost") ?? 0
    }
}

struct Session: Identifiable {
    let id, model, status, activity, cwd, say, name: String
    let activityAt: Double
    let share: Double?
    init(_ j: J) {
        share = j.d("usage_share")
        id = j.s("id"); model = j.s("model_label"); status = j.s("status"); activity = j.s("activity")
        cwd = j.s("cwd_short"); say = j.s("say"); name = j.s("name").isEmpty ? "Conductor" : j.s("name"); activityAt = j.d("activity_at") ?? 0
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
    var custom: Bool { !["writing", "formatting", "models", "decks"].contains(id) }
    init(_ j: J) {
        id = j.s("kind"); title = j.s("title"); desc = j.s("desc"); path = j.s("path"); files = j.i("files") ?? 0
        state = j.s("state"); notesAt = j.d("notes_at")
    }
}

struct Snapshot {
    var examples: [ExampleKind] = []
    var examplesPath = toolFolder + "/examples"
    var needsExamples: Bool { loaded && examples.contains { $0.state == "empty" } }
    var canLearn: Bool { examples.contains { $0.state == "ready" || $0.state == "stale" } }
    var now: Double = Date().timeIntervalSince1970
    var conductor: Session?
    var conductorCount = 0
    var conductors: [Session] = []
    var maxWorkers = 6, maxConductors = 3, judgeWorkers = 0
    var roles: [(String, String)] = []
    var judgeStatus = "idle", judgeWhat = "", judgeLast = "", judgeName = "Judge Bob"
    var judgeLastAt: Double?
    var judgeList: [Worker] = []   // (role, hex color) of each Worker playbook, for the Activity legend
    /// Slots the Conductors can use: the Judge's hidden Workers take theirs off the top row.
    var visibleSlots: Int { max(0, maxWorkers - judgeWorkers) }
    var workers: [Worker] = []
    var solo: [Session] = []
    var locks: [LockInfo] = []
    var events: [Event] = []
    var budget = Budget()
    var loaded = false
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
    var conductorCost: Double?
    var loaded = false, ledgerFound = true
}

final class Store: ObservableObject {
    @Published var usage = Usage()
    @Published var pendingDrop: [URL] = []   // files waiting on the File Drop tab
    @Published var tab = 0
    private var lastUsage = Date.distantPast
    @Published var snap = Snapshot()
    @Published var tick = false  // flips every refresh; animates working Workers
    var onChange: ((Snapshot) -> Void)?
    private var timer: Timer?
    private let q = DispatchQueue(label: "conductor.poll")

    func start() {
        refresh()
        timer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { [weak self] _ in self?.refresh() }
    }

    func refresh() {
        q.async {
            let data = runCLI(["json"])
            guard let j = (try? JSONSerialization.jsonObject(with: data)) as? J else { return }
            var s = Snapshot()
            s.loaded = true
            s.now = j.d("now") ?? Date().timeIntervalSince1970
            if let c = j["conductor"] as? J { s.conductor = Session(c) }
            s.conductorCount = j.i("conductor_count") ?? 0
            s.conductors = ((j["conductors"] as? [J]) ?? []).map(Session.init)
            s.maxWorkers = j.i("max_workers") ?? 6; s.maxConductors = j.i("max_conductors") ?? 3
            s.judgeWorkers = j.i("judge_workers") ?? 0
            s.judgeName = j.s("judge_name").isEmpty ? "Judge Bob" : j.s("judge_name")
            if let jd = j["judge"] as? J {
                s.judgeStatus = jd.s("status").isEmpty ? "idle" : jd.s("status"); s.judgeWhat = jd.s("what")
                s.judgeLast = jd.s("last"); s.judgeLastAt = jd.d("last_at")
                s.judgeList = ((jd["workers"] as? [J]) ?? []).map(Worker.init)
            }
            s.roles = ((j["playbooks"] as? [J]) ?? []).filter { $0.s("id") != "triage" }.map { ($0.s("role"), $0.s("color")) }
            s.workers = ((j["workers"] as? [J]) ?? []).map(Worker.init)
            s.solo = ((j["solo"] as? [J]) ?? []).map(Session.init)
            s.locks = ((j["locks"] as? [J]) ?? []).map(LockInfo.init)
            s.events = ((j["events"] as? [J]) ?? []).map(Event.init)
            if let b = j["budget"] as? J { s.budget = Budget(b) }
            s.examples = ((j["examples"] as? [J]) ?? []).map(ExampleKind.init)
            if let ep = j["examples_path"] as? String { s.examplesPath = ep }
            if self.tab == 1 && Date().timeIntervalSince(self.lastUsage) > 15 { self.loadUsage() }
            DispatchQueue.main.async {
                self.snap = s
                self.tick.toggle()
                self.onChange?(s)
            }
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
        u.conductorCost = (j["conductor_cost"] as? J)?.d("cost")
        u.ledgerFound = j.b("ledger_found")
        DispatchQueue.main.async { self.usage = u }
    }
    func refreshUsageNow() { q.async { self.loadUsage() } }

    func teach(_ urls: [URL], note: String) { act(["teach", "--note", note] + urls.map { $0.path }) }

    func drop(_ urls: [URL], note: String) {
        var args = ["drop"]
        if !note.trimmingCharacters(in: .whitespaces).isEmpty { args += ["--note", note] }
        act(args + urls.map { $0.path })
    }

    func act(_ args: [String]) {
        q.async { runCLI(args); DispatchQueue.main.async { self.refresh() } }
    }
}

// MARK: - Colors

extension Color {
    init(hex: String) {
        let h = hex.trimmingCharacters(in: CharacterSet(charactersIn: "#"))
        let v = UInt64(h, radix: 16) ?? 0x9AA0A6
        self.init(red: Double((v >> 16) & 0xFF) / 255, green: Double((v >> 8) & 0xFF) / 255, blue: Double(v & 0xFF) / 255)
    }
}
let conductorOrange = Color(hex: "#D97757")
let forestGreen = Color(hex: "#228B22")
let judgeGold = Color(hex: "#D4A72C")
let idleGray = Color(hex: "#9AA0A6").opacity(0.45)
let nsOrange = NSColor(srgbRed: 0xD9 / 255.0, green: 0x77 / 255.0, blue: 0x57 / 255.0, alpha: 1)

// MARK: - The little Claude figure (from Claude Code's welcome banner), drawn as pixels

enum Clawd {
    static let width = 18, height = 5
    /// Filled cells per row. Row 1's gaps are the eyes. Row 4 is the legs (two frames for a walking step).
    static func rows(frame: Int) -> [[Int]] {
        [Array(3...14),
         [3, 4] + Array(6...11) + [13, 14],
         Array(1...16),
         Array(3...14),
         frame == 0 ? [4, 6, 11, 13] : [3, 5, 12, 14]]
    }
}

struct ClawdView: View {
    var color: Color
    var px: CGFloat = 3          // cell width; cells are twice as tall as wide, like terminal quadrant blocks
    var frame: Int = 0
    var body: some View {
        Canvas { ctx, _ in
            for (r, cols) in Clawd.rows(frame: frame).enumerated() {
                for c in cols {
                    ctx.fill(Path(CGRect(x: CGFloat(c) * px, y: CGFloat(r) * px * 2, width: px + 0.3, height: px * 2 + 0.3)),
                             with: .color(color))
                }
            }
        }
        .frame(width: CGFloat(Clawd.width) * px, height: CGFloat(Clawd.height) * px * 2)
    }
}

/// App icon: orange figure on a dark rounded square. Used for the Dock (at runtime) and the .icns (build.sh).
func renderIcon(size: CGFloat) -> NSImage {
    let img = NSImage(size: NSSize(width: size, height: size))
    img.lockFocus()
    let inset = size * 0.1
    let bg = NSBezierPath(roundedRect: NSRect(x: inset, y: inset, width: size - 2 * inset, height: size - 2 * inset),
                          xRadius: size * 0.18, yRadius: size * 0.18)
    NSColor(srgbRed: 0.13, green: 0.12, blue: 0.11, alpha: 1).setFill()
    bg.fill()
    let px = (size - 2 * inset) * 0.75 / CGFloat(Clawd.width)
    let w = px * CGFloat(Clawd.width), h = px * 2 * CGFloat(Clawd.height)
    let ox = (size - w) / 2, oy = (size - h) / 2
    nsOrange.setFill()
    for (r, cols) in Clawd.rows(frame: 0).enumerated() {
        for c in cols {
            // AppKit's origin is bottom-left, so flip rows
            NSRect(x: ox + CGFloat(c) * px, y: oy + h - CGFloat(r + 1) * px * 2, width: px + 0.5, height: px * 2 + 0.5).fill()
        }
    }
    img.unlockFocus()
    return img
}

// MARK: - Dashboard views

func ago(_ t: Double, _ now: Double) -> String {
    let m = Int(max(0, now - t) / 60)
    return m < 1 ? "now" : m < 60 ? "\(m)m" : "\(m / 60)h \(m % 60)m"
}
let clock: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h:mm a"; return f }()

struct Card<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        content
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 12).fill(Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.primary.opacity(0.08)))
    }
}

struct StatusPill: View {
    let status: String
    var onTap: (() -> Void)? = nil   // set for sessions in a Terminal: "Needs you" becomes a button that opens it
    var body: some View {
        if status == "waiting" || status == "needs_you", let tap = onTap {
            Button(action: tap) { pill }.buttonStyle(.plain)
                .help("Open its Terminal")
                .onHover { inside in if inside { NSCursor.pointingHand.push() } else { NSCursor.pop() } }
        } else { pill }
    }
    @ViewBuilder private var pill: some View {
        let (label, color): (String, Color) = {
            switch status {
            case "working": return ("Working", .green)
            case "ruling": return ("Ruling", judgeGold)
            case "idle": return ("Idle", .secondary)
            case "waiting", "needs_you": return ("Needs you", .orange)
            case "starting": return ("Starting", .blue)
            case "done": return ("Done", .teal)
            case "stopped": return ("Stopped", .secondary)
            case "failed": return ("Didn't start", .red)
            case "exited": return ("Exited", .secondary)
            default: return (status.capitalized, .secondary)
            }
        }()
        Text(label).font(.caption.weight(.semibold)).padding(.horizontal, 8).padding(.vertical, 3)
            .background(Capsule().fill(color.opacity(0.15))).foregroundColor(color)
    }
}

struct HeaderView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        Card {
            HStack(alignment: .center, spacing: 18) {
                ClawdView(color: s.conductor == nil ? .secondary.opacity(0.4) : conductorOrange, px: 5,
                          frame: (s.conductor?.status == "working" && store.tick) ? 1 : 0)
                VStack(alignment: .leading, spacing: 5) {
                    HStack(spacing: 8) {
                        Text("Conductor").font(.title2.weight(.bold))
                        if let c = s.conductor { StatusPill(status: c.status) } else { StatusPill(status: "offline") }
                        if s.conductorCount > 1 { Text("+\(s.conductorCount - 1) more").font(.caption).foregroundColor(.secondary) }
                    }
                    if let c = s.conductor {
                        Text(c.say.isEmpty ? c.activity : c.say).font(.body).lineLimit(2)
                        Text("\(c.model) · \(c.cwd)" + (c.say.isEmpty || c.activity.isEmpty ? "" : " · \(c.activity)"))
                            .font(.caption).foregroundColor(.secondary).lineLimit(1)
                    } else {
                        Text("Not running. Type claude in Terminal, or click Start Conductor.")
                            .font(.callout).foregroundColor(.secondary)
                    }
                }
                Spacer()
                VStack(alignment: .trailing, spacing: 8) {
                    BudgetView(b: s.budget, live: s.liveWorkers.count)
                    if s.conductor == nil {
                        Button("Start Conductor") { store.act(["start"]) }.buttonStyle(.borderedProminent).tint(conductorOrange)
                    } else {
                        Button("Show Terminal") { store.act(["focus", "conductor"]) }
                    }
                }
            }
        }
    }
}

/// Top row: Conductor slots (orange = open) and Worker slots (forest green = on); gray = free.
struct CapacityRow: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        let on = s.liveWorkers.count
        Card {
            HStack(alignment: .center, spacing: 22) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("Conductors \(s.conductors.count)/\(s.maxConductors)").font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    HStack(spacing: 8) {
                        ForEach(0..<s.maxConductors, id: \.self) { i in
                            ClawdView(color: i < s.conductors.count ? conductorOrange : idleGray, px: 2.2,
                                      frame: (i < s.conductors.count && s.conductors[i].status == "working" && store.tick) ? 1 : 0)
                        }
                    }
                }
                Divider().frame(height: 36)
                VStack(alignment: .leading, spacing: 6) {
                    Text("Workers on \(on)/\(s.visibleSlots)").font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    HStack(spacing: 8) {
                        ForEach(0..<s.visibleSlots, id: \.self) { i in
                            let w = i < on ? s.liveWorkers[i] : nil
                            ClawdView(color: w != nil ? forestGreen : idleGray, px: 2.2,
                                      frame: (w?.status == "working" && store.tick) ? 1 : 0)
                                .help(w.map { "\($0.id) · \($0.role) · \($0.model)" } ?? "free")
                        }
                    }
                }
                Spacer()
                VStack(alignment: .trailing, spacing: 8) {
                    BudgetView(b: s.budget, live: on)
                    HStack(spacing: 8) {
                        if (s.workers + s.judgeList).contains(where: { !$0.live }) { Button("Clear finished") { store.act(["clear"]) } }
                        if s.conductors.count < s.maxConductors {
                            Button(s.conductors.isEmpty ? "Start Conductor" : "New Conductor") { store.act(["start", "--force"]) }
                                .buttonStyle(.borderedProminent).tint(conductorOrange)
                        }
                    }
                    .controlSize(.small)
                }
            }
        }
    }
}

/// One row per Conductor (or the Inbox), styled like the top bar: the orange robot, then its own Workers as robots
/// (forest green = on, gray = finished), labelled, with a compact line per Worker underneath for Stop / Report.
struct ConductorRow: View {
    @EnvironmentObject var store: Store
    let c: Session?           // nil = Inbox (dropped files, learn runs) or the Judge
    let workers: [Worker]
    var judge = false
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 12) {
                HStack(alignment: .center, spacing: 16) {
                    // the lead
                    HStack(spacing: 10) {
                        if let c = c {
                            ClawdView(color: conductorOrange, px: 3.4, frame: (c.status == "working" && store.tick) ? 1 : 0)
                        } else if judge {
                            ClawdView(color: judgeGold, px: 3.4, frame: (store.snap.judgeStatus == "ruling" && store.tick) ? 1 : 0)
                        } else {
                            Image(systemName: "tray.and.arrow.down.fill").font(.title2).foregroundColor(.secondary).frame(width: 61)
                        }
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(spacing: 6) {
                                Text(judge ? store.snap.judgeName : (c?.name ?? "Inbox")).font(.headline)
                                if let c = c { StatusPill(status: c.status) { store.act(["focus", c.id]) } }
                                if judge { StatusPill(status: store.snap.judgeStatus == "ruling" ? "ruling" : "idle") }
                            }
                            if let c = c {
                                Text(c.say.isEmpty ? c.activity : c.say).font(.callout).lineLimit(2)
                                Text("\(c.model) · \(c.cwd)" + (c.share.map { " | " + String(format: "%.2f", $0) + "% usage" } ?? ""))
                                    .font(.caption).foregroundColor(.secondary).lineLimit(1)
                                    .help("Share of the current 5-hour session used by this Conductor and its Workers")
                            } else if judge {
                                let sj = store.snap
                                Text(sj.judgeStatus == "ruling" ? sj.judgeWhat : (sj.judgeLast.isEmpty ? "No rulings yet" : "Last: " + sj.judgeLast))
                                    .font(.callout).lineLimit(2)
                                Text("Opus 5.5 · settles disputes, routes drops" + (sj.judgeLastAt.map { " · " + clock.string(from: Date(timeIntervalSince1970: $0)) } ?? ""))
                                    .font(.caption).foregroundColor(.secondary).lineLimit(1)
                            } else {
                                Text("Dropped files and style learning").font(.caption).foregroundColor(.secondary)
                            }
                        }
                    }
                    .frame(width: 300, alignment: .leading)
                    Divider().frame(height: 48)
                    // its running Workers, color-coded like the top bar (finished ones keep only their line below,
                    // so the robots always match the slots actually in use)
                    let running = workers.filter { $0.live }
                    if running.isEmpty {
                        Text(workers.isEmpty ? "No Workers" : "No Workers running").font(.callout).foregroundColor(.secondary)
                    } else {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(alignment: .top, spacing: 16) {
                                ForEach(running) { w in
                                    VStack(spacing: 4) {
                                        ClawdView(color: w.live ? forestGreen : idleGray, px: 2.2,
                                                  frame: (w.status == "working" && store.tick) ? 1 : 0)
                                        Text("\(w.id) · \(modelTag(w.model))").font(.caption.weight(.semibold))
                                        Text(w.role).font(.caption2).foregroundColor(.secondary).lineLimit(1)
                                    }
                                    .frame(width: 84)
                                    .help("\(w.id) · \(w.role) · \(w.model) — \(w.status)\n\(w.task)" +
                                          (w.activity.isEmpty ? "" : "\nNow: \(w.activity)"))
                                }
                            }
                        }
                    }
                    Spacer(minLength: 0)
                }
                // one compact line per Worker
                if !workers.isEmpty {
                    Divider().opacity(0.5)
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(workers) { w in
                            HStack(spacing: 8) {
                                Circle().fill(w.live ? forestGreen : idleGray).frame(width: 8, height: 8)
                                Text("\(w.id) · \(w.role) · \(modelTag(w.model))").font(.caption.weight(.semibold)).frame(width: 220, alignment: .leading).lineLimit(1)
                                StatusPill(status: w.status) { store.act(["focus", w.id]) }
                                let line = !w.summary.isEmpty ? "✓ " + w.summary : (!w.activity.isEmpty ? w.activity : (w.progress.isEmpty ? w.task : w.progress))
                                Text(line).font(.caption).foregroundColor(.secondary).lineLimit(1)
                                Spacer(minLength: 6)
                                Text(ago(w.spawnedAt, store.snap.now) + (w.cost > 0 ? " · " + money(w.cost) : ""))
                                    .font(.caption2.monospacedDigit()).foregroundColor(.secondary)
                                if w.hasResult {
                                    Button("Report") { NSWorkspace.shared.open(URL(fileURLWithPath: "\(toolFolder)/state/results/\(w.id).md")) }
                                }
                                if !w.headless && w.live { Button("Window") { store.act(["focus", w.id]) } }
                                if w.live { Button("Stop") { store.act(["kill", w.id]) } }
                            }
                            .controlSize(.small)
                            .opacity(w.live ? 1 : 0.6)
                        }
                    }
                }
            }
        }
    }
}

/// Judge tab: its row (status, last ruling, its own Workers) and recent rulings.
struct JudgeView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let rulings = store.snap.events.filter { [store.snap.judgeName, "Judge", "Bob"].contains($0.who) }
        VStack(alignment: .leading, spacing: 16) {
            ConductorRow(c: nil, workers: store.snap.judgeList, judge: true)
            Text("Recent rulings").font(.title3.weight(.semibold))
            Card {
                VStack(alignment: .leading, spacing: 8) {
                    if rulings.isEmpty { Text("No rulings yet.").foregroundColor(.secondary) }
                    ForEach(rulings) { e in
                        HStack(alignment: .firstTextBaseline, spacing: 8) {
                            Circle().fill(judgeGold).frame(width: 7, height: 7)
                            Text(clock.string(from: Date(timeIntervalSince1970: e.t))).font(.caption.monospacedDigit())
                                .foregroundColor(.secondary).frame(width: 62, alignment: .leading)
                            Text(e.text).font(.caption).fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }
            }
            Text("\(store.snap.judgeName) is hidden from the Conductors. He settles disputes over Worker slots, routes files you drop, and can run his own Workers, which count toward the 6-Worker cap.")
                .font(.caption).foregroundColor(.secondary)
        }
    }
}

struct BudgetView: View {
    let b: Budget; let live: Int
    var body: some View {
        let tint: Color = b.mode == "burn" ? conductorOrange : b.mode == "conserve" ? .red : .blue
        VStack(alignment: .trailing, spacing: 4) {
            HStack(spacing: 6) {
                Text(b.mode.uppercased()).font(.caption.weight(.heavy)).foregroundColor(tint)
                Text("Workers \(live)/\(b.cap)").font(.caption).foregroundColor(.secondary)
            }
            if let u = b.used {
                ProgressView(value: min(u, 100), total: 100).tint(tint).frame(width: 170)
                Text("\(Int(u))% of session used" + (b.minutesLeft.map { " · resets in \($0 / 60 > 0 ? "\($0 / 60)h " : "")\($0 % 60)m" } ?? ""))
                    .font(.caption2).foregroundColor(.secondary)
            } else {
                Text("No live usage reading").font(.caption2).foregroundColor(.secondary)
            }
        }
        .help(b.why)
    }
}

struct WorkerCard: View {
    @EnvironmentObject var store: Store
    let w: Worker
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 10) {
                    ClawdView(color: w.live ? Color(hex: w.color) : idleGray, px: 2.2,
                              frame: (w.status == "working" && store.tick) ? 1 : 0)
                    VStack(alignment: .leading, spacing: 1) {
                        Text("\(w.id) · \(w.role)").font(.headline).lineLimit(1)
                        Text("\(w.model) · rank #\(w.rank)").font(.caption).foregroundColor(.secondary)
                    }
                    Spacer()
                    StatusPill(status: w.status)
                }
                Text(w.task).font(.callout).lineLimit(2).foregroundColor(.primary.opacity(0.85))
                let line = !w.summary.isEmpty ? "✓ " + w.summary : (!w.activity.isEmpty ? w.activity : w.progress)
                if !line.isEmpty {
                    Text(line).font(.caption).foregroundColor(.secondary).lineLimit(2)
                }
                HStack(spacing: 8) {
                    Text("\(ago(w.spawnedAt, store.snap.now)) · \(w.headless ? "background" : "window")" + (w.cost > 0 ? " · " + money(w.cost) : ""))
                        .font(.caption2).foregroundColor(.secondary)
                    Spacer()
                    if w.hasResult {
                        Button("Report") { NSWorkspace.shared.open(URL(fileURLWithPath: "\(toolFolder)/state/results/\(w.id).md")) }
                    }
                    if !w.headless && w.live { Button("Window") { store.act(["focus", w.id]) } }
                    if w.live { Button("Stop") { store.act(["kill", w.id]) } }
                }
                .controlSize(.small)
            }
        }
    }
}

/// "Opus 5.5" -> "O5.5", "Sonnet 5.5" -> "S5.5", "Haiku 5.5" -> "H5.5".
func modelTag(_ label: String) -> String {
    let parts = label.split(separator: " ")
    guard let fam = parts.first?.first else { return label }
    return String(fam).uppercased() + (parts.count > 1 ? String(parts[1]) : "")
}

func money(_ v: Double) -> String { v >= 100 ? String(format: "$%.0f", v) : v >= 1 ? String(format: "$%.2f", v) : String(format: "$%.3f", v) }
func tokens(_ n: Int) -> String { n >= 1_000_000 ? String(format: "%.1fM", Double(n) / 1e6) : n >= 1000 ? "\(n / 1000)K" : "\(n)" }

/// File Drop tab: files on the left, what they're for on the right.
/// "Example" copies them into a style topic and learns it; "Task" hands them to the Conductor's inbox.
struct FileDropView: View {
    @EnvironmentObject var store: Store
    let mode: String            // "task" (File Drop tab) or "example" (Style tab)
    @State private var hovering = false
    @State private var note = ""
    @State private var sent = ""
    @State private var files: [URL] = []
    /// The File Drop tab shares its list with Dock drops; the Style tab keeps its own.
    private var list: [URL] {
        get { files }
        nonmutating set { files = newValue }
    }
    var body: some View {
        let topics = store.snap.examples.filter { $0.custom }
        HStack(alignment: .top, spacing: 16) {
            // left: the drop area
            VStack(spacing: 10) {
                if list.isEmpty {
                    Spacer()
                    Image(systemName: "tray.and.arrow.down").font(.system(size: 34)).foregroundColor(hovering ? conductorOrange : .secondary)
                    Text("Drop files here").font(.headline)
                    Spacer()
                } else {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 6) {
                            ForEach(list, id: \.self) { u in
                                HStack {
                                    Image(systemName: "doc").foregroundColor(.secondary)
                                    Text(u.lastPathComponent).lineLimit(1)
                                    Spacer()
                                    Button { list.removeAll { $0 == u } } label: { Image(systemName: "xmark.circle.fill") }
                                        .buttonStyle(.plain).foregroundColor(.secondary)
                                }
                            }
                        }
                        .padding(12)
                    }
                    Text("Drop more to add").font(.caption).foregroundColor(.secondary).padding(.bottom, 8)
                }
            }
            .frame(maxWidth: .infinity, minHeight: mode == "example" ? 190 : 260)
            .background(RoundedRectangle(cornerRadius: 12).fill(hovering ? conductorOrange.opacity(0.08) : Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
                .foregroundColor(hovering ? conductorOrange : .secondary.opacity(0.5)))
            .onDrop(of: [UTType.fileURL], isTargeted: $hovering) { providers in
                let group = DispatchGroup(); var urls: [URL] = []
                for p in providers {
                    group.enter()
                    _ = p.loadObject(ofClass: URL.self) { url, _ in if let u = url { DispatchQueue.main.async { urls.append(u) } }; group.leave() }
                }
                group.notify(queue: .main) { list += urls.filter { !list.contains($0) }; sent = "" }
                return true
            }

            // right: what the files are for
            VStack(alignment: .leading, spacing: 10) {
                Text(mode == "example" ? "What is this an example of?" : "What should the Conductor do?").font(.headline)
                ZStack(alignment: .topLeading) {
                    TextEditor(text: $note).font(.body).frame(minHeight: 120)
                        .scrollContentBackground(.hidden).padding(6)
                        .background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .textBackgroundColor)))
                        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.primary.opacity(0.12)))
                    if note.isEmpty {
                        Text(mode == "example" ? "e.g. formatting for PEVC research models" : "e.g. proofread and fix formatting (optional)")
                            .foregroundColor(.secondary.opacity(0.7)).padding(.horizontal, 11).padding(.vertical, 14).allowsHitTesting(false)
                    }
                }
                if mode == "example" && !topics.isEmpty {
                    Menu("Recent topics") {
                        ForEach(topics) { t in Button(t.desc) { note = t.desc } }
                    }
                    .menuStyle(.borderlessButton).fixedSize().font(.caption)
                }
                HStack {
                    if !sent.isEmpty { Text(sent).font(.caption).foregroundColor(.secondary).lineLimit(2) }
                    Spacer()
                    Button("Clear") { list = []; note = ""; sent = "" }.disabled(list.isEmpty && note.isEmpty)
                    Button(mode == "example" ? "Add Examples" : "Send to Conductor") {
                        let n = list.count
                        if mode == "example" { store.teach(list, note: note); sent = "Added \(n) example\(n == 1 ? "" : "s"). Learning now. Its notes appear below." }
                        else { store.drop(list, note: note); sent = "Sent \(n) file\(n == 1 ? "" : "s") to the Conductor." }
                        list = []; note = ""
                    }
                    .buttonStyle(.borderedProminent).tint(conductorOrange)
                    .disabled(list.isEmpty || (mode == "example" && note.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty))
                }
            }
            .frame(width: 360)
        }
    }
}

/// Dashboard drop strip: drop files, then say what you want done in the sheet. The Judge routes it.
struct DropZone: View {
    @EnvironmentObject var store: Store
    @State private var hovering = false
    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "tray.and.arrow.down").font(.title3).foregroundColor(conductorOrange)
            Text("Drop files for the Conductor").font(.callout.weight(.semibold))
            Spacer()
        }
        .padding(14)
        .background(RoundedRectangle(cornerRadius: 12).fill(hovering ? conductorOrange.opacity(0.08) : Color.clear))
        .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
            .foregroundColor(hovering ? conductorOrange : .secondary.opacity(0.5)))
        .onDrop(of: [UTType.fileURL], isTargeted: $hovering) { providers in
            let group = DispatchGroup(); var urls: [URL] = []
            for p in providers {
                group.enter()
                _ = p.loadObject(ofClass: URL.self) { url, _ in if let u = url { DispatchQueue.main.async { urls.append(u) } }; group.leave() }
            }
            group.notify(queue: .main) { if !urls.isEmpty { store.pendingDrop = urls } }
            return true
        }
    }
}

struct DropSheet: View {
    @EnvironmentObject var store: Store
    @State private var note = ""
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("What do you want done?").font(.headline)
            VStack(alignment: .leading, spacing: 4) {
                ForEach(store.pendingDrop, id: \.self) { u in Label(u.lastPathComponent, systemImage: "doc").font(.callout).lineLimit(1) }
            }
            TextField("e.g. proofread and fix the formatting (optional)", text: $note, axis: .vertical)
                .textFieldStyle(.roundedBorder).lineLimit(2...5)
            Text("\(store.snap.judgeName) decides whether an active Conductor takes this or he runs it with his own Worker.")
                .font(.caption).foregroundColor(.secondary)
            HStack {
                Spacer()
                Button("Cancel") { store.pendingDrop = [] }.keyboardShortcut(.cancelAction)
                Button("Send") { store.drop(store.pendingDrop, note: note); store.pendingDrop = [] }
                    .keyboardShortcut(.defaultAction).buttonStyle(.borderedProminent).tint(conductorOrange)
            }
        }
        .padding(20).frame(width: 460)
    }
}

struct StatTile: View {
    let title: String; let cost: Double; let toks: Int
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 4) {
                Text(title).font(.caption).foregroundColor(.secondary)
                Text(money(cost)).font(.title2.weight(.semibold).monospacedDigit())
                Text("\(tokens(toks)) tokens").font(.caption2).foregroundColor(.secondary)
            }
        }
    }
}

/// Daily spend, last 14 days: one series, so one hue and no legend; thin bars, rounded tops, hover tooltip per bar.
struct DayChart: View {
    let days: [DayBar]
    @State private var hover: String?
    var body: some View {
        let maxV = max(days.map(\.cost).max() ?? 0, 0.01)
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .bottom, spacing: 6) {
                ForEach(days) { d in
                    VStack(spacing: 4) {
                        Text(hover == d.id ? money(d.cost) : " ").font(.caption2.monospacedDigit()).foregroundColor(.primary)
                        UnevenRoundedBars(height: CGFloat(d.cost / maxV) * 120, highlighted: hover == d.id)
                        Text(String(d.label.prefix(3))).font(.caption2).foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .contentShape(Rectangle())
                    .onHover { hover = $0 ? d.id : (hover == d.id ? nil : hover) }
                    .help("\(d.label): \(money(d.cost)) · \(tokens(d.tokens)) tokens")
                }
            }
            .frame(height: 160, alignment: .bottom)
            Divider().opacity(0.5)
        }
    }
}

/// Usage chart: Bar | Line on top, range buttons along the bottom. One series ($ per period), so one hue, no legend;
/// hover shows a crosshair and the exact value.
struct UsageChart: View {
    let series: [String: [ChartPoint]]
    @AppStorage("usageChartKind") private var kind = "bar"
    @AppStorage("usageChartRange") private var range = "14D"
    @State private var hover: Int?
    static let ranges: [(String, String)] = [("1D", "Past day"), ("7D", "7 days"), ("14D", "14 days"), ("1M", "Past month"),
                                             ("3M", "3 months"), ("6M", "6 months"), ("1Y", "Past year"), ("3Y", "3 years")]
    var body: some View {
        let pts = series[range] ?? []
        let total = pts.reduce(0) { $0 + $1.cost }, toks = pts.reduce(0) { $0 + $1.tokens }
        let every = max(1, pts.count / 8)  // about 8 axis labels whatever the range
        let tint = Color(hex: "#4A90D9")
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(money(total)).font(.title2.weight(.semibold).monospacedDigit())
                    Text("\(tokens(toks)) tokens · \(Self.ranges.first { $0.0 == range }?.1.lowercased() ?? "")")
                        .font(.caption).foregroundColor(.secondary)
                }
                Spacer()
                Picker("", selection: $kind) { Text("Bar").tag("bar"); Text("Line").tag("line") }
                    .pickerStyle(.segmented).labelsHidden().frame(width: 140)
            }
            Chart {
                ForEach(pts) { p in
                    if kind == "line" {
                        LineMark(x: .value("Period", p.id), y: .value("Spend", p.cost))
                            .lineStyle(StrokeStyle(lineWidth: 2)).foregroundStyle(tint).interpolationMethod(.monotone)
                        AreaMark(x: .value("Period", p.id), y: .value("Spend", p.cost))
                            .foregroundStyle(tint.opacity(0.12)).interpolationMethod(.monotone)
                    } else {
                        BarMark(x: .value("Period", p.id), y: .value("Spend", p.cost),
                                width: .fixed(max(3, min(26, 720 / CGFloat(max(pts.count, 1)) * 0.6))))
                            .foregroundStyle(tint.opacity(hover == nil || hover == p.id ? 1 : 0.55))
                            .cornerRadius(4)
                    }
                }
                if let h = hover, h < pts.count {
                    RuleMark(x: .value("Period", h)).foregroundStyle(Color.secondary.opacity(0.35))
                    if kind == "line" {
                        PointMark(x: .value("Period", h), y: .value("Spend", pts[h].cost)).symbolSize(70).foregroundStyle(tint)
                    }
                }
            }
            .chartXScale(domain: -0.5...(Double(max(pts.count, 1)) - 0.5))
            .chartXAxis {
                AxisMarks(values: Array(stride(from: 0, to: pts.count, by: every))) { v in
                    AxisValueLabel { if let i = v.as(Int.self), i < pts.count { Text(pts[i].label).font(.caption2) } }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading) { v in
                    AxisGridLine().foregroundStyle(Color.secondary.opacity(0.15))
                    AxisValueLabel { if let d = v.as(Double.self) { Text(money(d)).font(.caption2) } }
                }
            }
            .chartOverlay { proxy in
                GeometryReader { g in
                    Rectangle().fill(Color.clear).contentShape(Rectangle())
                        .onContinuousHover { phase in
                            switch phase {
                            case .active(let loc):
                                let x = loc.x - g[proxy.plotAreaFrame].origin.x
                                if let v: Double = proxy.value(atX: x) { hover = min(max(Int(v.rounded()), 0), max(pts.count - 1, 0)) }
                            case .ended: hover = nil
                            }
                        }
                }
            }
            .frame(height: 210)
            .overlay(alignment: .topTrailing) {
                if let h = hover, h < pts.count {
                    VStack(alignment: .trailing, spacing: 2) {
                        Text(pts[h].full).font(.caption.weight(.semibold))
                        Text("\(money(pts[h].cost)) · \(tokens(pts[h].tokens)) tokens").font(.caption.monospacedDigit()).foregroundColor(.secondary)
                    }
                    .padding(8).background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .windowBackgroundColor).opacity(0.95)))
                    .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.primary.opacity(0.1)))
                }
            }
            Picker("", selection: $range) { ForEach(Self.ranges, id: \.0) { Text($0.1).tag($0.0) } }
                .pickerStyle(.segmented).labelsHidden()
        }
    }
}

struct UnevenRoundedBars: View {
    let height: CGFloat; let highlighted: Bool
    var body: some View {
        RoundedRectangle(cornerRadius: 4)
            .fill(Color(hex: "#4A90D9").opacity(highlighted ? 1 : 0.8))
            .frame(width: 14, height: max(height, 2))
            .padding(.bottom, -4).clipped()  // square the bottom so the bar sits on the baseline
    }
}

struct UsageView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let u = store.usage, b = store.snap.budget
        VStack(alignment: .leading, spacing: 16) {
            Card {
                HStack(spacing: 24) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Session limit").font(.caption).foregroundColor(.secondary)
                        Text(b.used.map { "\(Int($0))%" } ?? "–").font(.system(size: 34, weight: .bold).monospacedDigit())
                        Text(b.minutesLeft.map { "resets in \($0 / 60 > 0 ? "\($0 / 60)h " : "")\($0 % 60)m" } ?? "no live reading")
                            .font(.caption).foregroundColor(.secondary)
                    }
                    if let used = b.used {
                        ProgressView(value: min(used, 100), total: 100).tint(b.mode == "conserve" ? .red : b.mode == "burn" ? conductorOrange : .blue)
                    }
                    VStack(alignment: .trailing, spacing: 4) {
                        Text(b.mode.uppercased()).font(.caption.weight(.heavy))
                        Text(b.why).font(.caption).foregroundColor(.secondary).multilineTextAlignment(.trailing).frame(maxWidth: 260, alignment: .trailing)
                    }
                }
            }
            if !u.ledgerFound && u.loaded {
                Text("No usage ledger found. Install the Claude Usage status line, or set usage_ledger_path in config.json.").foregroundColor(.secondary)
            }
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: 5), spacing: 12) {
                ForEach([("This window", "window"), ("Today", "today"), ("This week", "week"), ("This month", "month"), ("This year", "year")], id: \.1) { t in
                    StatTile(title: t.0, cost: u.totals[t.1]?.cost ?? 0, toks: u.totals[t.1]?.tokens ?? 0)
                }
            }
            Text("Spend").font(.title3.weight(.semibold))
            Card { UsageChart(series: u.series) }
            HStack {
                Text("Workers today").font(.title3.weight(.semibold))
                Spacer()
                Text("\(money(u.workersCost)) spent · \(money(u.workersSaved)) saved vs Opus").font(.callout).foregroundColor(.secondary)
            }
            Card {
                VStack(alignment: .leading, spacing: 8) {
                    if u.rows.isEmpty { Text("No Workers yet today.").foregroundColor(.secondary) }
                    if !u.rows.isEmpty {
                        HStack {
                            Text("Worker").frame(width: 190, alignment: .leading); Text("Model").frame(width: 90, alignment: .leading)
                            Text("Task").frame(maxWidth: .infinity, alignment: .leading)
                            Text("Tokens").frame(width: 70, alignment: .trailing); Text("Cost").frame(width: 70, alignment: .trailing)
                            Text("On Opus").frame(width: 70, alignment: .trailing); Text("Saved").frame(width: 70, alignment: .trailing)
                        }.font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    }
                    ForEach(u.rows) { r in
                        HStack {
                            HStack(spacing: 6) { Circle().fill(Color(hex: r.color)).frame(width: 8, height: 8); Text("\(r.wid) · \(r.role)").lineLimit(1) }
                                .frame(width: 190, alignment: .leading)
                            Text(r.model).frame(width: 90, alignment: .leading)
                            Text(r.task).lineLimit(1).foregroundColor(.secondary).frame(maxWidth: .infinity, alignment: .leading)
                            Text(tokens(r.tokens)).frame(width: 70, alignment: .trailing)
                            Text(money(r.cost)).frame(width: 70, alignment: .trailing)
                            Text(money(r.opus)).frame(width: 70, alignment: .trailing).foregroundColor(.secondary)
                            Text(money(r.saved)).frame(width: 70, alignment: .trailing)
                        }.font(.caption.monospacedDigit())
                    }
                }
            }
            if let cc = u.conductorCost { Text("The Conductor's own session so far: \(money(cc))").font(.caption).foregroundColor(.secondary) }
            Text("$ are estimates at Anthropic's public API list prices (the same table as the Claude Usage tool), not what your plan bills.")
                .font(.caption2).foregroundColor(.secondary)
        }
        .onAppear { store.refreshUsageNow() }
    }
}

func openExamples(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }

/// Style tab: the examples folders that teach Workers how the user formats and writes.
struct StyleView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        VStack(alignment: .leading, spacing: 16) {
            FileDropView(mode: "example")
            Card {
                HStack(alignment: .top, spacing: 14) {
                    Image(systemName: "doc.text.magnifyingglass").font(.title).foregroundColor(conductorOrange)
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Teach Workers your style").font(.title3.weight(.semibold))
                        Text("Drop examples above and say what they're for (\"formatting for PEVC research models\"). Each description becomes its own topic. A Worker reads the examples once and writes short notes, and other Workers read only the notes that match their task. You can also add files to the folders below and click Learn, or edit any notes by hand.")
                            .font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                        HStack(spacing: 8) {
                            Button("Open Examples Folder") { openExamples(s.examplesPath) }
                            Button("Learn From My Examples") { store.act(["learn"]) }
                                .buttonStyle(.borderedProminent).tint(conductorOrange).disabled(!s.canLearn)
                        }
                        .controlSize(.small).padding(.top, 4)
                    }
                }
            }
            ForEach(s.examples) { e in
                Card {
                    HStack(alignment: .top, spacing: 14) {
                        let (icon, color, label): (String, Color, String) = {
                            switch e.state {
                            case "learned": return ("checkmark.circle.fill", .green, "Learned")
                            case "stale": return ("arrow.triangle.2.circlepath.circle.fill", conductorOrange, "New files, click Learn")
                            case "ready": return ("arrow.triangle.2.circlepath.circle.fill", conductorOrange, "Ready to learn")
                            default: return ("circle.dashed", .secondary, "Add examples")
                            }
                        }()
                        Image(systemName: icon).font(.title2).foregroundColor(color).frame(width: 28)
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 8) {
                                Text(e.id.capitalized).font(.headline)
                                Text(label).font(.caption.weight(.semibold)).foregroundColor(color)
                            }
                            Text(e.desc).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                            Text("\(e.files) example file\(e.files == 1 ? "" : "s")" +
                                 (e.notesAt.map { " · notes updated " + clock.string(from: Date(timeIntervalSince1970: $0)) } ?? ""))
                                .font(.caption).foregroundColor(.secondary)
                        }
                        Spacer()
                        VStack(alignment: .trailing, spacing: 6) {
                            Button("Open Folder") { openExamples(e.path) }
                            if e.notesAt != nil { Button("View Notes") { openExamples(e.path + "/NOTES.md") } }
                        }
                        .controlSize(.small)
                    }
                }
            }
        }
    }
}

struct ExamplesBanner: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        Card {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Image(systemName: "doc.text.magnifyingglass").foregroundColor(conductorOrange)
                    Text("Teach Workers your style").font(.headline)
                    Spacer()
                    Button("Open Examples Folder") { openExamples(s.examplesPath) }
                    if s.canLearn { Button("Learn From My Examples") { store.act(["learn"]) }.buttonStyle(.borderedProminent).tint(conductorOrange) }
                }
                .controlSize(.small)
                Text("Formatting and proofreading Workers match your work best when they've seen it. Drop a few examples into each folder, then click Learn. A Worker distills them once into short notes, and the other Workers read only those notes.")
                    .font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 14) {
                    ForEach(s.examples) { e in
                        let (icon, color, label): (String, Color, String) = {
                            switch e.state {
                            case "learned": return ("checkmark.circle.fill", .green, "learned")
                            case "ready", "stale": return ("arrow.triangle.2.circlepath.circle.fill", conductorOrange, "\(e.files) new, click Learn")
                            default: return ("circle.dashed", .secondary, "add examples")
                            }
                        }()
                        HStack(spacing: 4) {
                            Image(systemName: icon).foregroundColor(color)
                            Text(e.id.capitalized).font(.caption.weight(.semibold))
                            Text(label).font(.caption).foregroundColor(.secondary)
                        }
                    }
                }
            }
        }
    }
}

struct DashboardView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Picker("", selection: $store.tab) { Text(store.snap.judgeName).tag(4); Text("Dashboard").tag(0); Text("Usage").tag(1); Text("Context").tag(2) }
                    .pickerStyle(.segmented).labelsHidden().frame(width: 420).frame(maxWidth: .infinity)
                if store.tab == 1 { UsageView() } else if store.tab == 2 { StyleView() } else if store.tab == 4 { JudgeView() } else {
                CapacityRow()
                DropZone()

                let ids = Set(s.conductors.map(\.id))
                if s.conductors.isEmpty {
                    Card {
                        HStack(spacing: 14) {
                            ClawdView(color: idleGray, px: 3.4)
                            Text("No conductors active").font(.headline)
                        }
                    }
                }
                ForEach(s.conductors) { c in ConductorRow(c: c, workers: s.workers.filter { $0.parent == c.id }) }
                let inbox = s.workers.filter { !ids.contains($0.parent) }
                if !inbox.isEmpty { ConductorRow(c: nil, workers: inbox) }

                if !s.solo.isEmpty {
                    Text("Your other sessions").font(.title3.weight(.semibold)).padding(.top, 4)
                    Card {
                        VStack(alignment: .leading, spacing: 10) {
                            ForEach(s.solo) { x in
                                HStack(spacing: 10) {
                                    ClawdView(color: Color(hex: "#9AA0A6"), px: 1.4)
                                    Text(x.model).font(.callout.weight(.medium)).frame(width: 90, alignment: .leading)
                                    StatusPill(status: x.status) { store.act(["focus", x.id]) }
                                    Text(x.cwd).font(.caption).foregroundColor(.secondary).frame(width: 190, alignment: .leading).lineLimit(1)
                                    Text(x.activity).font(.caption).lineLimit(1)
                                    Spacer()
                                    Text(ago(x.activityAt, s.now)).font(.caption2).foregroundColor(.secondary)
                                }
                            }
                        }
                    }
                }

                HStack(alignment: .top, spacing: 12) {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Activity").font(.title3.weight(.semibold))
                        Card {
                            VStack(alignment: .leading, spacing: 6) {
                                // legend: what each dot color means
                                let legend: [(String, String)] = [("Conductor", "#D97757"), (s.judgeName, "#D4A72C"), ("Your sessions", "#9AA0A6")] + s.roles
                                LazyVGrid(columns: [GridItem(.adaptive(minimum: 128), spacing: 8, alignment: .leading)], alignment: .leading, spacing: 4) {
                                    ForEach(legend, id: \.0) { item in
                                        HStack(spacing: 5) {
                                            Circle().fill(Color(hex: item.1)).frame(width: 7, height: 7)
                                            Text(item.0).font(.caption2).foregroundColor(.secondary).lineLimit(1)
                                        }
                                    }
                                }
                                Rectangle().fill(Color.primary.opacity(0.2)).frame(height: 2).padding(.vertical, 4)
                                if s.events.isEmpty { Text("Nothing yet.").foregroundColor(.secondary) }
                                ForEach(s.events.prefix(25)) { e in
                                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                                        Circle().fill(e.color.isEmpty ? Color.secondary : Color(hex: e.color)).frame(width: 7, height: 7)
                                        Text(clock.string(from: Date(timeIntervalSince1970: e.t))).font(.caption.monospacedDigit())
                                            .foregroundColor(.secondary).frame(width: 62, alignment: .leading)
                                        Text(e.text).font(.caption).lineLimit(2)
                                    }
                                }
                            }
                        }
                    }
                    if !s.locks.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("File locks").font(.title3.weight(.semibold))
                            Card {
                                VStack(alignment: .leading, spacing: 6) {
                                    ForEach(s.locks) { l in
                                        VStack(alignment: .leading, spacing: 1) {
                                            Text("#\(l.rank) \(l.who)").font(.caption.weight(.semibold))
                                            Text(l.path).font(.caption2).foregroundColor(.secondary).lineLimit(1).truncationMode(.head)
                                        }
                                    }
                                }
                            }
                        }
                        .frame(width: 280)
                    }
                }
                }
            }
            .padding(18)
        }
        .sheet(isPresented: Binding(get: { !store.pendingDrop.isEmpty }, set: { if !$0 { store.pendingDrop = [] } })) {
            DropSheet().environmentObject(store)
        }

        .frame(minWidth: 780, minHeight: 560)
        .background(Color(nsColor: .windowBackgroundColor))
    }
}

// MARK: - App: menu bar item + dashboard window

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuDelegate {
    let store = Store()
    var item: NSStatusItem!
    var window: NSWindow?

    func applicationDidFinishLaunching(_ n: Notification) {
        NSApp.setActivationPolicy(.regular)  // always in the Dock with the robot icon (the user liked it there)
        NSApp.applicationIconImage = renderIcon(size: 512)
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        let menu = NSMenu(); menu.delegate = self; item.menu = menu
        store.onChange = { [weak self] s in self?.updateTitle(s) }
        updateTitle(store.snap)
        store.start()
        if CommandLine.arguments.contains("--usage") { store.tab = 1 }
        if CommandLine.arguments.contains("--style") { store.tab = 2; openDashboard() }
        if CommandLine.arguments.contains("--judge") { store.tab = 4; openDashboard() }
        if CommandLine.arguments.contains("--show") || CommandLine.arguments.contains("--usage") { openDashboard() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 1) { self.welcomeIfNeeded() }
    }

    /// "●" orange while the Conductor is open, then "2●" for live Workers in the menu bar's own text color.
    func updateTitle(_ s: Snapshot) {
        let font = NSFont.menuBarFont(ofSize: 0)
        let t = NSMutableAttributedString()
        let nc = s.conductors.count
        if nc > 0 {
            t.append(NSAttributedString(string: nc > 1 ? "\(nc)●" : "●", attributes: [.foregroundColor: nsOrange, .font: font]))
        }
        let n = s.liveWorkers.count
        if n > 0 {
            if t.length > 0 { t.append(NSAttributedString(string: " ", attributes: [.font: font])) }
            t.append(NSAttributedString(string: "\(n)●", attributes: [.font: font]))
        }
        if t.length == 0 { t.append(NSAttributedString(string: "○", attributes: [.font: font])) }
        item.button?.attributedTitle = t
        item.button?.toolTip = s.conductor == nil ? "Conductor: not running" : "Conductor + \(n) Worker\(n == 1 ? "" : "s")"
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        let s = store.snap
        let head = NSMenuItem(title: s.conductor.map { "Conductor · \($0.model)" } ?? "Conductor not running", action: nil, keyEquivalent: "")
        head.isEnabled = false; menu.addItem(head)
        if let c = s.conductor, !(c.say.isEmpty && c.activity.isEmpty) {
            let m = NSMenuItem(title: "   " + String((c.say.isEmpty ? c.activity : c.say).prefix(70)), action: nil, keyEquivalent: "")
            m.isEnabled = false; menu.addItem(m)
        }
        for w in s.liveWorkers {
            let m = NSMenuItem(title: "\(w.id) · \(w.role) · \(w.model) — \(w.status)", action: nil, keyEquivalent: "")
            m.isEnabled = false; menu.addItem(m)
        }
        let b = NSMenuItem(title: "Budget: \(s.budget.mode.uppercased()) · \(s.liveWorkers.count)/\(s.budget.cap) workers", action: nil, keyEquivalent: "")
        b.isEnabled = false; menu.addItem(b)
        menu.addItem(.separator())
        add(menu, "Open Dashboard", #selector(openDashboard), "d")
        if s.conductor == nil { add(menu, "Start Conductor", #selector(startConductor), "") }
        else { add(menu, "Show Conductor Terminal", #selector(focusConductor), "") }
        if !s.liveWorkers.isEmpty { add(menu, "Stop All Workers", #selector(stopAll), "") }
        menu.addItem(.separator())
        add(menu, "Open Examples Folder", #selector(openExamplesFolder), "")
        if s.canLearn { add(menu, "Learn From My Examples", #selector(learn), "") }
        menu.addItem(.separator())
        add(menu, "Quit Conductor App", #selector(NSApplication.terminate(_:)), "q", target: NSApp)
    }

    private func add(_ menu: NSMenu, _ title: String, _ sel: Selector, _ key: String, target: AnyObject? = nil) {
        let m = NSMenuItem(title: title, action: sel, keyEquivalent: key)
        m.target = target ?? self
        menu.addItem(m)
    }

    @objc func startConductor() { store.act(["start"]) }
    @objc func focusConductor() { store.act(["focus", "conductor"]) }
    @objc func stopAll() { store.act(["kill", "all"]) }
    @objc func openExamplesFolder() { store.act(["examples"]); store.tab = 2; openDashboard() }
    @objc func learn() { store.act(["learn"]) }

    /// First launch only: explain the examples folder (the feature that makes formatting and proofreading match you).
    func welcomeIfNeeded() {
        let key = "welcomedV1"
        guard !UserDefaults.standard.bool(forKey: key) else { return }
        UserDefaults.standard.set(true, forKey: key)
        runCLI(["examples"])  // creates examples/ with READMEs
        NSApp.activate(ignoringOtherApps: true)
        let a = NSAlert()
        a.icon = renderIcon(size: 128)
        a.messageText = "Welcome to Conductor"
        a.informativeText = """
        Conductor lives in your menu bar: ● means the Conductor is open, and 2● means two Workers are running.

        Workers do formatting, proofreading and editing best when they've seen your own work. Drop a few examples into the folders that are about to open:
        • writing: essays or reports you wrote (for voice and proofreading)
        • formatting: documents formatted how you like
        • models: Excel models in your style
        • decks: slides whose look you want matched

        Then choose "Learn From My Examples" from the menu bar. You can find the folder there any time.
        """
        a.addButton(withTitle: "Open Examples Folder")
        a.addButton(withTitle: "Later")
        if a.runModal() == .alertFirstButtonReturn { openExamples(toolFolder + "/examples") }
    }

    @objc func openDashboard() {
        if window == nil {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 980, height: 720),
                             styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            w.title = "Conductor"
            w.contentView = NSHostingView(rootView: DashboardView().environmentObject(store))
            w.isReleasedWhenClosed = false
            w.delegate = self
            w.setFrameAutosaveName("ConductorDashboard")
            if !w.setFrameUsingName("ConductorDashboard") { w.center() }
            window = w
        }
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    func application(_ sender: NSApplication, open urls: [URL]) {
        openDashboard()
        store.tab = 0
        store.pendingDrop = urls
    }

    // Keep the bright robot in the Dock: macOS can fall back to a dimmed copy of the bundle icon when the app isn't frontmost.
    func applicationDidResignActive(_ n: Notification) { NSApp.applicationIconImage = renderIcon(size: 512) }
    func applicationDidBecomeActive(_ n: Notification) { NSApp.applicationIconImage = renderIcon(size: 512) }
    func applicationDidUpdate(_ n: Notification) {}

    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool { openDashboard(); return true }
}

@main
struct Main {
    static func main() {
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--icon"), i + 1 < args.count {  // build.sh: write the app icon PNG
            _ = NSApplication.shared
            let size = CGFloat(Double(args.count > i + 2 ? args[i + 2] : "1024") ?? 1024)
            let img = renderIcon(size: size)
            if let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
               let png = rep.representation(using: .png, properties: [:]) {
                try? png.write(to: URL(fileURLWithPath: args[i + 1]))
            }
            return
        }
        let app = NSApplication.shared
        let delegate = AppDelegate()
        app.delegate = delegate
        app.run()
    }
}
