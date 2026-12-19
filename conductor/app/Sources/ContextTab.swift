// The Context tab: the context/ buckets with Learn.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

/// Context tab: the context/ buckets (one per work plugin, plus You). Learn buckets teach Workers how you format and write.
struct StyleView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        VStack(alignment: .leading, spacing: 16) {
            ExampleDropView()
            Card {
                HStack(alignment: .top, spacing: 14) {
                    Image(systemName: "doc.text.magnifyingglass").font(.title).foregroundColor(mainOrange)
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Your context").font(.title3.weight(.semibold))
                        Text("One folder per kind of work, plus You for your preferences and memory. Drop examples above and say what they're for (\"formatting for my research reports\"). A Worker reads them once and writes short notes, and other Workers read only the notes that match their task. You can also add files to the folders below and click Learn, or edit any notes by hand.")
                            .font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                        HStack(spacing: 8) {
                            Button("Open Context Folder") { openExamples(s.examplesPath) }
                            Button("Learn From My Examples") { store.act(["learn"]) }
                                .buttonStyle(.borderedProminent).tint(mainOrange).disabled(!s.canLearn)
                        }
                        .controlSize(.small).padding(.top, 4)
                    }
                }
            }
            if !s.examples.isEmpty { ContextHealthLine(examples: s.examples) }
            ForEach(s.examples) { e in
                Card {
                    HStack(alignment: .top, spacing: 14) {
                        let (icon, color, label): (String, Color, String) = {
                            switch e.state {
                            case "learned": return ("checkmark.circle.fill", .green, "Learned")
                            case "stale": return ("arrow.triangle.2.circlepath.circle.fill", mainOrange, "New files, click Learn")
                            case "ready": return ("arrow.triangle.2.circlepath.circle.fill", mainOrange, "Ready to learn")
                            case "context": return ("folder.fill", .accentColor, "Read as is")
                            default: return ("circle.dashed", .secondary, e.learn ? "Add examples" : "Add files")
                            }
                        }()
                        Image(systemName: icon).font(.title2).foregroundColor(color).frame(width: 28)
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 8) {
                                Text(e.title).font(e.nested ? .subheadline.weight(.semibold) : .headline)
                                if e.health == "ok" { Text(label).font(.caption.weight(.semibold)).foregroundColor(color) }
                                else { HealthBadge(health: e.health) }
                            }
                            Text(e.desc).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                            if e.health != "ok" && !e.healthReason.isEmpty {
                                Text(e.healthReason).font(.callout).foregroundColor(HealthBadge.color(e.health))
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                            Text("\(e.files) \(e.learn ? "example " : "")file\(e.files == 1 ? "" : "s")" +
                                 (e.notesAt.map { " · notes updated " + notesDate($0) } ?? ""))
                                .font(.caption).foregroundColor(.secondary)
                        }
                        Spacer()
                        VStack(alignment: .trailing, spacing: 6) {
                            if e.canLearnNow {
                                Button("Learn") { store.act(["learn", e.id]) }.buttonStyle(.borderedProminent).tint(mainOrange)
                            }
                            Button("Open Folder") { openExamples(e.path) }
                            if e.notesAt != nil { Button("View Notes") { openExamples(e.path + "/NOTES.md") } }
                        }
                        .controlSize(.small)
                    }
                }
                .padding(.leading, e.nested ? 28 : 0)
            }
        }
    }
}

/// "notes updated 4:12 PM" today, "notes updated Dec 3" before that.
private func notesDate(_ t: Double) -> String {
    let d = Date(timeIntervalSince1970: t)
    if Calendar.current.isDateInToday(d) { return clock.string(from: d) }
    let f = DateFormatter(); f.dateFormat = Calendar.current.isDate(d, equalTo: Date(), toGranularity: .year) ? "MMM d" : "MMM d, yyyy"
    return f.string(from: d)
}

/// Context health (2026-12-18): a small colored label for a folder that isn't ok (`conductor context health`).
struct HealthBadge: View {
    let health: String
    static func color(_ h: String) -> Color {
        switch h {
        case "too many samples": return .red
        case "long": return Color(hex: "#B8860B")
        case "not learned", "out of date": return mainOrange
        default: return .secondary
        }
    }
    var body: some View {
        Text(health.prefix(1).uppercased() + health.dropFirst())
            .font(.caption.weight(.semibold)).foregroundColor(Self.color(health))
            .padding(.horizontal, 7).padding(.vertical, 2)
            .background(Capsule().fill(Self.color(health).opacity(0.14)))
    }
}

/// The line above the folders: how many need something, and how many are empty.
struct ContextHealthLine: View {
    let examples: [ExampleKind]
    var body: some View {
        let need = examples.filter { $0.health != "ok" && $0.health != "empty" }.count
        let empty = examples.filter { $0.health == "empty" }.count
        let needText = "\(need) folder\(need == 1 ? " needs" : "s need") attention"
        let emptyText = "\(empty) \(empty == 1 ? "is" : "are") empty"
        let text = need > 0 && empty > 0 ? "\(needText), \(emptyText)." : need > 0 ? "\(needText)." :
            empty > 0 ? "Nothing needs attention. \(empty) folder\(empty == 1 ? " is" : "s are") empty." : "All folders look good."
        HStack(spacing: 6) {
            Image(systemName: need > 0 ? "exclamationmark.circle.fill" : "checkmark.circle.fill")
                .foregroundColor(need > 0 ? mainOrange : .green)
            Text(text).font(.callout.weight(.medium))
        }
    }
}
