// Review a Worker's edits (2026-12-18): the files it changed, a diff for each, and Accept / Revert.
// Data: `conductor changes <id> --json`; buttons run `conductor accept|revert`. Part of Claude Dashboard (app/Sources/).
import AppKit
import SwiftUI

struct ChangedFile: Identifiable {
    let id: String   // the file's path
    let name, summary, diff, kind: String
    let changed, existed, exists, skipped, undo, truncated: Bool
    init(_ j: J) {
        id = j.s("path"); name = j.s("name"); summary = j.s("summary"); diff = j.s("diff"); kind = j.s("kind")
        changed = j.b("changed"); existed = j.b("existed"); exists = j.b("exists"); skipped = j.b("skipped")
        undo = j.b("undo"); truncated = j.b("truncated")
    }
}

struct WorkerChanges {
    var files: [ChangedFile] = []
    var running = false
    var error = ""
    /// Runs the CLI: call it off the main thread.
    static func load(_ wid: String) -> WorkerChanges {
        var c = WorkerChanges()
        let r = runCLIResult(["changes", wid, "--json"])
        guard r.ok, let j = (try? JSONSerialization.jsonObject(with: r.out)) as? J else {
            c.error = r.err.isEmpty ? "Couldn't read the changes." : r.err
            return c
        }
        c.files = ((j["files"] as? [J]) ?? []).map(ChangedFile.init)
        c.running = j.b("running")
        return c
    }
}

/// A cleared Worker whose edits still wait for review (`review_waiting` in `conductor json`).
struct ReviewWaiting: Identifiable {
    let id, role, parentName: String
    let reviewable: Int
    init(_ j: J) { id = j.s("id"); role = j.s("role"); parentName = j.s("parent_name"); reviewable = j.i("reviewable") ?? 0 }
}

/// "Changes (3)" on a Worker's line; plain "Changes" when every file was reverted but Undo revert is still possible.
/// The sheet is shown by the dashboard window (store.sheet), so a tab switch or the row going away can't close it.
struct ChangesButton: View {
    @EnvironmentObject var store: Store
    let w: Worker
    var body: some View {
        if w.changes > 0 || w.reviewable > 0 {
            Button(w.changes > 0 ? "Changes (\(w.changes))" : "Changes") { store.sheet = .changes(wid: w.id, role: w.role) }
                .help("See what \(w.id) changed in your files, then keep or undo it")
        }
    }
}

/// Agents tab: Workers already cleared from the dashboard whose edits haven't been accepted or reverted yet.
struct ReviewWaitingCard: View {
    @EnvironmentObject var store: Store
    let items: [ReviewWaiting]
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 6) {
                Text("Changes to review").font(.headline)
                ForEach(items) { r in
                    HStack(spacing: 8) {
                        Circle().fill(mainOrange).frame(width: 7, height: 7)
                        Text("\(r.id) · \(r.role)").font(.caption.weight(.semibold)).frame(width: 220, alignment: .leading).lineLimit(1)
                        Text((r.parentName.isEmpty ? "" : "for \(r.parentName) · ") + "\(r.reviewable) file\(r.reviewable == 1 ? "" : "s")")
                            .font(.caption).foregroundColor(.secondary).lineLimit(1)
                        Spacer(minLength: 6)
                        Button("Review") { store.sheet = .changes(wid: r.id, role: r.role) }
                            .help("See what \(r.id) changed in your files, then keep or undo it")
                    }
                    .controlSize(.small)
                }
            }
        }
    }
}

struct WorkerChangesView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    let wid: String
    let role: String
    @State var data: WorkerChanges? = nil   // nil = loading (the render test passes it in)
    @State private var selected: String? = nil
    @State private var message = ""
    @State private var busy = false

    var body: some View {
        let files = data?.files ?? []
        let changed = files.filter { $0.changed }.count
        let current = files.first { $0.id == selected } ?? files.first { $0.changed } ?? files.first
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text("Changes by \(wid)").font(.headline)
                Text(role).font(.callout).foregroundColor(.secondary)
                Spacer()
                if data != nil && data?.error.isEmpty == true {
                    Text("\(changed) of \(files.count) file\(files.count == 1 ? "" : "s") changed").font(.caption).foregroundColor(.secondary)
                }
            }
            if data?.running == true {
                HStack(spacing: 8) {
                    Image(systemName: "exclamationmark.triangle.fill").foregroundColor(.orange)
                    Text("\(wid) is still running and may change these files again. Stop it before you accept or revert.").font(.caption)
                    Spacer()
                    Button("Stop \(wid)") { run(["kill", wid]) }.controlSize(.small).disabled(busy)
                }
                .padding(8)
                .background(RoundedRectangle(cornerRadius: 8).fill(Color.orange.opacity(0.1)))
            }
            if data == nil {
                Spacer(); HStack { Spacer(); ProgressView().controlSize(.small); Spacer() }; Spacer()
            } else if let e = data?.error, !e.isEmpty {
                Spacer(); Text(e).foregroundColor(.secondary).frame(maxWidth: .infinity); Spacer()
            } else {
                HStack(alignment: .top, spacing: 12) {
                    fileList(files, current: current?.id)
                    if let f = current { detail(f) }
                }
            }
            HStack(spacing: 8) {
                if !message.isEmpty { Text(message).font(.caption).foregroundColor(.secondary).lineLimit(2) }
                Spacer()
                Button("Revert all") { if confirm("Put every file back as it was before \(wid)?", "\(wid)'s versions are kept, so you can undo each file afterwards. Files it created are deleted.", "Revert All") { run(["revert", wid]) } }
                    .disabled(busy || changed == 0 || data?.running == true)
                    .help("Put every file back as it was before \(wid). Its version is kept, so you can undo this.")
                Button("Accept all") { if confirmAcceptAll() { run(["accept", wid]) } }
                    .disabled(busy || files.isEmpty || data?.running == true)
                    .help("Keep \(wid)'s edits and delete the saved originals")
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction).buttonStyle(.borderedProminent).tint(mainOrange)
            }
        }
        .padding(20)
        .frame(width: 900, height: 580)
        .onAppear { if data == nil { reload() } }
    }

    private func fileList(_ files: [ChangedFile], current: String?) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 2) {
                ForEach(files) { f in
                    Button { selected = f.id } label: {
                        HStack(spacing: 8) {
                            Circle().fill(f.changed ? mainOrange : idleGray).frame(width: 7, height: 7)
                            VStack(alignment: .leading, spacing: 1) {
                                Text(f.name).font(.callout.weight(f.changed ? .semibold : .regular)).lineLimit(1)
                                Text(f.summary).font(.caption2).foregroundColor(.secondary).lineLimit(1)
                            }
                            Spacer(minLength: 0)
                        }
                        .padding(.horizontal, 8).padding(.vertical, 5)
                        .contentShape(Rectangle())
                        .background(RoundedRectangle(cornerRadius: 6).fill(f.id == current ? mainOrange.opacity(0.14) : Color.clear))
                    }
                    .buttonStyle(.plain)
                    .help(f.id)
                }
            }
            .padding(4)
        }
        .frame(width: 250)
        .background(RoundedRectangle(cornerRadius: 10).fill(Color(nsColor: .controlBackgroundColor)))
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.primary.opacity(0.08)))
    }

    private func detail(_ f: ChangedFile) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(f.name).font(.headline).lineLimit(1)
                    Text(f.id.replacingOccurrences(of: NSHomeDirectory(), with: "~")).font(.caption2).foregroundColor(.secondary)
                        .lineLimit(1).truncationMode(.head)
                }
                Spacer()
                if f.undo && !f.changed {
                    Button("Undo revert") { run(["revert", wid, f.id, "--undo"]) }.disabled(busy)
                        .help("Bring back \(wid)'s version of this file")
                }
                if f.changed && !f.skipped {
                    Button("Revert") { run(["revert", wid, f.id]) }.disabled(busy || data?.running == true)
                        .help(f.existed ? "Put this file back as it was before \(wid)" : "Delete this file (\(wid) created it)")
                }
                Button("Accept") { if confirm("Keep \(wid)'s version of \(f.name)?", "The saved original is deleted, so this can't be undone.", "Keep") { run(["accept", wid, f.id]) } }.disabled(busy || data?.running == true)
                    .help("Keep \(wid)'s version and delete the saved original")
                if f.exists { Button("Open") { openChanged(f.id) } }
            }
            .controlSize(.small)
            Text(f.summary).font(.caption).foregroundColor(.secondary)
            GeometryReader { geo in
                ScrollView([.vertical, .horizontal]) {
                    Group {
                        if f.diff.isEmpty {
                            Text(!f.changed ? "No changes in this file." :
                                 f.skipped ? "This file is over 50 MB, so no copy was kept and there's nothing to compare." :
                                 "This kind of file can't be shown as text. Open it to look, or compare the sizes above.")
                                .font(.callout).foregroundColor(.secondary)
                        } else {
                            DiffText(diff: f.diff)
                        }
                    }
                    .padding(10)
                    .frame(minWidth: geo.size.width, minHeight: geo.size.height, alignment: .topLeading)   // top left, not centered
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(RoundedRectangle(cornerRadius: 10).fill(Color(nsColor: .textBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.primary.opacity(0.08)))
        }
        .frame(maxWidth: .infinity)
    }

    /// Accept all can't be undone (the saved originals are deleted), so it asks first.
    private func confirmAcceptAll() -> Bool {
        confirm("Keep all of \(wid)'s edits?", "The saved originals are deleted, so this can't be undone.", "Keep All")
    }

    /// Asks before a change that deletes something (2026-12-19 audit: per-file Accept and Revert all asked nothing).
    private func confirm(_ title: String, _ detail: String, _ yes: String) -> Bool {
        let a = NSAlert()
        a.messageText = title; a.informativeText = detail
        a.addButton(withTitle: yes); a.addButton(withTitle: "Cancel")
        return a.runModal() == .alertFirstButtonReturn
    }

    private func reload() {
        DispatchQueue.global().async {
            let c = WorkerChanges.load(wid)
            DispatchQueue.main.async { data = c }
        }
    }

    /// Run a conductor command, show its answer (or its refusal) in the footer, then reload this sheet and the dashboard.
    private func run(_ args: [String]) {
        busy = true
        DispatchQueue.global().async {
            let r = runCLIResult(args)
            if args.first == "kill" { Thread.sleep(forTimeInterval: 1) }   // let it exit before checking "running" again
            let c = WorkerChanges.load(wid)
            DispatchQueue.main.async {
                let out = String(data: r.out, encoding: .utf8)?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
                message = (r.ok ? out : r.err).split(separator: "\n").joined(separator: " · ")
                // after Accept all the CLI has nothing left to show; that's the expected end, not an error
                data = (args.first == "accept" && r.ok && !c.error.isEmpty) ? WorkerChanges(error: "Nothing left to review.") : c
                busy = false
                store.refresh()
            }
        }
    }
}

extension WorkerChanges {
    init(error: String) { self.init(); self.error = error }
}

/// A unified diff, one monospaced line each: additions green, removals red, hunk headers gray.
struct DiffText: View {
    let diff: String
    var body: some View {
        let lines = diff.components(separatedBy: "\n")
        VStack(alignment: .leading, spacing: 0) {
            ForEach(Array(lines.enumerated()), id: \.offset) { _, l in
                let color: Color = l.hasPrefix("+++") || l.hasPrefix("---") ? .secondary :
                    l.hasPrefix("+") ? .green : l.hasPrefix("-") ? .red : l.hasPrefix("@@") ? .blue : .primary
                Text(l.isEmpty ? " " : l)
                    .font(.system(size: 11.5, design: .monospaced))
                    .foregroundColor(color)
                    .lineLimit(1)
                    .fixedSize(horizontal: true, vertical: false)   // long lines scroll sideways instead of wrapping
                    .padding(.horizontal, 4)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background((l.hasPrefix("+") && !l.hasPrefix("+++")) ? Color.green.opacity(0.08) :
                                (l.hasPrefix("-") && !l.hasPrefix("---")) ? Color.red.opacity(0.08) : Color.clear)
            }
        }
        .textSelection(.enabled)
    }
}


/// Open a file a Worker changed, but never run it (security audit, 2026-12-20): a Worker misled by a document could
/// make an .app, .command or script, and files made on this Mac carry no quarantine flag. Those are shown in Finder.
func openChanged(_ path: String) {
    let url = URL(fileURLWithPath: path)
    let runnable: Set<String> = ["app", "command", "tool", "sh", "zsh", "bash", "py", "rb", "pl", "scpt", "scptd", "applescript",
                                 "workflow", "action", "terminal", "pkg", "mpkg", "dmg", "jar", "webloc", "inetloc", "fileloc", "url"]
    let isDir = (try? url.resourceValues(forKeys: [.isDirectoryKey]))?.isDirectory ?? false
    if isDir || runnable.contains(url.pathExtension.lowercased()) || FileManager.default.isExecutableFile(atPath: path) {
        NSWorkspace.shared.activateFileViewerSelecting([url])
    } else {
        NSWorkspace.shared.open(url)
    }
}
