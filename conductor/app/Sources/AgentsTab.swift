// The Agents tab: drop zone, capacity, Bob's and Steve's rows, Workers, Inbox, activity, locks.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

/// Top row: Worker slots (forest green = on, gray = free), the budget, and the Clear / Open buttons.
struct CapacityRow: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        let on = s.liveWorkers.count
        Card {
            HStack(alignment: .center, spacing: 22) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("Active Workers \(on)/\(s.maxWorkers)").font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    HStack(spacing: 8) {
                        ForEach(0..<s.maxWorkers, id: \.self) { i in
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
                    if s.workers.contains(where: { !$0.live }) {
                        Button("Clear finished") { store.act(["clear"]) }.controlSize(.small)
                    }
                }
            }
        }
    }
}

/// One row each for the main agent (Bob), Steve and the Inbox, styled like the top bar: the lead's robot, then its own
/// Workers as robots (forest green = on), labelled, with a compact line per Worker underneath for Stop / Report.
struct AgentRow: View {
    @EnvironmentObject var store: Store
    let c: Session?           // nil = Inbox (learn runs, Workers started outside a session), or Bob / Steve when closed
    let workers: [Worker]
    var main = false          // Bob's row: orange robot, opens with `conductor start`
    var dev = false           // Steve's row (2026-12-05): blue robot, opens with `conductor dev`
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 12) {
                HStack(alignment: .center, spacing: 16) {
                    // the lead
                    HStack(spacing: 10) {
                        if let c = c {
                            ClawdView(color: dev ? devBlue : mainOrange, px: 3.4, frame: (c.status == "working" && store.tick) ? 1 : 0)
                        } else if dev {
                            ClawdView(color: store.snap.devStarting ? devBlue : idleGray, px: 3.4)
                        } else if main {
                            ClawdView(color: idleGray, px: 3.4)
                        } else {
                            Image(systemName: "tray.and.arrow.down.fill").font(.title2).foregroundColor(.secondary).frame(width: 61)
                        }
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(spacing: 6) {
                                if let c = c {   // the name opens its Terminal too (t47), same path as the status tag
                                    Button { store.act(["focus", c.id]) } label: { Text(c.name).font(.headline) }.buttonStyle(.plain)
                                        .help("Open its Terminal")
                                        .onHover { inside in if inside { NSCursor.pointingHand.push() } else { NSCursor.pop() } }
                                } else {
                                    Text(main ? store.snap.mainName : dev ? store.snap.devName : "Inbox").font(.headline)
                                }
                                if let c = c { StatusPill(status: c.status, tapAll: true) { store.act(["focus", c.id]) } }
                                if dev && c == nil {
                                    if store.snap.devStarting { StatusPill(status: "starting") }   // Terminal opening, session not up yet
                                    else {   // a "Closed" tag, then a real button: a bare "Open" read like a status (2026-12-05)
                                        StatusPill(status: "closed")
                                        Button("Open \(store.snap.devName)") { store.act(["dev"]) }
                                            .buttonStyle(.borderedProminent).controlSize(.small).tint(devBlue)
                                            .help("Open \(store.snap.devName) in Terminal")
                                    }
                                }
                                if main && c == nil {
                                    StatusPill(status: "closed")
                                    Button("Open \(store.snap.mainName)") { store.act(["start"]) }
                                        .buttonStyle(.borderedProminent).controlSize(.small).tint(mainOrange)
                                        .help("Open \(store.snap.mainName) in Terminal")
                                }
                            }
                            if let c = c {
                                Text(c.say.isEmpty ? c.activity : c.say).font(.callout).lineLimit(2)
                                HStack(spacing: 2) {
                                    if main || dev { ModelMenu(which: main ? "main" : "dev", live: c.model) }
                                    Text(((main || dev) ? "· " : "\(c.model) · ") + c.cwd + (c.share.map { " · " + String(format: "%.0f", $0) + "% of session" } ?? ""))
                                        .font(.caption).foregroundColor(.secondary).lineLimit(1)
                                        .help("Share of the current 5-hour session used by \(c.name) and its Workers")
                                }
                            } else if dev {
                                Text(store.snap.devStarting ? "Opening his Terminal…" : "Developer: edits this app, fixes bugs and restructures the core code").font(.callout).lineLimit(2)
                                HStack(spacing: 2) {
                                    ModelMenu(which: "dev", live: nil)
                                    Text("· ~/Conductor · shares the Worker pool").font(.caption).foregroundColor(.secondary).lineLimit(1)
                                }
                            } else if main {
                                Text("Lead agent: plans your jobs and hands pieces to Workers").font(.callout).lineLimit(2)
                                HStack(spacing: 2) {
                                    ModelMenu(which: "main", live: nil)
                                    Text("· type claude, or click Open").font(.caption).foregroundColor(.secondary).lineLimit(1)
                                }
                            } else {
                                Text("Style learning and Workers started outside a session").font(.caption).foregroundColor(.secondary)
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

struct BudgetView: View {
    let b: Budget; let live: Int
    var body: some View {
        let tint: Color = b.mode == "burn" ? mainOrange : b.mode == "conserve" ? .red : .blue
        VStack(alignment: .trailing, spacing: 4) {
            HStack(spacing: 6) {
                Text(b.mode.uppercased()).font(.caption.weight(.heavy)).foregroundColor(tint)
                Text("Active Workers \(live)/\(b.cap)").font(.caption).foregroundColor(.secondary)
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

/// File Drop tab: files on the left, what they're for on the right.
/// "Example" copies them into a style topic and learns it; "Task" hands them to the main agent.
struct FileDropView: View {
    @EnvironmentObject var store: Store
    let mode: String            // "task" (File Drop tab) or "example" (Style tab)
    @State private var hovering = false
    @State private var note = ""
    @State private var sent = ""
    @State private var files: [URL] = []
    @State private var unclear = false
    @State private var sections: [(name: String, title: String)] = []
    @State private var pickedSection = ""
    @State private var creatingNew = false
    @State private var newName = ""
    /// The File Drop tab shares its list with Dock drops; the Style tab keeps its own.
    private var list: [URL] {
        get { files }
        nonmutating set { files = newValue }
    }
    var body: some View {
        let topics = store.snap.examples
        HStack(alignment: .top, spacing: 16) {
            // left: the drop area
            VStack(spacing: 10) {
                if list.isEmpty {
                    Spacer()
                    Image(systemName: "tray.and.arrow.down").font(.system(size: 34)).foregroundColor(hovering ? mainOrange : .secondary)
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
            .background(RoundedRectangle(cornerRadius: 12).fill(hovering ? mainOrange.opacity(0.08) : Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
                .foregroundColor(hovering ? mainOrange : .secondary.opacity(0.5)))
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
                Text(mode == "example" ? "What is this an example of?" : "What should \(store.snap.mainName) do?").font(.headline)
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
                    Menu("Sections") {
                        ForEach(topics) { t in let label = t.id.replacingOccurrences(of: "-", with: " ").split(separator: " ").map { $0.prefix(1).uppercased() + $0.dropFirst() }.joined(separator: " "); Button(label) { note = label } }
                    }
                    .menuStyle(.borderlessButton).fixedSize().font(.caption)
                }
                HStack {
                    if !sent.isEmpty { Text(sent).font(.caption).foregroundColor(.secondary).lineLimit(2) }
                    Spacer()
                    Button("Clear") { list = []; note = ""; sent = "" }.disabled(list.isEmpty && note.isEmpty)
                    Button(mode == "example" ? "Add Examples" : "Send to \(store.snap.mainName)") {
                        let n = list.count
                        if mode == "example" {
                            let r = store.checkTeach(note: note)
                            if let m = r?.match { store.teach(list, note: note, into: m); sent = "Added \(n) example\(n == 1 ? "" : "s") to \(m). Learning now. Its notes appear below." }
                            else if let r = r {
                                sections = r.sections; pickedSection = r.candidates.first ?? r.sections.first?.name ?? ""
                                creatingNew = r.sections.isEmpty; newName = r.suggested; unclear = true
                                return
                            } else { sent = "Couldn't check the sections. Try again." ; return }
                        }
                        else { store.drop(list, note: note); sent = "Sent \(n) file\(n == 1 ? "" : "s") to \(store.snap.mainName)." }
                        list = []; note = ""
                    }
                    .buttonStyle(.borderedProminent).tint(mainOrange)
                    .disabled(list.isEmpty || (mode == "example" && note.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty))
                }
            }
            .frame(width: 360)
        }
        .sheet(isPresented: $unclear) { unclearSheet }
    }

    /// Shown when the description doesn't clearly match a section: pick one, or name a new one.
    var unclearSheet: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("That description wasn't clear").font(.headline)
            Text("\"\(note)\" doesn't clearly match a section. Where should these examples go?").font(.callout).foregroundColor(.secondary)
            Picker("", selection: $creatingNew) {
                Text("Existing section").tag(false)
                Text("New section").tag(true)
            }.pickerStyle(.segmented).labelsHidden()
            if creatingNew {
                TextField("New section name", text: $newName).textFieldStyle(.roundedBorder)
            } else {
                Picker("Section", selection: $pickedSection) {
                    ForEach(sections, id: \.name) { Text($0.title == $0.name ? $0.name : "\($0.title) (\($0.name))").tag($0.name) }
                }
            }
            HStack {
                Spacer()
                Button("Cancel") { unclear = false }
                Button("Add Examples") {
                    let n = list.count
                    if creatingNew { store.teach(list, note: note, newSection: newName.trimmingCharacters(in: .whitespaces)) }
                    else { store.teach(list, note: note, into: pickedSection) }
                    sent = "Added \(n) example\(n == 1 ? "" : "s"). Learning now. Its notes appear below."
                    list = []; note = ""; unclear = false
                }
                .buttonStyle(.borderedProminent).tint(mainOrange)
                .disabled(creatingNew ? newName.trimmingCharacters(in: .whitespaces).isEmpty : pickedSection.isEmpty)
            }
        }
        .padding(20).frame(width: 400)
    }
}

/// Dashboard drop strip: drop files, then say what you want done in the sheet. It goes straight to the main agent.
struct DropZone: View {
    @EnvironmentObject var store: Store
    @State private var hovering = false
    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "tray.and.arrow.down").font(.title3).foregroundColor(mainOrange)
            Text("Drop files here for \(store.snap.mainName)").font(.callout.weight(.semibold))
            Spacer()
            Button("Type a task…") { store.composing = true }.controlSize(.small)
        }
        .padding(14)
        .background(RoundedRectangle(cornerRadius: 12).fill(hovering ? mainOrange.opacity(0.08) : Color.clear))
        .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
            .foregroundColor(hovering ? mainOrange : .secondary.opacity(0.5)))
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
            Text(store.pendingDrop.isEmpty ? "What's the task?" : "What do you want done?").font(.headline)
            VStack(alignment: .leading, spacing: 4) {
                ForEach(store.pendingDrop, id: \.self) { u in Label(u.lastPathComponent, systemImage: "doc").font(.callout).lineLimit(1) }
            }
            TextField(store.pendingDrop.isEmpty ? "e.g. summarize this week's notes" : "e.g. proofread and fix the formatting (optional)", text: $note, axis: .vertical)
                .textFieldStyle(.roundedBorder).lineLimit(2...5)
            Text(store.snap.main == nil ? "\(store.snap.mainName) isn't open, so this opens them with the task." : "\(store.snap.mainName) gets it at his next step.")
                .font(.caption).foregroundColor(.secondary)
            HStack {
                Spacer()
                Button("Cancel") { store.pendingDrop = []; store.composing = false }.keyboardShortcut(.cancelAction)
                Button("Send") { store.drop(store.pendingDrop, note: note); store.pendingDrop = []; store.composing = false }
                    .keyboardShortcut(.defaultAction).buttonStyle(.borderedProminent).tint(mainOrange)
                    .disabled(store.pendingDrop.isEmpty && note.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
        }
        .padding(20).frame(width: 460)
    }
}

/// The Agents tab (tab 0): the drop strip, Worker slots, Bob's row, Steve's row, the Inbox, your other sessions,
/// the Activity feed and file locks.
struct AgentsView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        VStack(alignment: .leading, spacing: 16) {
            DropZone()   // moved here from the Orchestrator tab (2026-12-18): drops go straight to the main agent
            CapacityRow()
            AgentRow(c: s.main, workers: s.workers.filter { $0.parent == s.main?.id }, main: true)
            AgentRow(c: s.dev, workers: s.workers.filter { $0.parent == s.dev?.id }, dev: true)   // Steve (2026-12-05)
            let ids = Set([s.main?.id, s.dev?.id].compactMap { $0 })
            let inbox = s.workers.filter { !ids.contains($0.parent) }
            if !inbox.isEmpty { AgentRow(c: nil, workers: inbox) }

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
                            let legend: [(String, String)] = [(s.mainName, s.settings.colors["main"] ?? "#D97757"), (s.devName, s.settings.colors["dev"] ?? "#00A2FF"), ("Your sessions", "#9AA0A6")] + s.roles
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
}
