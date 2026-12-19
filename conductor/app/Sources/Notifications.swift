// Notifications and in-app banners.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - Notifications

/// Watches consecutive snapshots and posts banners (no sound). The first snapshot only seeds state.
final class Notifier: NSObject, UNUserNotificationCenterDelegate {
    private let store: Store
    private let openUsage: () -> Void
    private var prev: [String: String] = [:]
    private var workingSince: [String: Double] = [:]
    private var seeded = false
    private let key = "notifiedUsageIds"

    init(store: Store, openUsage: @escaping () -> Void) {
        self.store = store; self.openUsage = openUsage
        super.init()
        guard Bundle.main.bundleIdentifier != nil else { return }
        let c = UNUserNotificationCenter.current()
        c.delegate = self
        c.requestAuthorization(options: [.alert]) { _, _ in
            c.getNotificationSettings { st in DispatchQueue.main.async { self.systemAllowed = st.authorizationStatus == .authorized } }
        }
    }
    /// macOS refuses Notification Center banners for ad-hoc-signed apps ("Notifications are not allowed for this
    /// application"). Then the same message shows as a small banner the app draws itself (top right, no sound).
    private var systemAllowed = false
    /// The user may turn notifications on or off in System Settings while the app runs: check again when it's opened.
    func recheckPermission() {
        guard Bundle.main.bundleIdentifier != nil else { return }
        UNUserNotificationCenter.current().getNotificationSettings { st in DispatchQueue.main.async { self.systemAllowed = st.authorizationStatus == .authorized } }
    }

    private func post(_ id: String, _ title: String, _ body: String, kind: String, arg: String = "") {
        guard Bundle.main.bundleIdentifier != nil else { return }
        if !systemAllowed { Banners.shared.show(id: id, title: title, body: body) { [weak self] in self?.handle(kind, arg) }; return }
        let c = UNMutableNotificationContent()
        c.title = title; c.body = body; c.userInfo = ["kind": kind, "arg": arg]
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: id, content: c, trigger: nil))
    }

    func observe(_ s: Snapshot) {
        let n = s.settings.notif
        let on = n["enabled"] ?? true, fin = on && (n["finished"] ?? true), need = on && (n["needs_you"] ?? true), usage = on && (n["usage"] ?? true)
        var cur: [String: String] = [:]
        let terminalFront = NSWorkspace.shared.frontmostApplication?.bundleIdentifier == "com.apple.Terminal"
        let leads = [s.main, s.dev].compactMap { $0 }
        let ownerless = Set(s.workers.filter { w in !leads.contains { $0.id == w.parent } }.map(\.id))

        for w in s.workers {
            cur[w.id] = w.status
            guard seeded, let old = prev[w.id] ?? Optional("new"), old != w.status else { continue }
            if fin, w.status == "done" || w.status == "failed" {
                post("worker-done-" + w.id, "\(w.id) · \(w.role) \(w.status == "done" ? "finished" : "didn't finish")",
                     w.summary.isEmpty ? w.task : w.summary, kind: "report", arg: w.id)
            }
            if need, w.status == "needs_you", ownerless.contains(w.id) {
                post("needs-" + w.id, "\(w.id) · \(w.role) needs you", w.question.isEmpty ? w.task : w.question, kind: "focus", arg: w.id)
            }
        }
        for c in [s.main].compactMap({ $0 }) {   // Steve shows his own Terminal, so only the main agent gets a "finished" banner
            cur[c.id] = c.status
            if c.status == "working" && workingSince[c.id] == nil { workingSince[c.id] = s.now }
            guard seeded, let old = prev[c.id], old != c.status else { if c.status != "working" { workingSince[c.id] = nil }; continue }
            if fin, old == "working", c.status == "idle", let t = workingSince[c.id], s.now - t >= 30, !terminalFront {
                post("conductor-done-" + c.id, "\(c.name) finished", c.say.isEmpty ? c.activity : c.say, kind: "focus", arg: c.id)
            }
            if need, c.status == "needs_you" || c.status == "waiting" {
                post("needs-" + c.id, "\(c.name) needs you", c.activity, kind: "focus", arg: c.id)
            }
            if c.status != "working" { workingSince[c.id] = nil }
        }
        for x in s.solo {
            cur[x.id] = x.status
            if seeded, need, let old = prev[x.id], old != x.status, x.status == "needs_you" || x.status == "waiting" {
                post("needs-" + x.id, "\(x.cwd.isEmpty ? "A session" : x.cwd) needs you", x.activity, kind: "focus", arg: x.id)
            }
        }
        prev = cur; seeded = true

        if usage {
            var done = UserDefaults.standard.stringArray(forKey: key) ?? []
            for a in s.usageAlerts where !done.contains(a.id) && s.now - a.at <= 1800 {
                post("usage-" + a.id, a.title, a.body, kind: "usage")
                done.append(a.id)
            }
            UserDefaults.standard.set(Array(done.suffix(200)), forKey: key)
        }
        if on && (n["weekly_recap"] ?? true) { checkWeeklyRecap() }
    }

    // Weekly recap (2026-12-18): Friday after 5 pm local time (or later that weekend, still the same ISO week), once per
    // ISO week, and only if anything ran. Says what `conductor recap` says; tapping it opens the Usage tab.
    private let recapKey = "weeklyRecapWeek"        // the last ISO week a recap was shown, e.g. "2026-W51"
    private var recapCheckedAt = Date.distantPast   // a week with nothing run yet is looked at again an hour later
    private var recapRunning = false

    private func checkWeeklyRecap() {
        let now = Date(), cal = Calendar.current
        let wd = cal.component(.weekday, from: now), hr = cal.component(.hour, from: now)   // 1 Sunday ... 6 Friday, 7 Saturday
        guard (wd == 6 && hr >= 17) || wd == 7 || wd == 1 else { return }
        var iso = Calendar(identifier: .iso8601); iso.timeZone = .current
        let c = iso.dateComponents([.yearForWeekOfYear, .weekOfYear], from: now)
        let week = String(format: "%d-W%02d", c.yearForWeekOfYear ?? 0, c.weekOfYear ?? 0)
        guard UserDefaults.standard.string(forKey: recapKey) != week, !recapRunning, now.timeIntervalSince(recapCheckedAt) > 3600 else { return }
        recapRunning = true; recapCheckedAt = now
        DispatchQueue.global(qos: .utility).async {
            let j = (try? JSONSerialization.jsonObject(with: runCLI(["recap", "--json"]))) as? J
            DispatchQueue.main.async {
                self.recapRunning = false
                guard let j = j, j.b("active") else { return }
                UserDefaults.standard.set(week, forKey: self.recapKey)
                let lines = (j["lines"] as? [String]) ?? [j.s("text")]
                self.post("recap-" + week, j.s("title").isEmpty ? "Your week" : j.s("title"), lines.joined(separator: "\n"), kind: "usage")
            }
        }
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification, withCompletionHandler h: @escaping (UNNotificationPresentationOptions) -> Void) { h([.banner]) }

    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse, withCompletionHandler h: @escaping () -> Void) {
        let i = r.notification.request.content.userInfo
        let arg = (i["arg"] as? String) ?? "", kind = (i["kind"] as? String) ?? ""
        DispatchQueue.main.async { self.handle(kind, arg) }
        h()
    }

    func handle(_ kind: String, _ arg: String) {
        switch kind {
        case "report":   // a Worker that failed has no report: show it instead
            let path = "\(toolFolder)/state/results/\(arg).md"
            if FileManager.default.fileExists(atPath: path) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) } else { store.act(["focus", arg]) }
        case "focus": store.act(["focus", arg])
        case "usage": openUsage()
        default: break
        }
    }
}

/// Fallback banners: a borderless, non-activating panel in the top-right corner, like a notification. Up to 3 stack;
/// each closes after 8 s or on click (which runs its action). Same id = replace, so an event shows once.
final class Banners {
    static let shared = Banners()
    private var panels: [(id: String, panel: NSPanel)] = []
    private var serial = 0   // each banner's own number, so an old timer never closes the banner that replaced it

    func show(id: String, title: String, body: String, action: @escaping () -> Void) {
        close(id)
        let p = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 340, height: 72), styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false)
        p.level = .statusBar; p.isOpaque = false; p.backgroundColor = .clear; p.hasShadow = true
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let view = BannerView(title: title, bodyText: body) { [weak self] in action(); self?.close(id) } dismiss: { [weak self] in self?.close(id) }
        p.contentView = NSHostingView(rootView: view)
        panels.append((id, p)); if panels.count > 3 { panels.first.map { $0.panel.orderOut(nil) }; panels.removeFirst() }
        layout(); p.orderFrontRegardless()
        serial += 1; let mine = serial; p.identifier = NSUserInterfaceItemIdentifier("banner-\(mine)")
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in
            guard let self = self, let cur = self.panels.first(where: { $0.id == id }), cur.panel.identifier?.rawValue == "banner-\(mine)" else { return }
            self.close(id)
        }
    }

    var debugDescription: String { panels.map { "\($0.id) visible=\($0.panel.isVisible) frame=\(NSStringFromRect($0.panel.frame)) screen=\(NSStringFromRect(NSScreen.main?.visibleFrame ?? .zero))" }.joined(separator: "; ") }

    private func close(_ id: String) {
        panels.filter { $0.id == id }.forEach { $0.panel.orderOut(nil) }
        panels.removeAll { $0.id == id }; layout()
    }

    private func layout() {
        guard let f = NSScreen.main?.visibleFrame else { return }
        var y = f.maxY - 10
        for (_, p) in panels.reversed() {
            y -= p.frame.height
            p.setFrameOrigin(NSPoint(x: f.maxX - p.frame.width - 12, y: y)); y -= 8
        }
    }
}

struct BannerView: View {
    let title: String, bodyText: String
    let tap: () -> Void, dismiss: () -> Void
    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 32, height: 32)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.system(size: 13, weight: .semibold)).lineLimit(1)
                Text(bodyText).font(.system(size: 12)).foregroundColor(.secondary).lineLimit(2)
            }
            Spacer(minLength: 0)
            Button(action: dismiss) { Image(systemName: "xmark").font(.system(size: 9, weight: .bold)) }.accessibilityLabel("Dismiss")
                .buttonStyle(.plain).foregroundColor(.secondary)
        }
        .padding(12).frame(width: 340, height: 72, alignment: .topLeading)
        .background(VisualEffectBlur().clipShape(RoundedRectangle(cornerRadius: 14)))
        .overlay(RoundedRectangle(cornerRadius: 14).stroke(Color.primary.opacity(0.08)))
        .contentShape(Rectangle()).onTapGesture(perform: tap)
    }
}

struct VisualEffectBlur: NSViewRepresentable {
    func makeNSView(context: Context) -> NSVisualEffectView {
        let v = NSVisualEffectView(); v.material = .popover; v.blendingMode = .behindWindow; v.state = .active; return v
    }
    func updateNSView(_ v: NSVisualEffectView, context: Context) {}
}
