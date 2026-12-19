// The dashboard window: tab bar and the tab container.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

let tabOrder = [0, 1, 2, 3]   // AI Check (tag 5) moved to the Plugins menu on 2026-12-03; the Orchestrator tab (4) went 2026-12-18
let tabNames = [0: "Agents", 1: "Usage", 2: "Context", 3: "History"]   // tab 0 was "Controllers" until 2026-12-05

/// The tab bar (2026-12-03, t31). Replaces a segmented Picker: on a real click, AppKit's NSSegmentedControl re-sized its
/// segments and briefly stretched from 500 to ~650 pt (over the Plugins button) before SwiftUI's fixed width caught up,
/// which was the "stretches out and snaps back" glitch. Plain SwiftUI buttons at a fixed width can't do that.
struct TabBar: View {
    @EnvironmentObject var store: Store
    static var frames: [Int: CGRect] = [:]   // each segment's frame in window coordinates (top-left origin), for tests
    var body: some View {
        HStack(spacing: 2) {
            ForEach(tabOrder, id: \.self) { t in
                let sel = store.tab == t
                Button { store.tab = t } label: {
                    // one font weight for every state, so selecting a tab never changes any segment's width
                    Text(tabNames[t] ?? "")
                        .font(.system(size: 13, weight: .medium)).lineLimit(1).fixedSize()
                        .foregroundColor(sel ? .white : .primary)
                        .padding(.horizontal, 14).padding(.vertical, 4)
                        .background(RoundedRectangle(cornerRadius: 6).fill(sel ? Color.accentColor : Color.clear))
                        .contentShape(Rectangle())
                        .background(GeometryReader { g in Color.clear.onAppear { TabBar.frames[t] = g.frame(in: .global) }
                            .onChange(of: g.frame(in: .global)) { TabBar.frames[t] = $0 } })
                }
                .buttonStyle(.plain)
            }
        }
        .padding(2)
        .background(RoundedRectangle(cornerRadius: 8).fill(Color.primary.opacity(0.08)))
        .fixedSize()
        .transaction { $0.animation = nil }
    }
}

struct DashboardView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        VStack(spacing: 0) {
        if !store.cliError.isEmpty {
            Text("The dashboard can't read Conductor's status (\(toolFolder)/bin/conductor): \(store.cliError)")
                .font(.caption).foregroundColor(.white).lineLimit(2).padding(8)
                .frame(maxWidth: .infinity, alignment: .leading).background(Color.red.opacity(0.85))
        }
        TabBar().frame(maxWidth: .infinity)
            .overlay(alignment: .leading) {   // far left (the user, 2026-12-03); opens the Plugins page (t32)
                Button { store.sheet = .plugins } label: { Label("Plugins", systemImage: "puzzlepiece.extension") }
                    .buttonStyle(.borderless).font(.title3).help("Plugins: each opens in its own window")
            }
            .overlay(alignment: .trailing) {
                HStack(spacing: 10) {
                    Button { store.sheet = .quickStart } label: { Image(systemName: "questionmark.circle") }.help("Quick Start").accessibilityLabel("Quick Start")
                    Button { store.sheet = .settings } label: { Image(systemName: "gearshape") }.help("Settings").accessibilityLabel("Settings")
                }
                .buttonStyle(.borderless).font(.title3).foregroundColor(.secondary)
            }
            .padding(.horizontal, 18).padding(.top, 14)
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if store.tab == 1 { UsageView() } else if store.tab == 2 { StyleView() } else if store.tab == 3 { HistoryView() } else {
                AgentsView()
                }
            }
            .padding(18)
        }
        // Tab switch glitch fix (2026-12-03, t31): each tab gets a fresh scroll view, and the switch is never animated, so the
        // old tab's layout can't morph into the new one (some tabs' content wants 1000-2000 pt widths mid-change).
        .id(store.tab)
        .transaction { $0.animation = nil; $0.disablesAnimations = true }
        .sheet(isPresented: Binding(get: { !store.pendingDrop.isEmpty || store.composing }, set: { if !$0 { store.pendingDrop = []; store.composing = false } })) {
            DropSheet().environmentObject(store)
        }
        }
        .sheet(item: $store.sheet) { kind in
            switch kind {
            case .settings: SettingsView().environmentObject(store)
            case .plugins: PluginsView().environmentObject(store)
            case .quickStart: QuickStartView(first: false).environmentObject(store)
            case .welcome: WelcomeView().environmentObject(store)   // first-run setup (2026-12-18; was Quick Start)
            case .changes(let wid, let role): WorkerChangesView(wid: wid, role: role).environmentObject(store)   // here, not under the tab's .id
            }
        }

        .frame(minWidth: 780, minHeight: 560)
        .background(Color(nsColor: .windowBackgroundColor))
    }
}
