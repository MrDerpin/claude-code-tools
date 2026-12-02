# Claude Usage

**Version: 1.0** (built 2026-12-01). One file that sets up a menu bar app showing your Claude Code usage.

## What it does (plain English)
A small "✦ 13%" at the top of your Mac's screen shows how much of your current Claude Code session limit you've used. Click it for tokens and estimated cost for this session, today, this week, this month and this year, with breakdowns by day, week, month, folder and model.

It also adds a status line at the bottom of Claude Code: session %, session $, session tokens, the month's tokens and $, and how full the context is.

Costs are estimates at Anthropic's public API list prices, not what your plan actually bills. The app only reads Claude Code's own log files on your Mac. Nothing is sent anywhere.

## Set it up (one time)
1. Make a folder for it, e.g. `~/Claude Usage`. Not inside Desktop, Documents or Downloads.
2. Put this file (`Claude Usage.md`) in that folder.
3. Open Claude Code in that folder and say: **"Set up Claude Usage from Claude Usage.md."**

## Things you can say after that (in Claude Code, in that folder)
- "Label my ~/Code/thesis work as Thesis in the folder breakdown."
- "Show tokens in the menu bar instead of %."
- "Start Claude Usage when I log in."
- "Update Claude Usage" after you drop a newer `Claude Usage.md` into the folder.

## What a computer needs
- A Mac on macOS 13 or newer, with Claude Code and Python 3.
- The Swift compiler (`xcode-select --install`).
- The real session % needs a plan that reports rate limits to Claude Code (Pro, Max and many Team/Enterprise plans do). Without it, the app estimates, or you can type in the % that `/usage` shows.

---

## For Claude: install or update
**Install** (folder has `Claude Usage.md` and no `ClaudeUsage.swift` yet):
1. Check the folder isn't inside `~/Desktop`, `~/Documents` or `~/Downloads`. If it is, ask the user to move it first.
2. Copy the embedded file `tk_install.py` (the first block under "Embedded files") into `tk_install.py` exactly, then run `python3 tk_install.py "Claude Usage.md"`.
3. Check `swiftc` exists (`xcode-select -p`). If not, give the user `xcode-select --install` and wait.
4. Run `mkdir -p state`, then `bash build.sh`. It builds `/Applications/Claude Apps/Claude Usage.app` and starts it.
5. Status line: show the user `~/.claude/settings.json`'s current `statusLine` (if any) and ask before changing it. If they agree, set `"statusLine": {"type": "command", "command": "python3 -I \"<this folder>/statusline.py\"", "refreshInterval": 60}`, using the full path. Without the status line the app still works, but shows an estimated % instead of the real one.
6. Optional: ask if they want folder labels (e.g. "School", "Work") and add rules to `config/folders.txt`. Without rules, folders are grouped by their folder under home.
7. Ask if they want it to start at login. Only if they say yes: System Settings → General → Login Items → + → `/Applications/Claude Apps/Claude Usage.app`.
8. From then on, follow `CLAUDE.md` in the folder.

**Update** (a newer `Claude Usage.md` is in the folder): run `python3 tk_install.py "Claude Usage.md"`, then `bash build.sh`. `config/folders.txt` and everything in `state/` are kept. Tell the user what changed, using the Changelog.

## Files
| File | What it does |
|---|---|
| `ClaudeUsage.swift` | The app (one file) |
| `build.sh` | Builds and restarts the app |
| `statusline.py` | Claude Code status line; saves the real % for the app |
| `config/folders.txt` | Folder labels (yours, never overwritten) |
| `state/` | The real % and the long-term cost ledger (never delete) |
| `CLAUDE.md` | Rules for Claude in this folder |
| `tk_install.py` | Unpacks this file |

## Changelog
- (first version)

## Embedded files
Each file below is one block. Don't edit them here. Edit the installed copies, or get a newer version of this file.

<!-- tk:file path="tk_install.py" kind="script" sha256="265dc71f85a7354b3085abd9593a86834b944dbb833846f06247a5ba157fca35" -->
`````python
"""Unpacks a Claude Toolkit single-file tool into a folder.
Usage: python3 tk_install.py "<path to Tool.md>" [<target folder>]
- Writes every embedded file into the target folder (default: the folder the .md is in).
- Your files (kind="user") are only written if they don't exist yet. They're never overwritten.
- Changed tool files are backed up to .backup/<timestamp>/ before being replaced.
- Checks each file against its sha256 so a damaged copy is caught.
"""
import sys, os, re, hashlib, shutil, datetime

src = sys.argv[1]
target = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(src)))
text = open(src, encoding='utf-8').read()
F = '`' * 5
pat = re.compile(r'<!-- tk:file path="([^"]+)" kind="([^"]+)" sha256="([0-9a-f]{64})" -->\n' + F + r'[a-z]*\n(.*?)\n' + F + r'\n', re.S)
stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
done = {'new': [], 'updated': [], 'same': [], 'kept': []}
files = pat.findall(text)
if not files:
    sys.exit('No embedded files found. Is this a Claude Toolkit tool file?')
for path, kind, sha, body in files:
    body += '\n'
    if hashlib.sha256(body.encode()).hexdigest() != sha:
        sys.exit(f'Checksum mismatch for {path}. The file is damaged. Get a fresh copy.')
    dest = os.path.join(target, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest):
        old = open(dest, encoding='utf-8').read()
        if old == body: done['same'].append(path); continue
        if kind == 'user': done['kept'].append(path); continue
        bak = os.path.join(target, '.backup', stamp, path)
        os.makedirs(os.path.dirname(bak), exist_ok=True); shutil.copy2(dest, bak)
        done['updated'].append(path)
    else:
        done['new'].append(path)
    open(dest, 'w', encoding='utf-8').write(body)
    if path.endswith('.sh'): os.chmod(dest, 0o755)
v = re.search(r'\*\*Version: ([\d.]+)\*\*', text)
print(f'Unpacked {os.path.basename(src)} {v.group(1) if v else ""} -> {target}')
for k, label in (('new', 'added'), ('updated', 'updated (old copy in .backup/' + stamp + ')'), ('kept', 'kept yours'), ('same', 'unchanged')):
    if done[k]: print(f'  {label}: {len(done[k])}' + ('' if k == 'same' else ': ' + ', '.join(done[k])))
`````

<!-- tk:file path="ClaudeUsage.swift" kind="script" sha256="54c74710e472380c79ff8320280787916815240bc6fbdc39e8ac29bae7c570a8" -->
`````swift
// Claude Usage: a menu bar app that totals Claude Code usage on this Mac.
// Reads (never writes) the session logs in ~/.claude/projects/**/*.jsonl, which Claude Code writes for every
// session, including headless (scheduled) runs. Refreshes every 60 seconds.
// Build: bash build.sh
import Cocoa

struct Entry {
    let ts: Date; let model: String
    let input: Int; let output: Int; let cacheWrite: Int; let cacheRead: Int; let web: Int
    let cwd: String; let cost: Double
    // "New" tokens: everything except cheap cached re-reads.
    var tokens: Int { input + output + cacheWrite }
}

/// Public API list prices, $ per 1M tokens (input, output, cache read). Cache writes cost 1.25x input (5 min) or 2x (1 h).
/// Same table as statusline.py: keep them in sync. Not what your plan bills; web searches aren't counted.
func replyCost(_ model: String, _ u: [String: Any]) -> Double {
    let prices: [(String, Double, Double, Double)] = [("opus", 4, 20, 0.2), ("sonnet", 2, 10, 0.1), ("haiku", 0.1, 0.5, 0.01)]
    let p = prices.first { model.contains($0.0) } ?? prices[0]
    func n(_ d: [String: Any]?, _ k: String) -> Double { Double(d?[k] as? Int ?? 0) }
    let cc = u["cache_creation"] as? [String: Any]
    let w5 = cc != nil ? n(cc, "ephemeral_5m_input_tokens") : n(u, "cache_creation_input_tokens")
    let w1 = n(cc, "ephemeral_1h_input_tokens")
    return (n(u, "input_tokens") * p.1 + n(u, "output_tokens") * p.2 + n(u, "cache_read_input_tokens") * p.3
            + w5 * p.1 * 1.25 + w1 * p.1 * 2) / 1e6
}

/// One reply's $ and tokens, from the logs or (for replies whose logs Claude Code already deleted) the ledger.
struct Spend { let ts: Date; let cost: Double; let tokens: Int }

final class LogScanner {
    private var cache: [String: (Date, [String: Entry])] = [:]
    private let root = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".claude/projects")
    private let isoFrac: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter(); f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]; return f
    }()
    private let iso = ISO8601DateFormatter()

    /// Every reply in the logs, keyed like statusline.py's ledger ("message id|request id").
    func allByKey() -> [String: Entry] {
        var all: [String: Entry] = [:]
        _ = entries(since: .distantPast, into: &all)
        return all
    }

    func entries(since: Date) -> [Entry] {
        var all: [String: Entry] = [:]
        return entries(since: since, into: &all)
    }

    private func entries(since: Date, into all: inout [String: Entry]) -> [Entry] {
        var live = Set<String>()
        let keys: [URLResourceKey] = [.contentModificationDateKey]
        guard let walker = FileManager.default.enumerator(at: root, includingPropertiesForKeys: keys) else { return [] }
        for case let url as URL in walker where url.pathExtension == "jsonl" {
            let mtime = (try? url.resourceValues(forKeys: Set(keys)).contentModificationDate) ?? .distantPast
            if mtime < since { continue }
            live.insert(url.path)
            let parsed: [String: Entry]
            if let c = cache[url.path], c.0 == mtime { parsed = c.1 } else { parsed = parse(url); cache[url.path] = (mtime, parsed) }
            for (k, e) in parsed where e.ts >= since { all[k] = e }   // same reply logged twice counts once
        }
        cache = cache.filter { live.contains($0.key) }
        return Array(all.values)
    }

    private func parse(_ url: URL) -> [String: Entry] {
        guard let data = try? Data(contentsOf: url), let text = String(data: data, encoding: .utf8) else { return [:] }
        var out: [String: Entry] = [:]
        for line in text.split(separator: "\n") where line.contains("\"usage\"") {
            guard let obj = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? [String: Any],
                  let msg = obj["message"] as? [String: Any], let u = msg["usage"] as? [String: Any],
                  let tsText = obj["timestamp"] as? String,
                  let ts = isoFrac.date(from: tsText) ?? iso.date(from: tsText) else { continue }
            let model = msg["model"] as? String ?? "unknown"
            if model.hasPrefix("<") { continue }  // synthetic/local messages, not real API calls
            let key = "\(msg["id"] as? String ?? UUID().uuidString)|\(obj["requestId"] as? String ?? "")"
            let tools = u["server_tool_use"] as? [String: Any]
            // Later lines for the same reply carry the final counts, so they overwrite earlier ones.
            out[key] = Entry(ts: ts, model: model,
                             input: u["input_tokens"] as? Int ?? 0, output: u["output_tokens"] as? Int ?? 0,
                             cacheWrite: u["cache_creation_input_tokens"] as? Int ?? 0,
                             cacheRead: u["cache_read_input_tokens"] as? Int ?? 0,
                             web: tools?["web_search_requests"] as? Int ?? 0, cwd: obj["cwd"] as? String ?? "",
                             cost: replyCost(model, u))
        }
        return out
    }
}

/// The tool's own folder (holds config/ and state/). build.sh writes it into the app's Info.plist.
let toolFolder: URL = (Bundle.main.object(forInfoDictionaryKey: "ToolFolder") as? String).map { URL(fileURLWithPath: $0) }
    ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Claude Usage")

/// Folder labels from config/folders.txt: one "Label = text in the folder path" per line (# = comment). First match wins.
let folderRules: [(String, String)] = {
    guard let t = try? String(contentsOf: toolFolder.appendingPathComponent("config/folders.txt"), encoding: .utf8) else { return [] }
    return t.split(separator: "\n").compactMap { line in
        let s = line.trimmingCharacters(in: .whitespaces)
        guard !s.hasPrefix("#"), let eq = s.firstIndex(of: "=") else { return nil }
        let label = s[..<eq].trimmingCharacters(in: .whitespaces), match = s[s.index(after: eq)...].trimmingCharacters(in: .whitespaces)
        return label.isEmpty || match.isEmpty ? nil : (label, match)
    }
}()

func area(_ cwd: String) -> String {
    if let r = folderRules.first(where: { cwd.contains($0.1) }) { return r.0 }
    if cwd == "/" || cwd.hasPrefix("/var/folders") || cwd.hasPrefix("/private/var/folders") || cwd.hasPrefix("/tmp") {
        return "Background runs"
    }
    // No rule: the folder under home (two levels for Desktop/Documents), e.g. "Desktop/Classwork".
    let home = FileManager.default.homeDirectoryForCurrentUser.path
    guard cwd.hasPrefix(home + "/") else { return cwd == home ? "Home" : "Other" }
    let parts = cwd.dropFirst(home.count + 1).split(separator: "/").map(String.init)
    if ["Desktop", "Documents", "Downloads"].contains(parts[0]) && parts.count > 1 { return parts[0] + "/" + parts[1] }
    return parts[0]
}

func modelName(_ id: String) -> String {
    // claude-opus-5-5 -> Opus 5.5
    var p = id.replacingOccurrences(of: "claude-", with: "").split(separator: "-").map(String.init)
    p = p.filter { !($0.count == 8 && Int($0) != nil) }  // drop date suffixes
    guard let fam = p.first else { return id }
    let ver = p.dropFirst().joined(separator: ".")
    return fam.prefix(1).uppercased() + fam.dropFirst() + (ver.isEmpty ? "" : " " + ver)
}

func fmt(_ n: Int) -> String {
    let d = Double(n)
    if d >= 1e9 { return String(format: "%.2fB", d / 1e9) }
    if d >= 1e6 { return String(format: "%.1fM", d / 1e6) }
    if d >= 1e3 { return String(format: "%.0fK", d / 1e3) }
    return "\(n)"
}

/// statusline.py's long-term ledger (state/cost_cache.json): keeps replies after Claude Code deletes logs older than
/// 30 days, so the month and year totals stay whole. Each reply is [month, $, tokens, unix time]. Read-only here.
final class Ledger {
    private var stamp: Date?; private var rows: [String: Spend] = [:]
    func load() -> [String: Spend] {
        let url = toolFolder.appendingPathComponent("state/cost_cache.json")
        let mtime = (try? url.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? nil
        if mtime == stamp { return rows }
        guard let data = try? Data(contentsOf: url), let o = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return rows }
        let monthOnly: DateFormatter = { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; return f }()
        var out: [String: Spend] = [:]
        for case let file as [String: Any] in o.values {
            for case let (k, v as [Any]) in file["replies"] as? [String: Any] ?? [:] where v.count >= 2 {
                let cost = (v[1] as? Double) ?? (v[1] as? Int).map(Double.init) ?? 0
                let toks = v.count > 2 ? (v[2] as? Int ?? 0) : 0
                var ts = v.count > 3 ? (v[3] as? Double ?? (v[3] as? Int).map(Double.init)).map { Date(timeIntervalSince1970: $0) } : nil
                if ts == nil, let mon = v[0] as? String { ts = monthOnly.date(from: mon + "-01") }  // old rows: month only
                if let t = ts { out[k] = Spend(ts: t, cost: cost, tokens: toks) }
            }
        }
        stamp = mtime; rows = out
        return out
    }
}

func money(_ d: Double) -> String { d >= 1000 ? String(format: "$%.0f", d) : String(format: "$%.2f", d) }

/// Usage windows: a window starts at the top of the hour of the first message and lasts 5 hours, the way
/// Claude's session limits roll. This is an estimate: the plan's real counter lives on Anthropic's side.
func windows<T>(_ es: [T], _ ts: (T) -> Date) -> [(start: Date, end: Date, items: [T])] {
    var out: [(start: Date, end: Date, items: [T])] = []
    let cal = Calendar.current
    for e in es.sorted(by: { ts($0) < ts($1) }) {
        let t = ts(e)
        if let last = out.last, t < last.end {
            out[out.count - 1].items.append(e)
        } else {
            let start = cal.dateInterval(of: .hour, for: t)!.start
            out.append((start, start.addingTimeInterval(5 * 3600), [e]))
        }
    }
    return out
}

/// Real plan usage, saved by statusline.py whenever Claude Code updates its status line.
struct Limits { var fivePct: Double?; var fiveReset: Date?; var weekPct: Double?; var weekReset: Date?; var savedAt: Date }
func loadLimits() -> Limits? {
    let url = toolFolder.appendingPathComponent("state/rate_limits.json")
    guard let data = try? Data(contentsOf: url), let o = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
    let five = o["five_hour"] as? [String: Any] ?? [:], week = o["seven_day"] as? [String: Any] ?? [:]
    func date(_ v: Any?) -> Date? { (v as? Double).map { Date(timeIntervalSince1970: $0) } ?? (v as? Int).map { Date(timeIntervalSince1970: Double($0)) } }
    func num(_ v: Any?) -> Double? { (v as? Double) ?? (v as? Int).map(Double.init) }
    return Limits(fivePct: num(five["used_percentage"]), fiveReset: date(five["resets_at"]),
                  weekPct: num(week["used_percentage"]), weekReset: date(week["resets_at"]),
                  savedAt: date(o["saved_at"]) ?? .distantPast)
}

final class App: NSObject, NSApplicationDelegate, NSMenuDelegate {
    let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    let scanner = LogScanner()
    let ledger = Ledger()
    var timer: Timer?
    let time: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h:mm a"; return f }()
    let day: DateFormatter = { let f = DateFormatter(); f.dateFormat = "EEE M/d"; return f }()

    func applicationDidFinishLaunching(_ n: Notification) {
        item.button?.title = "✦ …"
        item.button?.toolTip = "Claude Code usage on this Mac"
        refresh()
        timer = Timer.scheduledTimer(withTimeInterval: 60, repeats: true) { [weak self] _ in self?.refresh() }
    }

    func menuWillOpen(_ menu: NSMenu) { refresh() }

    func refresh() {
        let cal = Calendar.current
        let now = Date()
        let weekStart = cal.date(byAdding: .day, value: -6, to: cal.startOfDay(for: now))!
        let logged = scanner.allByKey()
        let es = logged.values.filter { $0.ts >= weekStart.addingTimeInterval(-5 * 3600) }
        // $ and tokens for every reply ever: the logs, plus ledger rows for replies whose logs are gone.
        var spendByKey = ledger.load()
        for (k, e) in logged { spendByKey[k] = Spend(ts: e.ts, cost: e.cost, tokens: e.tokens) }
        let spend = Array(spendByKey.values)
        let week = es.filter { $0.ts >= weekStart }
        let today = es.filter { cal.isDateInToday($0.ts) }
        let sum = { (xs: [Entry]) in xs.reduce(0) { $0 + $1.tokens } }
        let limits = loadLimits()
        var current = windows(es, { $0.ts }).last.flatMap { now < $0.end ? $0 : nil }
        var realPct: Double? = nil
        if let l = limits, let reset = l.fiveReset, reset > now, let pct = l.fivePct {
            // Claude Code told us the real window: count tokens from its start.
            let start = reset.addingTimeInterval(-5 * 3600)
            current = (start, reset, es.filter { $0.ts >= start })
            realPct = pct
        }
        let k = UserDefaults.standard.double(forKey: "tokensPerPercent")
        let windowTokens = current.map { sum($0.items) } ?? 0
        let estPct: Double? = (realPct == nil && k > 0 && current != nil) ? Double(windowTokens) / k : nil
        // Menu bar shows only the session % (tokens are still in the dropdown).
        if let p = realPct {
            item.button?.title = "✦ \(Int(p.rounded()))%"
            item.button?.toolTip = "Claude session usage (from Claude Code)"
        } else if let p = estPct {
            item.button?.title = "✦ ~\(Int(p.rounded()))%"
            item.button?.toolTip = "Estimated session usage (no live % from Claude Code yet)"
        } else if current == nil {
            item.button?.title = "✦ 0%"   // no replies since the last window ended, so a fresh session
            item.button?.toolTip = "No Claude use in the current session window"
        } else {
            item.button?.title = "✦ –%"
            item.button?.toolTip = "Session % unknown: open Claude Code (it updates the % every minute) or use Set session %"
        }

        let m = item.menu ?? NSMenu()   // reuse the same menu so refreshing while it opens works
        m.removeAllItems(); m.delegate = self
        func add(_ t: String, bold: Bool = false, dim: Bool = false, to menu: NSMenu? = nil) {
            let i = NSMenuItem(title: t, action: nil, keyEquivalent: "")
            var attrs: [NSAttributedString.Key: Any] = [.font: bold ? NSFont.boldSystemFont(ofSize: 13) : NSFont.menuFont(ofSize: 13)]
            if dim { attrs[.foregroundColor] = NSColor.secondaryLabelColor }
            i.attributedTitle = NSAttributedString(string: t, attributes: attrs)
            (menu ?? m).addItem(i)
        }
        func sub(_ title: String, _ rows: [(String, Int)]) {
            let i = NSMenuItem(title: title, action: nil, keyEquivalent: ""); let s = NSMenu()
            for (k, v) in rows.sorted(by: { $0.1 > $1.1 }) where v > 0 { add("\(k): \(fmt(v))", to: s) }
            if s.items.isEmpty { add("Nothing yet", dim: true, to: s) }
            i.submenu = s; m.addItem(i)
        }
        func grouped(_ xs: [Entry], _ key: (Entry) -> String) -> [(String, Int)] {
            Dictionary(grouping: xs, by: key).map { ($0.key, sum($0.value)) }
        }

        add("Claude Code usage on this Mac", bold: true)
        m.addItem(.separator())
        if let w = current, let p = realPct, let l = limits {
            add("This session: \(Int(p.rounded()))% used · \(fmt(sum(w.items))) tokens · \(w.items.count) replies")
            add("Resets \(time.string(from: w.end)) · % from Claude Code, updated \(time.string(from: l.savedAt))", dim: true)
        } else if let w = current {
            let pctText = estPct.map { "~\(Int($0.rounded()))% used (estimate) · " } ?? ""
            add("This 5-hour window: \(pctText)\(fmt(sum(w.items))) tokens · \(w.items.count) replies")
            add("Started \(time.string(from: w.start)) · resets around \(time.string(from: w.end))", dim: true)
        } else {
            add("This 5-hour window: idle (nothing since the last one ended)")
        }
        if let l = limits, let wp = l.weekPct, let wr = l.weekReset, wr > now {
            add("This week: \(Int(wp.rounded()))% used · resets \(day.string(from: wr)) \(time.string(from: wr))")
        }

        // ---- $ and tokens by session, day, week, month, year ----
        m.addItem(.separator())
        add("Cost & tokens (at API list prices)", bold: true)
        // Rows are "label  $  tokens" with right-aligned columns.
        let tabs = NSMutableParagraphStyle()
        tabs.tabStops = [NSTextTab(textAlignment: .right, location: 250), NSTextTab(textAlignment: .right, location: 340)]
        func row(_ label: String, _ xs: [Spend], dim: Bool = false, bold: Bool = false, to menu: NSMenu? = nil) {
            let c = xs.reduce(0) { $0 + $1.cost }, t = xs.reduce(0) { $0 + $1.tokens }
            let i = NSMenuItem(title: label, action: nil, keyEquivalent: "")
            let font = NSFont.monospacedDigitSystemFont(ofSize: 13, weight: bold ? .bold : .regular)
            var attrs: [NSAttributedString.Key: Any] = [.font: font, .paragraphStyle: tabs]
            if dim || xs.isEmpty { attrs[.foregroundColor] = NSColor.secondaryLabelColor }
            i.attributedTitle = NSAttributedString(string: "\(label)\t\(money(c))\t\(fmt(t))", attributes: attrs)
            (menu ?? m).addItem(i)
        }
        func period(_ unit: Calendar.Component, _ d: Date) -> DateInterval { cal.dateInterval(of: unit, for: d)! }
        func inside(_ iv: DateInterval) -> [Spend] { spend.filter { $0.ts >= iv.start && $0.ts < iv.end } }
        let wins = windows(spend, { $0.ts })
        if let w = current { row("This session (5-hr window)", spend.filter { $0.ts >= w.start && $0.ts < w.end }) }
        else { row("This session (5-hr window)", []) }
        row("Today", inside(period(.day, now)))
        row("This week", inside(period(.weekOfYear, now)))
        row("This month", inside(period(.month, now)))
        row("This year", inside(period(.year, now)))
        func breakdown(_ title: String, _ rows: [(String, [Spend])]) {
            let i = NSMenuItem(title: title, action: nil, keyEquivalent: ""); let s = NSMenu()
            row("", [], dim: true, to: s); s.items[0].attributedTitle = NSAttributedString(string: "\t$\ttokens",
                attributes: [.font: NSFont.menuFont(ofSize: 11), .foregroundColor: NSColor.secondaryLabelColor, .paragraphStyle: tabs])
            for (label, xs) in rows { row(label, xs, to: s) }
            let all = rows.flatMap { $0.1 }
            s.addItem(.separator()); row("Total shown", all, bold: true, to: s)
            i.submenu = s; m.addItem(i)
        }
        let hour: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h a"; return f }()
        breakdown("By session (last 15)", wins.suffix(15).reversed().map {
            ("\(day.string(from: $0.start)) \(hour.string(from: $0.start))–\(hour.string(from: $0.end))", $0.items)
        })
        breakdown("By day (last 14)", (0..<14).map {
            let d = cal.date(byAdding: .day, value: -$0, to: now)!
            return ($0 == 0 ? "Today" : day.string(from: d), inside(period(.day, d)))
        })
        let md: DateFormatter = { let f = DateFormatter(); f.dateFormat = "M/d"; return f }()
        breakdown("By week (last 8)", (0..<8).map {
            let iv = period(.weekOfYear, cal.date(byAdding: .weekOfYear, value: -$0, to: now)!)
            return ($0 == 0 ? "This week" : "Week of \(md.string(from: iv.start))", inside(iv))
        })
        // Months and years from the first one with any data (back to the oldest log or ledger row).
        let first = spend.map { $0.ts }.min() ?? now
        let monthName: DateFormatter = { let f = DateFormatter(); f.dateFormat = "MMMM yyyy"; return f }()
        var months: [Date] = []; var mo = period(.month, now).start
        while mo >= period(.month, first).start && months.count < 24 { months.append(mo); mo = cal.date(byAdding: .month, value: -1, to: mo)! }
        breakdown("By month", months.map { (monthName.string(from: $0), inside(period(.month, $0))) })
        let thisYear = cal.component(.year, from: now)
        breakdown("By year", (cal.component(.year, from: first)...thisYear).reversed().map {
            (String($0), inside(period(.year, cal.date(from: DateComponents(year: $0, month: 6))!)))
        })
        add("Session/day/week = all Claude Code use on this Mac. API list prices, not your bill.", dim: true)
        m.addItem(.separator())
        add("Today: \(today.count) replies · \(today.reduce(0) { $0 + $1.web }) web searches (not in $)", dim: true)
        sub("Today by folder", grouped(today) { area($0.cwd) })
        sub("Today by model", grouped(today) { modelName($0.model) })
        sub("Last 7 days by folder", grouped(week) { area($0.cwd) })
        m.addItem(.separator())
        add("Tokens = new input + output + cache writes.", dim: true)
        add("Cheap cached re-reads not counted: \(fmt(today.reduce(0) { $0 + $1.cacheRead })) today.", dim: true)
        if realPct == nil {
            add("No live % from Claude Code yet. Use \"Set session %\" below, or type /usage in Claude Code.", dim: true)
        }
        m.addItem(.separator())
        let c = NSMenuItem(title: "Set session % from /usage…", action: #selector(calibrate), keyEquivalent: ""); c.target = self; m.addItem(c)
        lastWindowTokens = windowTokens
        let r = NSMenuItem(title: "Refresh now", action: #selector(refreshNow), keyEquivalent: "r"); r.target = self; m.addItem(r)
        let o = NSMenuItem(title: "Open usage logs folder", action: #selector(openLogs), keyEquivalent: ""); o.target = self; m.addItem(o)
        m.addItem(NSMenuItem(title: "Quit Claude Usage", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"))
        item.menu = m
    }

    var lastWindowTokens = 0
    @objc func refreshNow() { refresh() }
    /// Backup when Claude Code doesn't send the real %: type the % that /usage shows, and the app
    /// works out tokens-per-percent from this window's tokens to estimate from then on.
    @objc func calibrate() {
        let a = NSAlert()
        a.messageText = "What % does /usage show for your current session?"
        a.informativeText = "Type the number only, e.g. 11. The app uses it to estimate % from your token count from now on."
        let f = NSTextField(frame: NSRect(x: 0, y: 0, width: 120, height: 24)); a.accessoryView = f
        a.addButton(withTitle: "Save"); a.addButton(withTitle: "Cancel")
        NSApp.activate(ignoringOtherApps: true)
        guard a.runModal() == .alertFirstButtonReturn, let pct = Double(f.stringValue.replacingOccurrences(of: "%", with: "")),
              pct > 0, lastWindowTokens > 0 else { return }
        UserDefaults.standard.set(Double(lastWindowTokens) / pct, forKey: "tokensPerPercent")
        refresh()
    }
    @objc func openLogs() {
        NSWorkspace.shared.open(FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".claude/projects"))
    }
}

// Only one copy at a time (e.g. opened by hand while another copy is running).
if NSRunningApplication.runningApplications(withBundleIdentifier: "com.claudetoolkit.claude-usage").count > 1 { exit(0) }
let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.accessory)  // menu bar only, no Dock icon
app.run()
`````

<!-- tk:file path="build.sh" kind="script" sha256="babdea97401ee49a7796d80b84ae6d2e227005a83744fd7b4ed21b9952eef964" -->
`````bash
#!/bin/bash
# Builds /Applications/Claude Apps/Claude Usage.app from ClaudeUsage.swift, then restarts it.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APP="/Applications/Claude Apps/Claude Usage.app"
mkdir -p "$APP/Contents/MacOS"
swiftc -O -target "$(uname -m)-apple-macos13.0" "$DIR/ClaudeUsage.swift" -framework Cocoa -o "$APP/Contents/MacOS/ClaudeUsage"
cat > "$APP/Contents/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Claude Usage</string>
  <key>CFBundleIdentifier</key><string>com.claudetoolkit.claude-usage</string>
  <key>CFBundleExecutable</key><string>ClaudeUsage</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSUIElement</key><true/>
</dict>
</plist>
EOF
plutil -insert ToolFolder -string "$DIR" "$APP/Contents/Info.plist"
mkdir -p "$DIR/state"
codesign --force -s - "$APP" >/dev/null 2>&1 || true
pkill -x ClaudeUsage 2>/dev/null || true
sleep 1
open "$APP"
echo "Built and started: $APP"
`````

<!-- tk:file path="statusline.py" kind="script" sha256="89184648219bfeb0da42eabb36f30cfe58ba9ceaf3e8645c1ebe29db4a88368a" -->
`````python
"""Claude Code status line. Claude Code runs this and pipes in session data as JSON (see
https://code.claude.com/docs/en/statusline). It does three things:
1. Prints one short line for the bottom of the Claude Code screen, in this order: session % used (reset time),
   session $, session tokens, month's tokens, month's $, then context %.
2. Saves the rate-limit numbers to state/rate_limits.json so the Claude Usage menu bar app can show the real %.
3. Shows what this session, this month, and this calendar year would cost at Anthropic's public API prices (not what your plan bills).
Reads stdin and Claude Code's logs (~/.claude/projects); writes only files in state/. If the plan doesn't send
rate limits, it just leaves that part out."""
import json, os, sys, time, tempfile, glob
from datetime import datetime

# Public API list prices, $ per 1M tokens: (input, output, cache read). Cache writes: 1.25x input (5 min), 2x (1 h).
# Web searches aren't in the logs, so they're not counted (~$10 per 1,000).
PRICES = {"opus": (4.00, 20.00, 0.20), "sonnet": (2.00, 10.00, 0.10), "haiku": (0.10, 0.50, 0.01)}
LOGS = os.path.expanduser("~/.claude/projects")
COST_CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "cost_cache.json")

def reply_cost(model, u):
    i, o, cr = PRICES[next((k for k in PRICES if k in model), "opus")]
    cc = u.get("cache_creation") or {}
    w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
    w1 = cc.get("ephemeral_1h_input_tokens", 0)
    return (u.get("input_tokens", 0) * i + u.get("output_tokens", 0) * o
            + u.get("cache_read_input_tokens", 0) * cr + w5 * i * 1.25 + w1 * i * 2.0) / 1e6

def reply_tokens(u):
    """'New' tokens, same as the menu bar app: input + output + cache writes (cheap cached re-reads left out)."""
    return u.get("input_tokens", 0) + u.get("output_tokens", 0) + u.get("cache_creation_input_tokens", 0)

def fmt_tokens(n):
    if n >= 1e9: return f"{n / 1e9:.2f}B"
    if n >= 1e6: return f"{n / 1e6:.1f}M"
    if n >= 1e3: return f"{n / 1e3:.0f}K"
    return str(n)

def costs(session_path):
    """Returns ($ this session, $ this calendar month, $ this calendar year, session tokens, month tokens). Reads only the
    new part of each log since last time. The cache is also the long-term ledger: replies stay in it after Claude Code
    deletes old logs (30 days). Each reply is [month "YYYY-MM", $, tokens, unix time]; the menu bar app reads it too."""
    try: cache = json.load(open(COST_CACHE))
    except Exception: cache = {}
    month = datetime.now().strftime("%Y-%m")
    changed = False
    for path in glob.glob(LOGS + "/**/*.jsonl", recursive=True):
        try: size = os.path.getsize(path)
        except OSError: continue
        c = cache.get(path)
        if c and any(len(v) < 4 for v in c["replies"].values()):
            c["offset"] = 0  # older ledger rows had only month + $: re-read the log once to add tokens and time
        if c and c["offset"] == size: continue
        if not c or size < c["offset"]:
            if os.path.getmtime(path) < time.time() - 40 * 86400: continue  # older than this month's logs
            c = {"offset": 0, "replies": {}}
        with open(path, "rb") as f:
            f.seek(c["offset"]); chunk = f.read()
        end = chunk.rfind(b"\n") + 1  # only whole lines; a half-written line waits for next time
        for line in chunk[:end].split(b"\n"):
            if b'"usage"' not in line: continue
            try: d = json.loads(line)
            except Exception: continue
            m = d.get("message") or {}
            u = m.get("usage") if isinstance(m, dict) else None
            if not u or str(m.get("model", "")).startswith("<"): continue
            try: when = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
            except Exception: continue
            # same reply logged twice: the later line has the final counts and replaces the earlier one
            c["replies"][f"{m.get('id')}|{d.get('requestId', '')}"] = [
                when.strftime("%Y-%m"), round(reply_cost(m.get("model", ""), u), 6), reply_tokens(u), int(when.timestamp())]
        c["offset"] += end; cache[path] = c; changed = True
    if changed:
        os.makedirs(os.path.dirname(COST_CACHE), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(COST_CACHE))
        with os.fdopen(fd, "w") as f: json.dump(cache, f)
        os.replace(tmp, COST_CACHE)
    seen_month, seen_session, seen_year = {}, {}, {}
    sess_dir = session_path[:-6] if session_path and session_path.endswith(".jsonl") else None
    for path, c in cache.items():
        mine = path == session_path or (sess_dir and path.startswith(sess_dir + "/"))  # incl. its subagents
        for k, v in c["replies"].items():
            mon, cost, toks = v[0], v[1], (v[2] if len(v) > 2 else 0)
            if mon[:4] == month[:4]: seen_year[k] = (cost, toks)
            if mon == month: seen_month[k] = (cost, toks)
            if mine: seen_session[k] = (cost, toks)
    tot = lambda seen, i: sum(x[i] for x in seen.values())
    return (tot(seen_session, 0), tot(seen_month, 0), tot(seen_year, 0), tot(seen_session, 1), tot(seen_month, 1))

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "rate_limits.json")
try:
    d = json.load(sys.stdin)
except Exception:
    print("Claude"); sys.exit(0)

rl = d.get("rate_limits") or {}
five, week = rl.get("five_hour") or {}, rl.get("seven_day") or {}
if five or week:
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(STATE))
    with os.fdopen(fd, "w") as f:
        json.dump({"five_hour": five, "seven_day": week, "saved_at": time.time()}, f)
    os.replace(tmp, STATE)  # atomic, so the app never reads half a file

def clock(ts):
    try: return datetime.fromtimestamp(float(ts)).strftime("%-I:%M %p")
    except Exception: return "?"

model = (d.get("model") or {}).get("display_name") or "Claude"
parts = [model]
if five.get("used_percentage") is not None:
    parts.append(f"Session {five['used_percentage']:.0f}% (resets {clock(five.get('resets_at'))})")
if week.get("used_percentage") is not None:
    parts.append(f"Week {week['used_percentage']:.0f}%")
try:
    # Order: session %, session $, session tokens, month tokens, month $ (year $ is in the menu bar app).
    sess, mon, year, sess_tok, mon_tok = costs(d.get("transcript_path"))
    parts.append(f"Session ${sess:,.2f}")
    parts.append(f"Session {fmt_tokens(sess_tok)} tokens")
    parts.append(f"{datetime.now():%b} {fmt_tokens(mon_tok)} tokens")
    parts.append(f"{datetime.now():%b} ${mon:,.2f}")
except Exception:
    pass  # never break the status line over the cost math
ctx = (d.get("context_window") or {}).get("used_percentage")
if ctx is not None:
    parts.append(f"Context {ctx:.0f}%")
print(" · ".join(parts))
`````

<!-- tk:file path="CLAUDE.md" kind="rules" sha256="19c72fdb4068ec2c9f641bfb96b1132741e70f06a4527296ccef9906b44dcb13" -->
`````markdown
# Claude Usage (menu bar app)

A menu bar app ("✦ 13%") that shows how much of your Claude Code session limit you've used, plus tokens and estimated $ by session, day, week, month and year.

## Files
- `ClaudeUsage.swift`: the whole app (one file).
- `build.sh`: compiles it to `/Applications/Claude Apps/Claude Usage.app`, records this folder's path in the app, and restarts it. Run `bash build.sh` after any change, and after moving this folder. Keep the `-target <arch>-apple-macos13.0` flag (without it the app may not open, error -10825).
- `statusline.py`: Claude Code's status line (set in `~/.claude/settings.json` → `statusLine`). Claude Code pipes it the real plan usage (`rate_limits.five_hour` / `seven_day`) when the plan sends it. It prints one line at the bottom of Claude Code (session %, session $, session tokens, month tokens, month $, context %) and saves the % to `state/rate_limits.json` for the app.
- `state/cost_cache.json`: the long-term ledger. **Never delete it.** Claude Code deletes its own logs after 30 days; this keeps the month and year totals whole.
- `config/folders.txt`: labels for the "by folder" breakdowns (the user's file).

## How it works
- Reads (never writes) `~/.claude/projects/**/*.jsonl`, where Claude Code logs every reply's token counts.
- **Menu bar:** the real session % when a Claude Code session has updated the status line recently. Otherwise `✦ ~13%` if the user calibrated with "Set session % from /usage…", `✦ 0%` if nothing has run since the last window ended, else `✦ –%`.
- **$ is at Anthropic's public API list prices**, not what the user's plan bills. The price table is in two places that must match: `PRICES` in statusline.py and `replyCost` in the Swift. Web searches aren't counted.
- Dropdown: Cost & tokens (this session, today, week, month, year, plus by-session/day/week/month/year submenus), today's replies and web searches, breakdowns by folder and by model.

## Rules
- Read-only on Claude Code's logs. Writes only inside `state/`.
- Start at login is opt-in: only add it if the user says yes (System Settings → General → Login Items → + → Claude Usage).
`````

<!-- tk:file path="config/folders.txt" kind="user" sha256="d6d8834d0bcb967bc5f0daf031d85f150c54381bc0d30dc18e52812c58f1a4c5" -->
`````text
# Labels for the "by folder" breakdowns. One rule per line: Label = text that appears in the folder path.
# First match wins. Folders with no rule are grouped by their folder under your home folder
# (e.g. "Desktop/Classwork"). Takes effect the next time the app starts (bash build.sh restarts it).
# Examples:
# School = /Desktop/Classwork
# Side project = /Code/my-app
`````
