// The Plugins page, plugin windows (PluginWindows) and the work plugin window (Studying).
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - Plugins (plugins/<id>/plugin.json; `conductor plugins --json`)
// The Plugins page opens each one in its own window, so the dashboard window never changes.
// A plugin whose app or data folder is missing is hidden. Plugins only read: nothing here writes a file.

struct PluginInfo: Identifiable {
    let id, name, icon, opens, app, view, about, section, why: String
    let available, installed, added: Bool        // added: on the user's list (Plugins page > Add), 2026-12-18
    let buckets, workerRoles: [String]           // work plugins: their context buckets and Workers
    let termSystem: String; let summer: Bool      // Studying: semester or quarter ("" until set up)
    let folder: String; let folderReady: Bool     // a plugin's own folder (Studying: ~/Desktop/Studying), 2026-12-18
    let sourceURL: String                         // installed from a link (.source.json): it can be uninstalled, 2026-12-18
    let uses: [(label: String, connected: Bool)]  // plugin.json "connectors" against the last check: "Google Drive ✓"
    init(_ j: J) {
        sourceURL = j.s("source_url")
        uses = (j["connector_uses"] as? [J] ?? []).map { ($0.s("label"), $0.s("status") == "connected") }
        buckets = j["buckets"] as? [String] ?? []; workerRoles = j["worker_roles"] as? [String] ?? []
        folder = j.s("folder"); folderReady = (j["folder_ready"] as? Bool) ?? false
        let t = j["terms"] as? J ?? [:]; termSystem = t.s("system"); summer = (t["summer"] as? Bool) ?? false
        id = j.s("id"); name = j.s("name"); icon = j.s("icon").isEmpty ? "puzzlepiece.extension" : j.s("icon")
        opens = j.s("opens"); app = j.s("app"); view = j.s("view"); about = j.s("about")
        section = j.s("section").isEmpty ? "general" : j.s("section"); why = j.s("why")
        available = (j["available"] as? Bool) ?? false; installed = (j["installed"] as? Bool) ?? true
        added = (j["added"] as? Bool) ?? true
    }
}

func loadPlugins() -> [PluginInfo] {
    ((try? JSONSerialization.jsonObject(with: runCLI(["plugins", "--json"]))) as? [J] ?? []).map(PluginInfo.init)
}

func openPlugin(_ p: PluginInfo) {
    if p.opens == "app" {
        // Launches the app as it is (its own window and look); a running background app gets a reopen, which shows its window.
        let cfg = NSWorkspace.OpenConfiguration(); cfg.activates = true
        NSWorkspace.shared.openApplication(at: URL(fileURLWithPath: p.app), configuration: cfg) { _, _ in }
    } else if p.view == "work" {
        PluginWindows.shared.showWork(p)
    } else {
        PluginWindows.shared.show(p.view)
    }
}

/// A work plugin's window (2026-12-03, t30; since 2026-12-18 only Studying is one): ask for something, see which Workers
/// it uses, its own folder, and any context buckets with Learn. Studying also picks semesters or quarters.
struct WorkPluginView: View {
    @EnvironmentObject var store: Store
    let opened: PluginInfo   // as it was when the window opened; `plugin` follows later changes (Add/Remove, terms set)
    init(plugin: PluginInfo) { opened = plugin }
    private var plugin: PluginInfo { store.plugins.first { $0.id == opened.id } ?? opened }
    @State private var ask = ""
    @State private var sent = ""
    @State private var system = "semester"
    @State private var summer = false
    @State private var termsSet = ""
    var body: some View {
        let mine = plugin.buckets.compactMap { b in store.snap.examples.first { $0.id == b } }   // in the plugin's own order
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack(spacing: 12) {
                    Image(systemName: plugin.icon).font(.system(size: 26)).foregroundColor(mainOrange).frame(width: 34)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(plugin.name).font(.title2.weight(.semibold))
                        Text(plugin.about).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                    }
                }
                Card {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Ask for something").font(.headline)
                        TextField(plugin.id == "studying" ? "e.g. Make a study guide for my finance midterm" : "What do you need?",
                                  text: $ask, axis: .vertical)
                            .lineLimit(2...5).textFieldStyle(.roundedBorder)
                        HStack {
                            Text(sent).font(.caption).foregroundColor(.secondary)
                            Spacer()
                            Button("Send to \(store.snap.mainName)") {
                                store.act(["drop", "--note", "[\(plugin.name)] " + ask.trimmingCharacters(in: .whitespacesAndNewlines)])
                                sent = "Sent to \(store.snap.mainName)."; ask = ""
                            }
                            .buttonStyle(.borderedProminent).tint(mainOrange)
                            .disabled(ask.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        }
                        if !plugin.workerRoles.isEmpty {
                            Text("Workers: " + plugin.workerRoles.joined(separator: ", ")).font(.caption).foregroundColor(.secondary)
                        }
                    }
                }
                if !plugin.folder.isEmpty {
                    Card {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("\(plugin.name) folder").font(.headline)
                            Text(plugin.folder.replacingOccurrences(of: NSHomeDirectory(), with: "~")).font(.callout.monospaced()).foregroundColor(.secondary)
                            if plugin.folderReady || !termsSet.isEmpty {
                                if plugin.id == "studying" {
                                    Text("Classes by term (F26, W27, S27, Su27), finished terms in Classes/Archive, plus Extracurricular.")
                                        .font(.caption).foregroundColor(.secondary)
                                }
                                HStack {
                                    Button("Open Folder") { openExamples(plugin.folder) }
                                    if plugin.id == "studying" {
                                        Button("Classes") { openExamples(plugin.folder + "/Classes") }
                                        Button("Extracurricular") { openExamples(plugin.folder + "/Extracurricular") }
                                    }
                                }.controlSize(.small)
                            } else {
                                Text("Not made yet. Pick your terms below and it's created with Classes and Extracurricular inside.")
                                    .font(.caption).foregroundColor(.secondary)
                            }
                        }
                    }
                }
                if plugin.id == "studying" {
                    Card {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("Your school terms").font(.headline)
                            Picker("", selection: $system) {
                                Text("Semesters (Fall, Spring)").tag("semester")
                                Text("Quarters (Fall, Winter, Spring)").tag("quarter")
                            }.pickerStyle(.radioGroup).labelsHidden()
                            Toggle("I take summer classes", isOn: $summer)
                            HStack {
                                Text(termsSet.isEmpty ? (plugin.termSystem.isEmpty ? "Not set up yet." : "Set to \(plugin.termSystem)s\(plugin.summer ? " + summer" : "").") : termsSet)
                                    .font(.caption).foregroundColor(.secondary)
                                Spacer()
                                Button("Save and Make Term Folders") {
                                    store.act(["plugins", "setup", "studying", "--system", system] + (summer ? ["--summer"] : []))
                                    termsSet = "Saved. Term folders are in Classes."
                                }
                            }
                        }
                        .onAppear { if !plugin.termSystem.isEmpty { system = plugin.termSystem; summer = plugin.summer } }
                    }
                }
                if !mine.isEmpty { Text("Context").font(.headline).padding(.top, 4) }
                ForEach(mine) { e in
                    Card {
                        HStack(alignment: .top, spacing: 12) {
                            let (icon, color, label): (String, Color, String) = {
                                switch e.state {
                                case "learned": return ("checkmark.circle.fill", .green, "Learned")
                                case "stale", "ready": return ("arrow.triangle.2.circlepath.circle.fill", mainOrange, "Ready to learn")
                                case "context": return ("folder.fill", .accentColor, "\(e.files) file\(e.files == 1 ? "" : "s")")
                                default: return ("circle.dashed", .secondary, e.learn ? "Add examples" : "Add files")
                                }
                            }()
                            Image(systemName: icon).font(.title3).foregroundColor(color).frame(width: 24)
                            VStack(alignment: .leading, spacing: 3) {
                                HStack(spacing: 8) { Text(e.title).font(.headline); Text(label).font(.caption.weight(.semibold)).foregroundColor(color) }
                                Text(e.desc).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                            }
                            Spacer()
                            VStack(alignment: .trailing, spacing: 6) {
                                Button("Open Folder") { openExamples(e.path) }
                                if e.learn && (e.state == "ready" || e.state == "stale") { Button("Learn") { store.act(["learn", e.id]) } }
                                if e.notesAt != nil { Button("View Notes") { openExamples(e.path + "/NOTES.md") } }
                            }.controlSize(.small)
                        }
                    }
                }
            }
            .padding(18)
        }
        .background(Color(nsColor: .windowBackgroundColor))
    }
}

/// Plugins page (2026-12-03, t32): opens like Settings, a scrollable list grouped by section. Added plugins have an Open
/// button (each opens in its own window) and Remove in the ••• menu; ones not added yet have Add, which makes their folder
/// in the Context folder (2026-12-18). Known but not installed ones are listed greyed with the reason.
let pluginSections = [("general", "General"), ("professional", "Work"), ("studying", "Studying")]   // order set by the user 2026-12-03 (t36)

struct PluginsView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        VStack(spacing: 0) {
            Form {
                ForEach(pluginSections, id: \.0) { sec in
                    let rows = store.plugins.filter { $0.section == sec.0 }
                    if !rows.isEmpty {
                        Section(sec.1) {
                            ForEach(rows) { p in
                                HStack(alignment: .center, spacing: 12) {
                                    Image(systemName: p.icon).font(.title2).frame(width: 30)
                                        .foregroundColor(p.available && p.added ? .accentColor : .secondary)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(p.name).font(.headline).foregroundColor(p.available || !p.added ? .primary : .secondary)
                                        Text(p.about).font(.caption).foregroundColor(.secondary).lineLimit(2)
                                        if !p.uses.isEmpty {
                                            Text("Uses: " + p.uses.map(\.label).joined(separator: ", ")).font(.caption)
                                                .foregroundColor(p.uses.allSatisfy(\.connected) ? .secondary : .orange).lineLimit(2)
                                        }
                                    }
                                    Spacer(minLength: 8)
                                    if p.installed && !p.added {
                                        Button("Add") { change(["plugins", "add", p.id]) }.disabled(busy)
                                        if !p.sourceURL.isEmpty {
                                            Menu { uninstallItem(p) } label: { Image(systemName: "ellipsis") }
                                                .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("More").disabled(busy)
                                                .accessibilityLabel("More actions for \(p.name)")
                                        }
                                    } else if p.available {
                                        Button("Open") { dismiss(); DispatchQueue.main.async { openPlugin(p) } }
                                        Menu { Button("Remove") { change(["plugins", "remove", p.id]) }; uninstallItem(p) } label: { Image(systemName: "ellipsis") }
                                            .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("More").disabled(busy)
                                            .accessibilityLabel("More actions for \(p.name)")
                                    } else {
                                        Text(p.why.isEmpty ? "Not installed" : p.why).font(.caption).foregroundColor(.secondary)
                                            .multilineTextAlignment(.trailing).frame(maxWidth: 150, alignment: .trailing)
                                        if p.added {   // added but can't open (its app is missing): it can still be taken off the list
                                            Menu { Button("Remove") { change(["plugins", "remove", p.id]) }; uninstallItem(p) } label: { Image(systemName: "ellipsis") }
                                                .menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().help("More").disabled(busy)
                                                .accessibilityLabel("More actions for \(p.name)")
                                        }
                                    }
                                }
                                .padding(.vertical, 3)
                            }
                        }
                    }
                }
            }
            .formStyle(.grouped)
            HStack {   // 2026-12-18: install from a GitHub link; the user's MCP connectors (PluginInstall.swift)
                Button("Add from Link…") { linkSheet = true }.disabled(busy)
                Button("Connectors…") { connectorSheet = true }
                Spacer()
            }.padding(.horizontal, 16).padding(.top, 8).padding(.bottom, 6)
            HStack {
                Text(note.isEmpty ? "Adding a plugin puts its folder in the Context folder on your Desktop. Removing one keeps your files. To build a new one, ask \(store.snap.devName)." : note)
                    .font(.caption).foregroundColor(.secondary)
                Spacer(); Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }.padding([.horizontal, .bottom], 16)
        }
        .sheet(isPresented: $linkSheet) {
            PluginInstallView(finished: { text in
                note = text
                store.reloadPlugins { store.refresh() }
            })
        }
        .sheet(isPresented: $connectorSheet) { ConnectorsView().environmentObject(store) }
        .frame(width: 560, height: 600)
        .onAppear { store.reloadPlugins() }
    }

    @State private var busy = false
    @State private var note = ""
    @State private var linkSheet = false
    @State private var connectorSheet = false
    /// "Uninstall…" for a plugin installed from a link: asks, then `conductor plugins uninstall <id>` (folder to the Trash).
    @ViewBuilder private func uninstallItem(_ p: PluginInfo) -> some View {
        if !p.sourceURL.isEmpty { Button("Uninstall…") { if confirmUninstall(p) { change(["plugins", "uninstall", p.id]) } } }
    }
    /// Runs `conductor plugins add|remove|uninstall <id>` off the main thread (Store.changePlugins, which drops any
    /// older list still loading), shows its one-line answer once the new list is in.
    private func change(_ args: [String]) {
        busy = true
        store.changePlugins(args) { r in
            let text = (String(data: r.out, encoding: .utf8) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            busy = false; note = text.isEmpty ? r.err : text
        }
    }
}

/// One window per window plugin (AI Check, Recruiting), made on first open and kept, so its state survives closing it.
final class PluginWindows: NSObject, NSWindowDelegate {
    static let shared = PluginWindows()
    var store: Store?   // set at launch; AI Check needs it for its Deeper look Worker
    private var windows: [String: NSWindow] = [:]
    private let titles = ["ai-check": "AI Check", "recruiting": "Recruiting"]
    func show(_ view: String) {
        guard let title = titles[view] else { return }
        let w = windows[view] ?? {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 960, height: 760),
                             styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            w.title = title
            if view == "recruiting" { w.contentView = NSHostingView(rootView: RecruitingView()) }
            else { w.contentView = NSHostingView(rootView: ScrollView { VStack(alignment: .leading, spacing: 16) { AICheckView() }.padding(18) }
                    .background(Color(nsColor: .windowBackgroundColor)).environmentObject(store ?? Store())) }
            w.isReleasedWhenClosed = false
            w.delegate = self
            let name = "Plugin-" + view
            w.setFrameAutosaveName(name)
            if !w.setFrameUsingName(name) { w.center() }
            windows[view] = w
            return w
        }()
        if view == "recruiting" { RecruitingModel.shared.reload() }
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }
    func showWork(_ p: PluginInfo) {
        let key = "work-" + p.id
        let w = windows[key] ?? {
            let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 640, height: 640),
                             styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
            w.title = p.name
            w.contentView = NSHostingView(rootView: WorkPluginView(plugin: p).environmentObject(store ?? Store()))
            w.isReleasedWhenClosed = false
            w.delegate = self
            let name = "Plugin-" + key
            w.setFrameAutosaveName(name)
            if !w.setFrameUsingName(name) { w.center() }
            windows[key] = w
            return w
        }()
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }
    // Recruiting re-reads its files when its window comes back to the front (the view itself stays static).
    func windowDidBecomeKey(_ n: Notification) {
        guard (n.object as? NSWindow) === windows["recruiting"] else { return }
        if let t = RecruitingModel.shared.loadedAt, Date().timeIntervalSince(t) > 20 { RecruitingModel.shared.reload() }
    }
}
