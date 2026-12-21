// Entry point, plus the command-line test flags (--render-*, --menubar-test and others; listed in app/README.md).
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

@main
struct Main {
    static func main() {
        signal(SIGPIPE, SIG_IGN)   // a helper script that exits early must not take the app down with it
        let args = CommandLine.arguments
        if args.contains("--watch-test") {   // test (stage 5): idle = no feed calls; a change in state/ refreshes within ~1 s; ignored files don't
            _ = NSApplication.shared
            let store = Store(); store.start()
            let wait = { (s: Double) in RunLoop.main.run(until: Date().addingTimeInterval(s)) }
            let probe = toolFolder + "/state/watch-probe.json", ignoredProbe = toolFolder + "/state/.watch-ignored"
            wait(3); let idle0 = store.refreshCount
            wait(4); let idle = store.refreshCount - idle0
            try? "{}".write(toFile: ignoredProbe, atomically: true, encoding: .utf8)
            wait(1.5); let ign = store.refreshCount - idle0 - idle
            let before = store.refreshCount, t0 = Date()
            try? "{\"t\": \(Date().timeIntervalSince1970)}".write(toFile: probe, atomically: true, encoding: .utf8)
            while store.refreshCount == before && Date().timeIntervalSince(t0) < 5 { wait(0.05) }
            let lag = Date().timeIntervalSince(t0)
            try? FileManager.default.removeItem(atPath: probe); try? FileManager.default.removeItem(atPath: ignoredProbe)
            print(String(format: "idle refreshes in 4 s: %d  after an ignored file: %d  after a state change: refreshed in %.2f s%@",
                         idle, ign, lag, store.refreshCount == before ? " (NO REFRESH)" : ""))
            exit(idle == 0 && ign == 0 && store.refreshCount > before && lag < 1.5 ? 0 : 1)
        }
        if let ai = args.firstIndex(of: "--render-aicheck"), ai + 1 < args.count {   // test: load files, run the checkers, draw the AI Check tab to a PNG
            _ = NSApplication.shared
            let m = AICheckModel.shared
            var loaded = false   // add() reads files off the main thread; wait for the text before running the checkers
            m.add(args[(ai + 2)...].filter { $0.hasPrefix("/") }.map { URL(fileURLWithPath: $0) }) { loaded = true }
            let until = Date().addingTimeInterval(30)
            while !loaded && Date() < until { RunLoop.main.run(until: Date().addingTimeInterval(0.05)) }
            let r = runAIChecks(m.text); m.run = r.run; m.error = r.error ?? ""
            print("files: \(m.files) problems: \(m.problems) words: \(r.run?.words ?? 0)")
            if let x = r.run {
                x.results.forEach { print("\($0.name): \($0.score.map(pct) ?? "-") (\($0.note))") }
                print("average \(x.average.map(pct) ?? "-") median \(x.median.map(pct) ?? "-")")
                print(x.overall.map { $0.lines.joined(separator: "\n") } ?? "overall: none")
            }
            if args.contains("--synth"), let x = r.run {   // Deeper look: real spawn, same code as the button; prints the Worker id
                m.startSynthesis(x)
                let until = Date().addingTimeInterval(60)
                while m.synthStarting && Date() < until { RunLoop.main.run(until: Date().addingTimeInterval(0.3)) }
                print("synth: \(m.synthId) \(m.synthError)" + (m.synthNote.isEmpty ? "" : " NOTE: \(m.synthNote)")); exit(0)
            }
            let st = Store()
            if let si = args.firstIndex(of: "--synth-id"), si + 1 < args.count { m.synthId = args[si + 1]; st.refresh(); RunLoop.main.run(until: Date().addingTimeInterval(3)) }
            let rd = ImageRenderer(content: AICheckView().environmentObject(st).padding(18).frame(width: 1000).background(Color(nsColor: .windowBackgroundColor)))
            rd.scale = 1
            if let img = rd.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ai + 1])) }
            exit(0)
        }
        if let pi = args.firstIndex(of: "--render-plugins"), pi + 1 < args.count {   // test: draw the Plugins page with real AppKit controls
            _ = NSApplication.shared
            NSApp.appearance = NSAppearance(named: .darkAqua)
            let store = Store(); store.refresh(); store.plugins = loadPlugins()
            RunLoop.main.run(until: Date().addingTimeInterval(1.0))
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 560, height: 600), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: PluginsView().environmentObject(store)); w.contentView = hv
            hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if let rep = hv.bitmapImageRepForCachingDisplay(in: hv.bounds) {
                hv.cacheDisplay(in: hv.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[pi + 1]))
            }
            print("plugins: " + store.plugins.map { "\($0.section)/\($0.name)=\(!$0.added ? "add" : $0.available ? "open" : $0.why)" }.joined(separator: ", "))
            exit(0)
        }
        if let si = args.firstIndex(of: "--render-settings"), si + 1 < args.count {   // test: draw the Settings sheet (read-only; 2026-12-19)
            _ = NSApplication.shared
            if args.contains("--dark") { NSApp.appearance = NSAppearance(named: .darkAqua) }
            let store = Store(); store.refresh()
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 460, height: 640), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: SettingsView().environmentObject(store)
                .background(Color(nsColor: .windowBackgroundColor))); w.contentView = hv
            RunLoop.main.run(until: Date().addingTimeInterval(3)); hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if let rep = hv.bitmapImageRepForCachingDisplay(in: hv.bounds) {
                hv.cacheDisplay(in: hv.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[si + 1]))
            }
            print("rendered settings, sec contact set=\(!store.snap.settings.secContact.isEmpty)")
            exit(0)
        }
        if let wi = args.firstIndex(of: "--render-welcome"), wi + 1 < args.count {   // test: draw one step of the setup window (--step 0-4; read-only, never saves, no model check: cached status only)
            _ = NSApplication.shared
            if args.contains("--dark") { NSApp.appearance = NSAppearance(named: .darkAqua) }
            let step = args.firstIndex(of: "--step").flatMap { $0 + 1 < args.count ? Int(args[$0 + 1]) : nil } ?? 0
            let store = Store(); store.refresh()
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 540, height: 560), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: WelcomeView(step: min(max(step, 0), 4), check: false).environmentObject(store)
                .background(Color(nsColor: .windowBackgroundColor))); w.contentView = hv
            RunLoop.main.run(until: Date().addingTimeInterval(3)); hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if let rep = hv.bitmapImageRepForCachingDisplay(in: hv.bounds) {
                hv.cacheDisplay(in: hv.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[wi + 1]))
            }
            print("rendered welcome step \(step), setup_done=\(store.snap.settings.setupDone)")
            exit(0)
        }
        if let si = args.firstIndex(of: "--render-plugin-sheet"), si + 2 < args.count {   // test: --render-plugin-sheet page|install|connectors <out.png> [link]
            _ = NSApplication.shared
            NSApp.appearance = NSAppearance(named: .darkAqua)
            let store = Store(); store.plugins = loadPlugins()
            let link = si + 3 < args.count ? args[si + 3] : ""
            let root: AnyView
            if args[si + 1] == "page" {   // the whole Plugins page, footer included, on a window background
                root = AnyView(PluginsView().environmentObject(store))
            } else if args[si + 1] == "install" {
                root = AnyView(PluginInstallView(link: link, preview: link.isEmpty ? nil : loadPluginPreview(link)))
            } else {
                let j = ((try? JSONSerialization.jsonObject(with: runCLI(["connectors", "--json"]))) as? J) ?? [:]
                root = AnyView(ConnectorsView(conns: (j["connectors"] as? [J] ?? []).map(ConnectorInfo.init), checkedAt: j.d("checked_at")).environmentObject(store))
            }
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 540, height: 560), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: root.background(Color(nsColor: .windowBackgroundColor))); w.contentView = hv
            hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if let rep = hv.bitmapImageRepForCachingDisplay(in: hv.bounds) {
                hv.cacheDisplay(in: hv.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[si + 2]))
            }
            exit(0)
        }
        if let hi = args.firstIndex(of: "--render-header"), hi + 1 < args.count {   // test: draw the dashboard's top 120 pt (tab bar, Plugins menu) with real AppKit controls
            _ = NSApplication.shared
            NSApp.appearance = NSAppearance(named: .darkAqua)
            let store = Store(); store.refresh(); store.plugins = loadPlugins()
            RunLoop.main.run(until: Date().addingTimeInterval(1.5))
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 980, height: 720), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: DashboardView().environmentObject(store)); w.contentView = hv
            hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            let r = NSRect(x: 0, y: hv.isFlipped ? 0 : hv.bounds.height - 120, width: hv.bounds.width, height: 120)
            if let rep = hv.bitmapImageRepForCachingDisplay(in: r) {
                hv.cacheDisplay(in: r, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[hi + 1]))
            }
            print("plugins in menu: " + store.plugins.filter(\.available).map(\.name).joined(separator: ", "))
            exit(0)
        }
        if let ri = args.firstIndex(of: "--render-recruiting"), ri + 1 < args.count {   // test: list plugins, draw the Recruiting window to a PNG
            _ = NSApplication.shared
            print("plugins: " + loadPlugins().map { "\($0.name)=\($0.available ? "ready" : "hidden")" }.joined(separator: ", "))
            let m = RecruitingModel.shared; m.reload()
            RunLoop.main.run(until: Date().addingTimeInterval(3))
            let dark = args.contains("--dark")
            if dark { NSApp.appearance = NSAppearance(named: .darkAqua) }   // the render below also sets .colorScheme
            let r = ImageRenderer(content: RecruitingContent().padding(18).frame(width: 960).background(Color(nsColor: .windowBackgroundColor))
                .environment(\.colorScheme, dark ? .dark : .light))
            r.scale = 1
            if let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ri + 1])) }
            print("ok=\(m.data.ok) groups=\(m.data.groups.map { "\($0.name):\($0.rows.count)" }) attention=\(m.data.attention.count) error=\(m.data.error)")
            exit(0)
        }
        if let ci = args.firstIndex(of: "--render-changes"), ci + 2 < args.count {   // test: draw a Worker's Changes sheet (--render-changes w3 out.png)
            _ = NSApplication.shared
            NSApp.appearance = NSAppearance(named: args.contains("--dark") ? .darkAqua : .aqua)
            let c = WorkerChanges.load(args[ci + 1])
            print("changes: \(c.files.filter { $0.changed }.count) of \(c.files.count) running=\(c.running) \(c.error)")
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 580), styleMask: [.titled], backing: .buffered, defer: false)
            let hv = NSHostingView(rootView: WorkerChangesView(wid: args[ci + 1], role: "Worker", data: c).environmentObject(Store()).background(Color(nsColor: .windowBackgroundColor))); w.contentView = hv
            hv.layoutSubtreeIfNeeded(); RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if let rep = hv.bitmapImageRepForCachingDisplay(in: hv.bounds) {
                hv.cacheDisplay(in: hv.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: args[ci + 2]))
            }
            exit(0)
        }
        if let ri = args.firstIndex(of: "--render-agents"), ri + 1 < args.count {   // test: draw the Agents tab to a PNG (2026-12-18)
            _ = NSApplication.shared
            let store = Store(); store.refresh()
            RunLoop.main.run(until: Date().addingTimeInterval(3))
            let r = ImageRenderer(content: AgentsView().environmentObject(store).padding(18).frame(width: 1000).background(Color(nsColor: .windowBackgroundColor)))
            r.scale = 1
            if let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ri + 1])) }
            print("rendered agents: main=\(store.snap.main?.name ?? "closed") dev=\(store.snap.dev?.name ?? "closed") workers=\(store.snap.workers.count)")
            exit(0)
        }
        if let ri = args.firstIndex(of: "--render-usage"), ri + 1 < args.count {   // test: draw the Usage tab to a PNG (t60)
            _ = NSApplication.shared
            let store = Store(); store.tab = 1; store.refresh()
            RunLoop.main.run(until: Date().addingTimeInterval(4))
            let r = ImageRenderer(content: UsageView().environmentObject(store).padding(18).frame(width: 1000).background(Color(nsColor: .windowBackgroundColor)))
            r.scale = 1
            if let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ri + 1])); print("rendered usage, mode=\(store.snap.budget.mode)") }
            exit(0)
        }
        if let ri = args.firstIndex(of: "--render-context"), ri + 1 < args.count {   // test: draw the Context tab to a PNG (2026-12-18)
            _ = NSApplication.shared
            let store = Store(); store.refresh()
            RunLoop.main.run(until: Date().addingTimeInterval(3))
            let r = ImageRenderer(content: StyleView().environmentObject(store).padding(18).frame(width: 1000).background(Color(nsColor: .windowBackgroundColor)))
            r.scale = 1
            if let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ri + 1])) }
            print("rendered context: \(store.snap.examples.map { "\($0.id):\($0.health)" }.joined(separator: " "))")
            exit(0)
        }
        if let ri = args.firstIndex(of: "--render-history"), ri + 1 < args.count {   // test: draw the History tab to a PNG
            _ = NSApplication.shared
            let store = Store(); store.loadHistory()
            RunLoop.main.run(until: Date().addingTimeInterval(0.5))
            if args.contains("--open-first"), let f = store.history.first(where: { !$0.workers.isEmpty }) { HistoryView.debugOpen = [f.id] }
            let r = ImageRenderer(content: HistoryView().environmentObject(store).padding(18).frame(width: 1000).background(Color(nsColor: .windowBackgroundColor)))
            r.scale = 1
            if let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t),
               let png = rep.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: args[ri + 1])); print("rendered \(store.history.count) rows") }
            exit(0)
        }
        if let ti = args.firstIndex(of: "--notify-test") {   // prints the notification permission and posts one test banner
            _ = NSApplication.shared
            if ti + 1 < args.count { freopen(args[ti + 1], "w", stdout); setvbuf(stdout, nil, _IONBF, 0) }   // optional output file
            let c = UNUserNotificationCenter.current(), sem = DispatchSemaphore(value: 0)
            c.requestAuthorization(options: [.alert]) { ok, err in
                print("authorized: \(ok)" + (err.map { " error: \($0.localizedDescription)" } ?? "")); sem.signal() }
            sem.wait()
            c.getNotificationSettings { s in print("status: \(s.authorizationStatus.rawValue) (0 not asked, 1 denied, 2 allowed, 3 provisional)"); sem.signal() }
            sem.wait()
            let n = UNMutableNotificationContent(); n.title = "Claude Dashboard"; n.body = "Test notification: notifications work."
            c.add(UNNotificationRequest(identifier: "notify-test", content: n, trigger: nil)) { e in
                print(e.map { "post failed: \($0.localizedDescription)" } ?? "posted"); sem.signal() }
            sem.wait()
            if args.contains("--banner") {   // show the fallback banner for 4 s
                let app = NSApplication.shared; app.setActivationPolicy(.accessory)
                Banners.shared.show(id: "t", title: "Claude Dashboard", body: "Test banner: this is how alerts look when macOS blocks notifications.") { print("clicked") }
                DispatchQueue.main.asyncAfter(deadline: .now() + 1) { print("banner: " + Banners.shared.debugDescription) }
                DispatchQueue.main.asyncAfter(deadline: .now() + 4) { exit(0) }; app.run()
            }
            exit(0)
        }
        if let i = args.firstIndex(of: "--icon"), i + 1 < args.count {  // build.sh: write the app icon PNG
            _ = NSApplication.shared
            let size = CGFloat(Double(args.count > i + 2 ? args[i + 2] : "1024") ?? 1024)
            func hexArg(_ f: String) -> NSColor? {   // optional --bg / --fg <hex>
                guard let k = args.firstIndex(of: f), k + 1 < args.count else { return nil }
                let h = args[k + 1].replacingOccurrences(of: "#", with: "")
                guard h.count == 6, let v = UInt32(h, radix: 16) else { return nil }
                return NSColor(srgbRed: CGFloat((v >> 16) & 255) / 255, green: CGFloat((v >> 8) & 255) / 255, blue: CGFloat(v & 255) / 255, alpha: 1)
            }
            let img = renderIcon(size: size, bgColor: hexArg("--bg"), fgColor: hexArg("--fg"))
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
