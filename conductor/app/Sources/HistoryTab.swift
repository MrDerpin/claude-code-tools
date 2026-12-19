// The History tab: past prompts and their outcomes.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: History tab
struct HistoryRow: Identifiable {
    struct Step: Identifiable { let id: Int; let t: Double; let text: String }
    struct Job: Identifiable { let id: String; let role, model, status, summary, report: String; let inProgress: Bool }
    let id, owner, prompt, promptFull, outcome, outcomeFull: String
    let created: Double
    let inProgress: Bool
    let events: [Step]
    let workers: [Job]
    init(_ j: J) {
        id = j.s("id"); owner = j.s("owner"); prompt = j.s("prompt"); promptFull = j.s("prompt_full")
        outcome = j.s("outcome"); outcomeFull = j.s("outcome_full"); created = j.d("created") ?? 0
        events = ((j["events"] as? [J]) ?? []).enumerated().map { Step(id: $0.offset, t: $0.element.d("t") ?? 0, text: $0.element.s("text")) }
        workers = ((j["workers"] as? [J]) ?? []).map { Job(id: $0.s("id"), role: $0.s("role"), model: $0.s("model"), status: $0.s("status"),
                                                           summary: $0.s("summary"), report: $0.s("report"), inProgress: $0.b("in_progress")) }
        inProgress = j.b("in_progress")
    }
    var date: Date { Date(timeIntervalSince1970: created) }
}

struct HistoryView: View {
    @EnvironmentObject var store: Store
    @State private var query = ""
    @State private var day = Date()
    static var debugOpen: Set<String> = []   // --render-history --open-first
    @State private var open: Set<String> = HistoryView.debugOpen
    private static let dayKey: DateFormatter = { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; return f }()
    private static let dayTitle: DateFormatter = { let f = DateFormatter(); f.dateFormat = "EEEE, MMM d"; return f }()
    private static let stamp: DateFormatter = { let f = DateFormatter(); f.dateFormat = "MMM d · h:mm a"; return f }()
    private static let clock: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h:mm a"; return f }()

    private var rows: [HistoryRow] {
        let q = query.trimmingCharacters(in: .whitespaces).lowercased()
        guard !q.isEmpty else { return store.history }
        return store.history.filter { ($0.owner + " " + $0.promptFull + " " + $0.outcomeFull + " " + $0.prompt + " " + $0.outcome).lowercased().contains(q) }
    }
    private var days: [(key: String, rows: [HistoryRow])] {
        var out: [(key: String, rows: [HistoryRow])] = []
        for r in rows {
            let k = Self.dayKey.string(from: r.date)
            if out.last?.key == k { out[out.count - 1].rows.append(r) } else { out.append((k, [r])) }
        }
        return out
    }
    private func title(_ key: String) -> String {
        guard let d = Self.dayKey.date(from: key) else { return key }
        if Calendar.current.isDateInToday(d) { return "Today" }
        if Calendar.current.isDateInYesterday(d) { return "Yesterday" }
        return Self.dayTitle.string(from: d)
    }

    var body: some View {
        ScrollViewReader { proxy in
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 10) {
                    HStack(spacing: 6) {
                        Image(systemName: "magnifyingglass").foregroundColor(.secondary)
                        TextField("Search owner, prompt or outcome", text: $query).textFieldStyle(.plain)
                        if !query.isEmpty { Button { query = "" } label: { Image(systemName: "xmark.circle.fill") }.accessibilityLabel("Clear search").buttonStyle(.borderless).foregroundColor(.secondary) }
                    }
                    .padding(.horizontal, 8).padding(.vertical, 5)
                    .background(RoundedRectangle(cornerRadius: 7).fill(Color(nsColor: .textBackgroundColor)))
                    .overlay(RoundedRectangle(cornerRadius: 7).stroke(Color.primary.opacity(0.12)))
                    DatePicker("Jump to", selection: $day, displayedComponents: .date).datePickerStyle(.field).fixedSize()
                        .onChange(of: day) { d in
                            let k = Self.dayKey.string(from: d)   // newest day on or before the picked date (days are newest first)
                            if let target = days.first(where: { $0.key <= k }) ?? days.last { withAnimation { proxy.scrollTo("day-" + target.key, anchor: .top) } }
                        }
                }
                if !store.historyLoaded {
                    Text("Loading…").foregroundColor(.secondary)
                } else if days.isEmpty {
                    Card { Text(query.isEmpty ? "No history yet. Tasks show up here once \(store.snap.mainName) works on them." : "Nothing matches \"\(query)\".")
                        .foregroundColor(.secondary) }
                } else {
                    HStack(spacing: 12) {
                        Text("Owner").frame(width: 130, alignment: .leading)
                        Text("Prompt").frame(maxWidth: .infinity, alignment: .leading)
                        Text("Outcome").frame(maxWidth: .infinity, alignment: .leading)
                        Spacer().frame(width: 12)
                    }
                    .font(.caption.weight(.semibold)).foregroundColor(.secondary).padding(.horizontal, 14)
                    ForEach(days, id: \.key) { group in
                        VStack(alignment: .leading, spacing: 6) {
                            Text(title(group.key)).font(.headline).id("day-" + group.key).padding(.top, 4)
                            Card {
                                VStack(spacing: 0) {
                                    ForEach(Array(group.rows.enumerated()), id: \.element.id) { i, r in
                                        if i > 0 { Divider().padding(.vertical, 6) }
                                        row(r)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
        .onAppear { store.refreshHistoryNow() }
    }

    private func ownerColor(_ name: String) -> Color { name == store.snap.devName ? devBlue : name == "Inbox" ? .secondary : mainOrange }

    @ViewBuilder private func row(_ r: HistoryRow) -> some View {
        let isOpen = open.contains(r.id)
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(r.owner).font(.body.weight(.semibold)).foregroundColor(ownerColor(r.owner)).lineLimit(1)
                    Text(Self.stamp.string(from: r.date)).font(.caption).foregroundColor(.secondary).lineLimit(1)
                }
                .frame(width: 130, alignment: .leading)
                Text(r.prompt.isEmpty ? "—" : r.prompt).lineLimit(isOpen ? 3 : 1).frame(maxWidth: .infinity, alignment: .leading)
                Group {
                    if r.inProgress { Text("In progress").italic().foregroundColor(.secondary) }
                    else { Text(r.outcome.isEmpty ? "—" : r.outcome).foregroundColor(r.outcome.isEmpty ? .secondary : .primary) }
                }
                .lineLimit(isOpen ? 3 : 1).frame(maxWidth: .infinity, alignment: .leading)
                Image(systemName: "chevron.right").font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    .rotationEffect(.degrees(isOpen ? 90 : 0)).frame(width: 12).padding(.top, 3)
            }
            .contentShape(Rectangle())
            .onTapGesture { withAnimation(.easeInOut(duration: 0.15)) { if isOpen { open.remove(r.id) } else { open.insert(r.id) } } }
            if isOpen { detail(r).padding(.leading, 142).transition(.opacity) }
        }
    }

    @ViewBuilder private func detail(_ r: HistoryRow) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            if !r.events.isEmpty {
                section("Back-and-forth") {
                    ForEach(r.events) { e in
                        HStack(alignment: .top, spacing: 8) {
                            Text(Self.clock.string(from: Date(timeIntervalSince1970: e.t))).font(.caption.monospacedDigit()).foregroundColor(.secondary).frame(width: 62, alignment: .leading)
                            Text(e.text).font(.callout).lineLimit(3).frame(maxWidth: .infinity, alignment: .leading)
                        }
                    }
                }
            }
            if !r.workers.isEmpty {
                section("Workers") {
                    ForEach(r.workers) { w in
                        HStack(alignment: .top, spacing: 8) {
                            Text(w.id).font(.callout.weight(.semibold)).frame(width: 46, alignment: .leading)
                            VStack(alignment: .leading, spacing: 1) {
                                if w.inProgress { Text("In progress").italic().foregroundColor(.secondary).font(.callout) }
                                else { Text(w.summary.isEmpty ? (w.status.isEmpty ? "No summary" : w.status.capitalized) : w.summary).font(.callout).lineLimit(3) }
                                Text("\(w.role) · \(w.model)").font(.caption).foregroundColor(.secondary)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            if !w.report.isEmpty {
                                Button("Report") { NSWorkspace.shared.open(URL(fileURLWithPath: w.report)) }.buttonStyle(.link).font(.callout)
                            }
                        }
                    }
                }
            }
            if !r.outcomeFull.isEmpty {
                section("Outcome") { MarkdownBlock(text: r.outcomeFull) }
            }
            if r.promptFull.count > r.prompt.count + 5 {
                section("Full prompt") { MarkdownBlock(text: r.promptFull, dim: true) }
            }
        }
        .padding(10).frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 8).fill(Color.primary.opacity(0.04)))
    }

    @ViewBuilder private func section<C: View>(_ title: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title.uppercased()).font(.caption2.weight(.semibold)).foregroundColor(.secondary)
            c()
        }
    }
}

/// Plain rendering of a report: headings, bullets, tables as text, inline bold/code/links.
struct MarkdownBlock: View {
    let text: String
    var dim = false
    var body: some View {
        VStack(alignment: .leading, spacing: 3) {
            ForEach(Array(text.components(separatedBy: "\n").enumerated()), id: \.offset) { _, raw in
                let l = raw.trimmingCharacters(in: .whitespaces)
                if l.isEmpty { Spacer().frame(height: 2) }
                else if l.hasPrefix("|") && l.replacingOccurrences(of: "[|:\\- ]", with: "", options: .regularExpression).isEmpty { EmptyView() }
                else if l.hasPrefix("#") { inline(l.trimmingCharacters(in: CharacterSet(charactersIn: "# "))).font(.callout.weight(.semibold)) }
                else if l.hasPrefix("- ") || l.hasPrefix("* ") {
                    HStack(alignment: .top, spacing: 6) { Text("•"); inline(String(l.dropFirst(2))) }.padding(.leading, raw.hasPrefix("  ") ? 14 : 0)
                } else if l.hasPrefix("|") {
                    inline(l.trimmingCharacters(in: CharacterSet(charactersIn: "| ")).replacingOccurrences(of: " | ", with: "  ·  ")).font(.callout)
                } else { inline(l) }
            }
        }
        .font(.callout).foregroundColor(dim ? .secondary : .primary).textSelection(.enabled)
    }
    private func inline(_ s: String) -> Text {
        Text((try? AttributedString(markdown: s, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(s))
    }
}
