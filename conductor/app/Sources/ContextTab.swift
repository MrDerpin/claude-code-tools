// The Context tab: the context/ buckets with Learn.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

/// Context tab: the context/ buckets (one per work plugin, plus You). Learn buckets teach Workers how the user formats and writes.
struct StyleView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        VStack(alignment: .leading, spacing: 16) {
            FileDropView(mode: "example")
            Card {
                HStack(alignment: .top, spacing: 14) {
                    Image(systemName: "doc.text.magnifyingglass").font(.title).foregroundColor(mainOrange)
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Your context").font(.title3.weight(.semibold))
                        Text("One folder per kind of work, plus You for your preferences and memory. Drop examples above and say what they're for (\"formatting for PEVC research models\"). A Worker reads them once and writes short notes, and other Workers read only the notes that match their task. You can also add files to the folders below and click Learn, or edit any notes by hand.")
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
                                Text(label).font(.caption.weight(.semibold)).foregroundColor(color)
                            }
                            Text(e.desc).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                            Text("\(e.files) \(e.learn ? "example " : "")file\(e.files == 1 ? "" : "s")" +
                                 (e.notesAt.map { " · notes updated " + clock.string(from: Date(timeIntervalSince1970: $0)) } ?? ""))
                                .font(.caption).foregroundColor(.secondary)
                        }
                        Spacer()
                        VStack(alignment: .trailing, spacing: 6) {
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

struct ExamplesBanner: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let s = store.snap
        Card {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Image(systemName: "doc.text.magnifyingglass").foregroundColor(mainOrange)
                    Text("Teach Workers your style").font(.headline)
                    Spacer()
                    Button("Open Context Folder") { openExamples(s.examplesPath) }
                    if s.canLearn { Button("Learn From My Examples") { store.act(["learn"]) }.buttonStyle(.borderedProminent).tint(mainOrange) }
                }
                .controlSize(.small)
                Text("Formatting and proofreading Workers match your work best when they've seen it. Drop a few examples into each folder, then click Learn. A Worker distills them once into short notes, and the other Workers read only those notes.")
                    .font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 14) {
                    ForEach(s.examples.filter { $0.learn && !$0.nested }) { e in
                        let (icon, color, label): (String, Color, String) = {
                            switch e.state {
                            case "learned": return ("checkmark.circle.fill", .green, "learned")
                            case "ready", "stale": return ("arrow.triangle.2.circlepath.circle.fill", mainOrange, "\(e.files) new, click Learn")
                            default: return ("circle.dashed", .secondary, "add examples")
                            }
                        }()
                        HStack(spacing: 4) {
                            Image(systemName: icon).foregroundColor(color)
                            Text(e.title).font(.caption.weight(.semibold))
                            Text(label).font(.caption).foregroundColor(.secondary)
                        }
                    }
                }
            }
        }
    }
}
