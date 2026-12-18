// The Recruiting plugin window: technical prep card and the pipeline.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: Recruiting plugin: the pipeline from Applications.md + Networking/Outreach Log.md, in the dashboard's style.
// Static on purpose (the user, 2026-12-03): every section shown, nothing to expand. Read-only.

struct RecPerson: Identifiable { let id = UUID(); let name, role, status, lastEmailed: String; let warm, replied: Bool
    init(_ j: J) { name = j.s("name"); role = j.s("role"); status = j.s("status"); lastEmailed = j.s("last_emailed")
        warm = (j["warm"] as? Bool) ?? false; replied = (j["replied"] as? Bool) ?? false }
}
struct RecLink: Identifiable { let id = UUID(); let label: String; let url: URL }
struct RecCard: Identifiable {
    let id = UUID(); let firm, program, status, dates, notes: String; let links: [RecLink]; let contacts: [RecPerson]; let warm: Bool
    init(_ j: J) {
        firm = j.s("firm"); program = j.s("program"); status = j.s("status"); dates = j.s("dates"); notes = j.s("notes")
        links = ((j["links"] as? [J]) ?? []).compactMap { l in URL(string: l.s("url")).map { RecLink(label: l.s("label"), url: $0) } }
        contacts = ((j["contacts"] as? [J]) ?? []).map(RecPerson.init); warm = (j["warm"] as? Bool) ?? false
    }
}
struct RecAttn: Identifiable { let id = UUID(); let tag, title, detail, notes: String }
struct RecGroup: Identifiable { let id = UUID(); let name, status: String; let rows: [RecCard] }
struct RecMonth: Identifiable { let id = UUID(); let month: String; let firms: [RecCard] }
struct RecData {
    var ok = false, error = ""
    var stats: [(String, Int)] = []
    var attention: [RecAttn] = []
    var noDates = 0; var synced = ""
    var summerLabel = "", coopLabel = ""; var summerCount = 0
    var groups: [RecGroup] = []; var notOpen: [RecMonth] = []; var coop: [RecCard] = []
    var updated: Double = 0
    var track = "", folder = ""; var tracks: [String] = []; var setup = false   // technical prep (2026-12-18)
    init() {}
    init(_ j: J) {
        ok = (j["ok"] as? Bool) ?? false; error = j.s("error")
        track = j.s("track"); folder = j.s("folder"); setup = (j["setup"] as? Bool) ?? false
        tracks = (j["tracks"] as? [String]) ?? []
        stats = ((j["stats"] as? [[Any]]) ?? []).compactMap { a in a.count == 2 ? ((a[0] as? String) ?? "", (a[1] as? Int) ?? 0) : nil }
        attention = ((j["attention"] as? [J]) ?? []).map { RecAttn(tag: $0.s("tag"), title: $0.s("title"), detail: $0.s("detail"), notes: $0.s("notes")) }
        noDates = j.i("no_dates") ?? 0; synced = j.s("outlook_synced")
        summerLabel = j.s("summer_label"); coopLabel = j.s("coop_label"); summerCount = j.i("summer_count") ?? 0
        groups = ((j["groups"] as? [J]) ?? []).map { g in RecGroup(name: g.s("name"), status: g.s("status"), rows: ((g["rows"] as? [J]) ?? []).map(RecCard.init)) }
        notOpen = ((j["not_open"] as? [J]) ?? []).map { m in RecMonth(month: m.s("month"), firms: ((m["firms"] as? [J]) ?? []).map(RecCard.init)) }
        coop = ((j["coop"] as? [J]) ?? []).map(RecCard.init); updated = j.d("updated") ?? 0
    }
}

final class RecruitingModel: ObservableObject {
    static let shared = RecruitingModel()
    @Published var data = RecData()
    @Published var loading = false
    @Published var loadedAt: Date?
    func reload() {
        loading = true
        DispatchQueue.global(qos: .userInitiated).async {
            let j = (try? JSONSerialization.jsonObject(with: runCLI(["plugins", "--data", "recruiting"]))) as? J
            var d = j.map(RecData.init) ?? RecData()
            if j == nil { d.error = "Couldn't read the recruiting files." }
            DispatchQueue.main.async { self.data = d; self.loading = false; self.loadedAt = Date() }
        }
    }
    /// Runs a conductor command (setup, drill) off the main thread, then reloads.
    func run(_ args: [String]) {
        DispatchQueue.global(qos: .userInitiated).async { runCLI(args); DispatchQueue.main.async { self.reload() } }
    }
}

/// Technical prep (2026-12-18): what you're recruiting for decides the technicals. A new user picks a track (and a
/// folder) here first; after that it shows the track with Change, and starts a drill (`conductor drill [area]`).
struct TechPrepCard: View {
    @ObservedObject var m = RecruitingModel.shared
    @State private var editing = false
    @State private var pick = ""
    @State private var custom = ""
    @State private var folder = ""
    @State private var area = ""
    var body: some View {
        let d = m.data
        Card {
            VStack(alignment: .leading, spacing: 8) {
                if d.setup || d.track.isEmpty || editing {
                    Text(d.track.isEmpty ? "What are you recruiting for?" : "Change what you're recruiting for").font(.headline)
                    Text("Technical questions differ by job, so drills are tailored to this. Your folder's question banks (guides, PDFs) go in Technical Prep Items.")
                        .font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                    Picker("", selection: $pick) {
                        ForEach(d.tracks, id: \.self) { Text($0).tag($0) }
                        Text("Something else").tag("")
                    }.labelsHidden().frame(maxWidth: 320)
                    if pick.isEmpty { TextField("e.g. Restructuring", text: $custom).textFieldStyle(.roundedBorder).frame(maxWidth: 320) }
                    if d.setup { TextField("Recruiting folder", text: $folder).textFieldStyle(.roundedBorder).frame(maxWidth: 420) }
                    HStack {
                        if editing { Button("Cancel") { editing = false } }
                        Button("Save") {
                            let t = (pick.isEmpty ? custom : pick).trimmingCharacters(in: .whitespacesAndNewlines)
                            let f = folder.trimmingCharacters(in: .whitespacesAndNewlines)
                            m.run(["plugins", "setup", "recruiting", "--track", t] + (d.setup && !f.isEmpty ? ["--folder", f] : []))
                            editing = false
                        }
                        .buttonStyle(.borderedProminent).tint(mainOrange)
                        .disabled((pick.isEmpty ? custom : pick).trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    }
                } else {
                    HStack(alignment: .firstTextBaseline) {
                        Text("Technical prep").font(.headline)
                        Text(d.track).font(.callout).foregroundColor(.secondary)
                        Button("Change") { pick = d.tracks.contains(d.track) ? d.track : ""; custom = d.tracks.contains(d.track) ? "" : d.track; editing = true }
                            .buttonStyle(.link).font(.caption)
                        Spacer()
                    }
                    HStack {
                        TextField("Area (optional), e.g. DCF", text: $area).textFieldStyle(.roundedBorder).frame(maxWidth: 260)
                        Button("Start a Drill") { m.run(["drill"] + (area.isEmpty ? [] : [area])); area = "" }
                            .buttonStyle(.borderedProminent).tint(mainOrange)
                    }
                    Text("Opens a socratic-tutor session in your recruiting folder; levels save to Technical Prep Items/Technical Prep.md.")
                        .font(.caption).foregroundColor(.secondary)
                }
            }
            .onAppear { if pick.isEmpty && custom.isEmpty { pick = d.tracks.first ?? "" }; if folder.isEmpty { folder = d.folder.replacingOccurrences(of: NSHomeDirectory(), with: "~") } }
        }
    }
}

/// Status colors: the same meaning as Recruiting.app (teal open, blue applied, amber interviewing, purple superday,
/// green offer, red rejected, gray not open), using its dark-mode values in dark mode and light values otherwise.
func recColor(_ status: String) -> Color {
    let pair: (String, String) = {
        switch status {
        case "Open": return ("#0E8A7E", "#4EC9B0")
        case "Applied": return ("#005FB8", "#4DAAFC")
        case "Interviewing", "Follow up": return ("#B26B00", "#D7A24A")
        case "Superday": return ("#8A4FD6", "#B48EF0")
        case "Offer", "Call": return ("#2E8B3D", "#6CC070")
        case "Rejected": return ("#A1260D", "#F07A6A")
        case "Apply": return ("#0E8A7E", "#4EC9B0")
        default: return ("#8A8A8A", "#8B8B8B")
        }
    }()
    return Color(nsColor: NSColor(name: nil) { ap in
        nsColor(hex: ap.bestMatch(from: [.darkAqua, .aqua]) == .darkAqua ? pair.1 : pair.0)
    })
}

func inlineMD(_ s: String) -> AttributedString {
    (try? AttributedString(markdown: s, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(s)
}

struct RecSectionHeader: View {
    let title: String; let count: String
    var body: some View {
        HStack(alignment: .firstTextBaseline) {
            Text(title).font(.title3.weight(.semibold))
            Text(count).font(.callout).foregroundColor(.secondary)
        }.padding(.top, 4)
    }
}

struct RecFirmCard: View {
    let c: RecCard; var showStatus = false
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 5) {
                Text(c.firm).font(.headline).lineLimit(1)
                HStack(spacing: 6) {
                    if showStatus { Circle().fill(recColor(c.status)).frame(width: 7, height: 7); Text(c.status) }
                    Text(showStatus ? "· \(c.program)" : c.program).lineLimit(1)
                }.font(.caption).foregroundColor(.secondary)
                if !c.dates.isEmpty { Text(c.dates).font(.caption.monospacedDigit()) }
                if !c.contacts.isEmpty {
                    HStack(spacing: 4) {
                        Image(systemName: "person.fill").font(.caption2)
                        Text("\(c.contacts.count) contact\(c.contacts.count > 1 ? "s" : ""): \(c.contacts.map { String($0.name.split(separator: " ").first ?? "") }.joined(separator: ", "))")
                    }.font(.caption).foregroundColor(.secondary)
                    .help(c.contacts.map { "\($0.name)\($0.role.isEmpty ? "" : ", \($0.role)") · \($0.status)\($0.lastEmailed.isEmpty ? "" : " · last emailed \($0.lastEmailed)")" }.joined(separator: "\n"))
                }
                if !c.notes.isEmpty { Text(inlineMD(c.notes)).font(.caption).foregroundColor(.secondary).lineLimit(3).help(c.notes) }
                if !c.links.isEmpty {
                    HStack(spacing: 12) { ForEach(c.links) { l in Link(l.label, destination: l.url).font(.caption) } }
                }
            }
        }
    }
}

struct RecChip: View {
    let c: RecCard
    var body: some View {
        let border = c.warm ? recColor("Offer") : !c.contacts.isEmpty ? recColor("Open") : Color.primary.opacity(0.12)
        let tip = ([c.notes] + c.contacts.map { "\($0.name) (\($0.status))" } + c.links.map { "\($0.label): \($0.url.absoluteString)" })
            .filter { !$0.isEmpty }.joined(separator: "\n")
        Text(c.program == "Equity Research" || c.program.isEmpty ? c.firm : "\(c.firm) · \(c.program)")
            .font(.caption).lineLimit(1)
            .padding(.horizontal, 9).padding(.vertical, 5)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 7).fill(Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 7).stroke(border, lineWidth: c.warm || !c.contacts.isEmpty ? 1.5 : 1))
            .help(tip)
    }
}

struct RecruitingView: View {
    var body: some View {
        ScrollView { RecruitingContent().padding(18) }.background(Color(nsColor: .windowBackgroundColor))
    }
}

struct RecruitingContent: View {
    @ObservedObject var m = RecruitingModel.shared
    let cardCols = [GridItem(.adaptive(minimum: 250), spacing: 12, alignment: .top)]
    var body: some View {
        let d = m.data
            VStack(alignment: .leading, spacing: 14) {
                HStack(alignment: .firstTextBaseline) {
                    Text("Recruiting").font(.title2.weight(.semibold))
                    Spacer()
                    if let t = m.loadedAt { Text("Read \(clock.string(from: t))").font(.caption).foregroundColor(.secondary) }
                    Button { m.reload() } label: { Label("Refresh", systemImage: "arrow.clockwise") }.disabled(m.loading)
                }
                Text("From Applications.md and Networking/Outreach Log.md. Read-only: tell Claude what changed and it updates the files.\(d.synced.isEmpty ? "" : " Outlook last synced: \(d.synced).")")
                    .font(.caption).foregroundColor(.secondary)
                if m.loadedAt != nil { TechPrepCard() }
                if d.setup {
                    EmptyView()
                } else if !d.ok {
                    Card { Text(m.loading && m.loadedAt == nil ? "Loading…" : (d.error.isEmpty ? "Nothing to show yet." : d.error)).foregroundColor(.secondary) }
                } else {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: 4), spacing: 12) {
                        ForEach(d.stats, id: \.0) { s in
                            Card {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(s.0).font(.caption).foregroundColor(.secondary)
                                    Text("\(s.1)").font(.title2.weight(.semibold).monospacedDigit())
                                }
                            }
                        }
                    }
                    RecSectionHeader(title: "Needs attention", count: "\(d.attention.count)")
                    Card {
                        VStack(alignment: .leading, spacing: 8) {
                            if d.attention.isEmpty { Text("Nothing due.").foregroundColor(.secondary) }
                            ForEach(d.attention) { a in
                                HStack(alignment: .firstTextBaseline, spacing: 10) {
                                    Text(a.tag).font(.caption2.weight(.semibold)).foregroundColor(recColor(a.tag))
                                        .padding(.horizontal, 7).padding(.vertical, 2)
                                        .background(Capsule().fill(recColor(a.tag).opacity(0.15)))
                                        .frame(width: 78, alignment: .leading)
                                    Text(a.title).font(.callout.weight(.semibold))
                                    Text(a.detail).font(.callout).foregroundColor(.secondary)
                                    if !a.notes.isEmpty { Text(inlineMD(a.notes)).font(.caption).foregroundColor(.secondary).lineLimit(1).help(a.notes) }
                                    Spacer(minLength: 0)
                                }
                            }
                        }
                    }
                    if d.noDates > 0 {
                        Text("\(d.noDates) outreach contacts have no email dates yet, so follow-ups can't be timed until the first Outlook scan.")
                            .font(.caption).foregroundColor(.secondary)
                    }
                    RecSectionHeader(title: d.summerLabel, count: "\(d.summerCount) firms")
                    ForEach(d.groups) { g in
                        HStack(spacing: 7) {
                            Circle().fill(recColor(g.status)).frame(width: 8, height: 8)
                            Text(g.name).font(.headline)
                            Text("\(g.rows.count)").font(.callout).foregroundColor(.secondary)
                        }
                        if !g.rows.isEmpty {
                            LazyVGrid(columns: cardCols, alignment: .leading, spacing: 12) { ForEach(g.rows) { RecFirmCard(c: $0) } }
                        }
                    }
                    if !d.notOpen.isEmpty {
                        HStack(spacing: 7) {
                            Circle().fill(recColor("Not open")).frame(width: 8, height: 8)
                            Text("Not open yet").font(.headline)
                            Text("\(d.notOpen.reduce(0) { $0 + $1.firms.count })").font(.callout).foregroundColor(.secondary)
                            Spacer()
                            HStack(spacing: 14) {
                                HStack(spacing: 5) { RoundedRectangle(cornerRadius: 3).stroke(recColor("Offer"), lineWidth: 1.5).frame(width: 12, height: 10); Text("Someone there replied") }
                                HStack(spacing: 5) { RoundedRectangle(cornerRadius: 3).stroke(recColor("Open"), lineWidth: 1.5).frame(width: 12, height: 10); Text("Emailed, no reply yet") }
                                Text("Hover a firm for notes")
                            }.font(.caption).foregroundColor(.secondary)
                        }
                        Card {
                            VStack(alignment: .leading, spacing: 10) {
                                ForEach(d.notOpen) { mo in
                                    HStack(alignment: .top, spacing: 12) {
                                        Text(mo.month).font(.callout.weight(.semibold)).frame(width: 40, alignment: .leading).padding(.top, 4)
                                        LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: 8)], alignment: .leading, spacing: 8) {
                                            ForEach(mo.firms) { RecChip(c: $0) }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if !d.coop.isEmpty {
                        RecSectionHeader(title: d.coopLabel, count: "\(d.coop.count)")
                        LazyVGrid(columns: cardCols, alignment: .leading, spacing: 12) { ForEach(d.coop) { RecFirmCard(c: $0, showStatus: true) } }
                    }
                }
            }
    }
}
