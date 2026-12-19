// The menu bar item, the dashboard window and the app's lifecycle.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - App: menu bar item + dashboard window

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, NSMenuDelegate {
    let store = Store()
    var item: NSStatusItem!
    var window: NSWindow?
    var notifier: Notifier!

    func applicationDidFinishLaunching(_ n: Notification) {
        NSApp.setActivationPolicy(.regular)  // always in the Dock with the robot icon (the user liked it there)
        NSApp.applicationIconImage = renderIcon(size: 512)
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        let menu = NSMenu(); menu.delegate = self; item.menu = menu
        notifier = Notifier(store: store) { [weak self] in self?.store.tab = 1; self?.openDashboard() }
        PluginWindows.shared.store = store
        store.onChange = { [weak self] s in self?.updateTitle(s); self?.notifier.observe(s); self?.afterFeed() }
        updateTitle(store.snap)
        store.start()
        if CommandLine.arguments.contains("--usage") { store.tab = 1 }
        if CommandLine.arguments.contains("--style") { store.tab = 2; openDashboard() }
        if CommandLine.arguments.contains("--agents") { store.tab = 0; openDashboard() }
        if CommandLine.arguments.contains("--history") { store.tab = 3; openDashboard() }
        if CommandLine.arguments.contains("--ai-check") { PluginWindows.shared.show("ai-check") }
        if CommandLine.arguments.contains("--recruiting") { PluginWindows.shared.show("recruiting") }
        if let wi = CommandLine.arguments.firstIndex(of: "--work-capture"), wi + 2 < CommandLine.arguments.count {
            // test: open one work plugin's window and save it as a PNG (our own window, no Screen Recording permission needed)
            let pid = CommandLine.arguments[wi + 1], out = CommandLine.arguments[wi + 2]
            PluginWindows.shared.store = store
            guard let p = loadPlugins().first(where: { $0.id == pid }) else { exit(2) }
            store.refresh(); PluginWindows.shared.showWork(p)
            DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) {
                if let w = NSApp.windows.first(where: { $0.title == p.name }),
                   let cg = CGWindowListCreateImage(.null, .optionIncludingWindow, CGWindowID(w.windowNumber), [.boundsIgnoreFraming, .nominalResolution]) {
                    try? NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: out))
                }
                exit(0)
            }
            return
        }
        if let ci = CommandLine.arguments.firstIndex(of: "--tabswitch-capture"), ci + 1 < CommandLine.arguments.count {
            // test: capture this app's own dashboard window (no Screen Recording permission needed for our own window)
            // every ~8 ms after a tab switch, as PNGs in <outdir>/<from>-<to>-<ms>.png. --mouse presses the tab bar like a real
            // click instead of setting the tab directly.
            let dir = CommandLine.arguments[ci + 1]; try? FileManager.default.createDirectory(atPath: dir, withIntermediateDirectories: true)
            store.tab = 0; openDashboard()
            DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) { [self] in
                guard let w = window else { exit(1) }
                var pairs: [(Int, Int)] = [(0, 1), (1, 2), (2, 3), (3, 0)]
                func shot(_ name: String) {
                    if let cg = CGWindowListCreateImage(.null, .optionIncludingWindow, CGWindowID(w.windowNumber), [.boundsIgnoreFraming, .nominalResolution]) {
                        let rep = NSBitmapImageRep(cgImage: cg)
                        try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: dir + "/" + name + ".png"))
                    }
                }
                func next() {
                    guard !pairs.isEmpty else { exit(0) }
                    let (a, b) = pairs.removeFirst()
                    shot("\(a)-\(b)-before")
                    var n = 0
                    let tm = Timer(timeInterval: 0.008, repeats: true) { tm in
                        shot("\(a)-\(b)-\(String(format: "%03d", n * 8))")
                        n += 1; if n > 60 { tm.invalidate(); DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { next() } }
                    }
                    RunLoop.main.add(tm, forMode: .common)   // keeps firing during the control's mouse tracking loop
                    if CommandLine.arguments.contains("--mouse"), let idx = tabOrder.firstIndex(of: b) {
                        // a real press on the tab's centre (TabBar.frames): mouse down, mouse up 120 ms later (posted, so
                        // any tracking loop sees it)
                        let f = TabBar.frames[tabOrder[idx]] ?? .zero
                        let pt = NSPoint(x: f.midX, y: w.frame.height - f.midY)   // .global is window coordinates, title bar included
                        func ev(_ t: NSEvent.EventType) -> NSEvent? { NSEvent.mouseEvent(with: t, location: pt, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
                                                                                          windowNumber: w.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: t == .leftMouseDown ? 1 : 0) }
                        DispatchQueue.main.asyncAfter(deadline: .now() + 0.12) { if let u = ev(.leftMouseUp) { NSApp.postEvent(u, atStart: false) } }
                        if let d = ev(.leftMouseDown) { NSApp.sendEvent(d) }
                    } else { store.tab = b }
                }
                next()
            }
        }
        if let ti = CommandLine.arguments.firstIndex(of: "--tabswitch-test"), ti + 1 < CommandLine.arguments.count {
            // test: switch through every tab and log any change to the window frame or the hosting view's size while it settles
            let out = CommandLine.arguments[ti + 1]
            store.tab = 0; openDashboard()
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [self] in
                guard let w = window, let hv = w.contentView else { exit(1) }
                var log: [String] = ["start frame \(w.frame) content \(hv.frame) minSize \(w.contentMinSize) maxSize \(w.contentMaxSize)"]
                var order = tabOrder + [0]
                func next() {
                    guard !order.isEmpty else { try? log.joined(separator: "\n").write(toFile: out, atomically: true, encoding: .utf8); exit(0) }
                    let t = order.removeFirst(); store.tab = t
                    var last = ""; var n = 0
                    Timer.scheduledTimer(withTimeInterval: 0.005, repeats: true) { tm in
                        func scrolls(_ v: NSView) -> [NSScrollView] { (v as? NSScrollView).map { [$0] } ?? v.subviews.flatMap(scrolls) }
                        let docs = scrolls(hv).map { sv in "\(Int(sv.frame.minX)),\(Int(sv.frame.width)) doc \(Int(sv.documentView?.frame.width ?? -1))x\(Int(sv.documentView?.frame.height ?? -1))" }.joined(separator: " | ")
                        let cur = "scroll [\(docs)] win \(Int(w.frame.width))x\(Int(w.frame.height))@\(Int(w.frame.minX)),\(Int(w.frame.minY)) fit \(Int(hv.fittingSize.width))x\(Int(hv.fittingSize.height)) min \(Int(w.contentMinSize.width))x\(Int(w.contentMinSize.height))"
                        if cur != last { log.append("tab \(t) t+\(n * 10)ms: \(cur)"); last = cur }
                        n += 1; if n > 120 { tm.invalidate(); next() }
                    }
                }
                next()
            }
        }
        if let mi = CommandLine.arguments.firstIndex(of: "--menubar-test"), mi + 1 < CommandLine.arguments.count {
            // test: after a live refresh, draw this app's own menu bar button to a PNG and print its title + tooltip
            // (the app draws its own view, so no Screen Recording permission is needed)
            let out = CommandLine.arguments[mi + 1]
            DispatchQueue.main.asyncAfter(deadline: .now() + 3) { [self] in
                updateTitle(store.snap)
                guard let b = item.button else { exit(1) }
                b.window?.appearance = NSAppearance(named: .darkAqua)
                let r = b.bounds
                if let rep = b.bitmapImageRepForCachingDisplay(in: r) {
                    b.cacheDisplay(in: r, to: rep)
                    let bg = NSImage(size: NSSize(width: r.width * 4, height: r.height * 4))   // 4x, on a dark bar like the user's
                    bg.lockFocus(); NSColor(white: 0.12, alpha: 1).setFill(); NSRect(origin: .zero, size: bg.size).fill()
                    NSGraphicsContext.current?.imageInterpolation = .none
                    let im = NSImage(size: r.size); im.addRepresentation(rep)
                    im.draw(in: NSRect(origin: .zero, size: bg.size), from: .zero, operation: .sourceOver, fraction: 1); bg.unlockFocus()
                    if let t = bg.tiffRepresentation, let br = NSBitmapImageRep(data: t), let png = br.representation(using: .png, properties: [:]) {
                        try? png.write(to: URL(fileURLWithPath: out)) }
                }
                let s = store.snap
                print("title: \(b.attributedTitle.string)  scalars: \(b.attributedTitle.string.unicodeScalars.map { String($0.value, radix: 16) }.joined(separator: " "))")
                print("tooltip: \(b.toolTip ?? "")")
                print("main: \(s.main.map { "\($0.name) \($0.status)" } ?? "closed")  dev: \(s.dev.map { "\($0.name) \($0.status)" } ?? "closed")  workers: \(s.liveWorkers.count)")
                exit(0)
            }
            return
        }
        if CommandLine.arguments.contains("--show") || CommandLine.arguments.contains("--usage") { openDashboard() }
    }

    /// Menu bar dots, one group each, split by a thin rounded vertical bar (Next Event's shape): the main agent's orange ●
    /// while he's open, Steve's blue ● while he's active (working or needs you, or one of his Workers live; none when idle
    /// or closed), then "3●" for live Workers (forest green dot, white count). Dot colors follow Settings (color.main /
    /// color.dev / color.worker). ○ when nothing is active. (Orchestrator Bob's gold dot and the Controller count went 2026-12-18.)
    func updateTitle(_ s: Snapshot) {
        let font = NSFont.menuBarFont(ofSize: 0)
        let n = s.liveWorkers.count
        var groups: [NSAttributedString] = []
        func group(_ count: Int?, _ dot: NSColor) -> NSAttributedString {
            let g = NSMutableAttributedString()
            if let c = count { g.append(NSAttributedString(string: "\(c)", attributes: [.foregroundColor: NSColor.labelColor, .font: font])) }
            g.append(NSAttributedString(string: "●", attributes: [.foregroundColor: dot, .font: font]))
            return g
        }
        if s.main != nil { groups.append(group(nil, nsOrange)) }
        let devOn = s.dev?.active ?? false
        if devOn { groups.append(group(nil, nsBlue)) }
        if n > 0 { groups.append(group(n, nsGreen)) }
        // a thin rounded white bar, the same shape as Next Event's calendar bar: between groups, and always one at the
        // right end so the indicator stays separated from the next menu bar item (the calendar), even when it shows ○
        func bar() -> NSAttributedString {
            let a = NSTextAttachment()
            a.image = NSImage(size: NSSize(width: 4, height: 15), flipped: false) { r in
                NSColor.labelColor.setFill()   // white on a dark menu bar (the user's pick), black on a light one
                NSBezierPath(roundedRect: r.insetBy(dx: 0.5, dy: 0), xRadius: 1.5, yRadius: 1.5).fill()
                return true
            }
            a.bounds = NSRect(x: 0, y: (font.capHeight - 15) / 2, width: 4, height: 15)
            let b = NSMutableAttributedString(string: " ", attributes: [.font: font])
            b.append(NSAttributedString(attachment: a))
            return b
        }
        let t = NSMutableAttributedString()
        for (i, g) in groups.enumerated() {
            if i > 0 { t.append(bar()); t.append(NSAttributedString(string: " ", attributes: [.font: font])) }
            t.append(g)
        }
        if t.length == 0 { t.append(NSAttributedString(string: "○", attributes: [.foregroundColor: NSColor.labelColor, .font: font])) }
        t.append(bar())
        item.button?.attributedTitle = t
        var tip: [String] = []
        tip.append(s.main.map { "\($0.name) \($0.status == "working" ? "working" : "open")" } ?? "\(s.mainName) not open")
        if devOn { tip.append("\(s.devName) working") }
        tip.append("\(n) Worker\(n == 1 ? "" : "s")")
        item.button?.toolTip = tip.joined(separator: " · ")
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        let s = store.snap
        let head = NSMenuItem(title: s.main.map { "\($0.name) · \($0.model)" } ?? "\(s.mainName) not open", action: nil, keyEquivalent: "")
        head.isEnabled = false; menu.addItem(head)
        if let c = s.main, !(c.say.isEmpty && c.activity.isEmpty) {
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
        add(menu, "Open Dashboard", #selector(openDashboard), "")
        if s.main == nil { add(menu, "Open \(s.mainName)", #selector(startMain), "") }
        else { add(menu, "Show \(s.mainName)'s Terminal", #selector(focusMain), "") }
        if !s.liveWorkers.isEmpty { add(menu, "Stop All Workers", #selector(stopAll), "") }
        menu.addItem(.separator())
        add(menu, "Quick Start", #selector(quickStart), "")
        add(menu, "Open Context Folder", #selector(openExamplesFolder), "")
        if s.canLearn { add(menu, "Learn From My Examples", #selector(learn), "") }
        menu.addItem(.separator())
        add(menu, "Quit Claude Dashboard", #selector(NSApplication.terminate(_:)), "", target: NSApp)
    }

    private func add(_ menu: NSMenu, _ title: String, _ sel: Selector, _ key: String, target: AnyObject? = nil) {
        let m = NSMenuItem(title: title, action: sel, keyEquivalent: key)
        m.target = target ?? self
        menu.addItem(m)
    }

    @objc func startMain() { store.act(["start"]) }
    @objc func focusMain() { store.act(["focus", "main"]) }
    @objc func stopAll() { store.act(["kill", "all"]) }
    @objc func openExamplesFolder() { openExamples(store.snap.examplesPath); store.tab = 2; openDashboard() }
    @objc func learn() { store.act(["learn"]) }
    @objc func quickStart() { openDashboard(); if !store.sheetUp { store.sheet = .quickStart } }   // never over setup, a drop or a review

    /// Test runs (--tabswitch-*, --menubar-test, …) never open the setup window or check models.
    static let isTestRun = CommandLine.arguments.dropFirst().contains { a in
        a.hasPrefix("--render-") || a.hasPrefix("--tabswitch-") ||
            ["--menubar-test", "--work-capture", "--watch-test", "--notify-test"].contains(a)
    }
    private var launchChecked = false, welcomePending = false

    /// After every feed (Store.onChange). The first one decides: setup done (setup_done true or missing) → check which
    /// models this login can use if that's over a week old (2026-12-18); setup not done → the setup window, whose own
    /// `welcome status --check` does that check, so the two never run at once. The window waits while another sheet,
    /// a drop or a typed task is up and opens on a later feed. Closing it without finishing shows it again next launch.
    func afterFeed() {
        if !launchChecked {
            launchChecked = true
            if store.snap.settings.setupDone {
                if !AppDelegate.isTestRun {
                    DispatchQueue.global(qos: .utility).async { [weak self] in
                        _ = runCLI(["models", "--if-stale"]); DispatchQueue.main.async { self?.store.refresh() }
                    }
                }
            } else if !AppDelegate.isTestRun {
                welcomePending = true
                store.act(["examples"])   // makes the Context folder's you/ section if it's missing (off the main thread)
            }
        }
        guard welcomePending, !store.sheetUp else { return }
        welcomePending = false
        openDashboard()
        store.sheet = .welcome
    }

    @objc func openDashboard() {
        if window == nil {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 980, height: 720),
                             styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            w.title = "Claude Dashboard"
            let hv = NSHostingView(rootView: DashboardView().environmentObject(store))
            hv.sizingOptions = [.minSize]   // the window takes only its minimum size from SwiftUI, not each tab's ideal size
            w.contentView = hv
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
    func applicationDidBecomeActive(_ n: Notification) { NSApp.applicationIconImage = renderIcon(size: 512); notifier?.recheckPermission() }

    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool { openDashboard(); return true }
}
