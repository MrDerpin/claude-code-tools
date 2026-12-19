// Plugins page sheets (2026-12-18): "Add from Link…" (preview a plugin from a GitHub link, then add it) and
// "Connectors…" (the MCP connectors the user's Claude has, from `conductor connectors`).
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI

// MARK: - Add from link (`conductor plugins preview <link> --json`, then `plugins install <link> --commit <sha> --yes`)

struct PluginPreview {
    let ok, update: Bool
    let id, name, about, url, commit: String
    let problems, warnings: [String]
    let sections: [(title: String, items: [String])]
    init(_ j: J) {
        ok = j.b("ok"); update = j.b("update")
        id = j.s("id"); name = j.s("name"); about = j.s("about"); url = j.s("url"); commit = j.s("commit")
        problems = j["problems"] as? [String] ?? []; warnings = j["warnings"] as? [String] ?? []
        sections = (j["summary"] as? [J] ?? []).map { ($0.s("title"), $0["items"] as? [String] ?? []) }
    }
}

func loadPluginPreview(_ link: String) -> PluginPreview {
    let r = runCLIResult(["plugins", "preview", link, "--json"])
    if let j = (try? JSONSerialization.jsonObject(with: r.out)) as? J { return PluginPreview(j) }
    return PluginPreview(["ok": false, "problems": [r.err.isEmpty ? "The preview didn't run." : r.err]])
}

struct PluginInstallView: View {
    @Environment(\.dismiss) private var dismiss
    var finished: (String) -> Void = { _ in }   // the Plugins page shows this line and reloads
    @State var link = ""
    @State var preview: PluginPreview? = nil
    @State private var busy = false
    @State private var status = ""
    private var trimmed: String { link.trimmingCharacters(in: .whitespacesAndNewlines) }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Add a plugin from a link").font(.title3.weight(.semibold))
            Text("Paste a GitHub link to a Conductor plugin. You'll see what it adds first; nothing is installed until you click Add.")
                .font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            HStack {
                TextField("https://github.com/owner/repo", text: $link).textFieldStyle(.roundedBorder)
                    .onSubmit { if !busy && !trimmed.isEmpty { runPreview() } }
                    .onChange(of: link) { _ in if preview?.url != trimmed { preview = nil } }
                Button("Preview") { runPreview() }.disabled(busy || trimmed.isEmpty)
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    if let p = preview { summary(p) }
                    else if !busy {
                        Text("A plugin is a folder with a plugin.json. It can bring Context folders, Workers, scripts and skills.")
                            .font(.caption).foregroundColor(.secondary)
                    }
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
            HStack {
                if busy { ProgressView().controlSize(.small) }
                Text(status).font(.caption).foregroundColor(.secondary).lineLimit(2)
                Spacer()
                Button("Cancel") { dismiss() }.keyboardShortcut(.cancelAction).disabled(busy)   // an install running can't be left half-seen
                Button(preview?.update == true ? "Update" : "Add") { install() }
                    .buttonStyle(.borderedProminent).keyboardShortcut(.defaultAction)
                    .disabled(busy || !(preview?.ok ?? false) || preview?.url != trimmed)
            }
        }
        .padding(18).frame(width: 540, height: 560)
    }

    @ViewBuilder private func summary(_ p: PluginPreview) -> some View {
        if !p.name.isEmpty {
            VStack(alignment: .leading, spacing: 3) {
                Text(p.name).font(.headline)
                if !p.about.isEmpty { Text(p.about).font(.callout).fixedSize(horizontal: false, vertical: true) }
                if !p.commit.isEmpty { Text("Version \(String(p.commit.prefix(10)))").font(.caption.monospaced()).foregroundColor(.secondary) }
            }
        }
        if !p.problems.isEmpty {
            block("Can't add it", p.problems, color: .red, icon: "xmark.octagon.fill")
        }
        ForEach(Array(p.sections.enumerated()), id: \.offset) { _, s in block(s.title, s.items, color: .primary, icon: nil) }
        if p.ok && p.sections.isEmpty { Text("It adds no folders, Workers, scripts or skills.").font(.callout).foregroundColor(.secondary) }
        if !p.warnings.isEmpty {
            block("Check before adding", p.warnings, color: .red, icon: "exclamationmark.triangle.fill")
        }
    }

    private func block(_ title: String, _ items: [String], color: Color, icon: String?) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: 5) {
                if let icon = icon { Image(systemName: icon).foregroundColor(color) }
                Text(title).font(.subheadline.weight(.semibold)).foregroundColor(color == .primary ? .primary : color)
            }
            ForEach(Array(items.enumerated()), id: \.offset) { _, x in
                Text("• " + x).font(.callout).foregroundColor(color == .primary ? .secondary : color)
                    .fixedSize(horizontal: false, vertical: true).textSelection(.enabled)
            }
        }
    }

    private func runPreview() {
        let url = trimmed
        busy = true; status = "Downloading…"; preview = nil
        DispatchQueue.global().async {
            let p = loadPluginPreview(url)
            DispatchQueue.main.async { busy = false; status = ""; if trimmed == url { preview = p } }
        }
    }

    private func install() {
        let url = trimmed
        // the version previewed is the one added: if the repo changed since, the CLI refuses instead of adding something unseen
        let commit = preview?.commit ?? ""
        busy = true; status = "Adding…"
        DispatchQueue.global().async {
            let r = runCLIResult(["plugins", "install", url] + (commit.isEmpty ? [] : ["--commit", commit]) + ["--yes"])
            let out = (String(data: r.out, encoding: .utf8) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            DispatchQueue.main.async {
                busy = false
                if r.ok { finished(out.components(separatedBy: "\n").last(where: { !$0.isEmpty }) ?? "Added."); dismiss() }
                else {
                    let why = r.err.components(separatedBy: "\n").map { $0.trimmingCharacters(in: .whitespaces) }.last(where: { !$0.isEmpty })
                    status = why ?? "It wasn't added."
                }
            }
        }
    }
}

/// Asks before moving a plugin installed from a link to the Trash.
func confirmUninstall(_ p: PluginInfo) -> Bool {
    let a = NSAlert()
    a.messageText = "Uninstall \(p.name)?"
    a.informativeText = "Its plugin folder goes to the Trash. Its Context folders and your files stay where they are."
    a.addButton(withTitle: "Uninstall"); a.addButton(withTitle: "Cancel")
    return a.runModal() == .alertFirstButtonReturn
}

// MARK: - Connectors (`conductor connectors [--refresh] --json`)

struct ConnectorInfo: Identifiable {
    var id: String { kind + ":" + name }
    let name, kind, status: String
    init(_ j: J) { name = j.s("name"); kind = j.s("kind"); status = j.s("status") }
    var color: Color { status == "connected" ? .green : status == "needs_signin" ? .orange : status == "unknown" ? .secondary : .red }
    var label: String { status == "connected" ? "Connected" : status == "needs_signin" ? "Needs sign-in" : status == "unknown" ? "Not checked yet" : "Failed" }
}

struct ConnectorsView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    @State var conns: [ConnectorInfo] = []
    @State var checkedAt: Double? = nil
    @State var error = ""
    @State private var busy = false
    @State private var loaded = false

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Connectors").font(.title3.weight(.semibold))
                Spacer()
                if busy { ProgressView().controlSize(.small) }
                Button("Refresh") { load(refresh: true) }.disabled(busy)
            }
            Text("Apps your Claude can reach (Google Drive, Gmail, Notion…). A plugin's Workers can use the connected ones it lists, without asking each time.")
                .font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
            if !error.isEmpty { Text("Couldn't check: \(error)").font(.caption).foregroundColor(.red).fixedSize(horizontal: false, vertical: true) }
            List {
                ForEach(conns) { c in
                    HStack(spacing: 8) {
                        Circle().fill(c.color).frame(width: 8, height: 8)
                        Text(c.name)
                        Spacer()
                        Text(c.kind == "local" ? "On this Mac" : "claude.ai").font(.caption).foregroundColor(.secondary)
                        Text(c.label).font(.caption.weight(.semibold)).foregroundColor(c.color).frame(width: 90, alignment: .trailing)
                    }
                }
                if conns.isEmpty {
                    Text(busy ? "Checking… (this takes a few seconds)" : checkedAt == nil ? "Not checked yet." : "No connectors yet.")
                        .foregroundColor(.secondary)
                }
            }
            .listStyle(.bordered(alternatesRowBackgrounds: true))
            HStack {
                Text("Connect more at claude.ai > Settings > Connectors." + (checkedAt.map { " Checked at \(clock.string(from: Date(timeIntervalSince1970: $0)))." } ?? ""))
                    .font(.caption).foregroundColor(.secondary)
                Link("Open", destination: URL(string: "https://claude.ai/settings/connectors")!).font(.caption)
                Spacer()
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(18).frame(width: 520, height: 520)
        .onAppear { if !loaded { loaded = true; load(refresh: false) } }
    }

    /// Reads the last check (instant) or runs a new one (several seconds), off the main thread. Never checked: checks now.
    private func load(refresh: Bool) {
        busy = true
        DispatchQueue.global().async {
            let r = runCLIResult(["connectors", "--json"] + (refresh ? ["--refresh"] : []))
            let j = ((try? JSONSerialization.jsonObject(with: r.out)) as? J) ?? [:]
            DispatchQueue.main.async {
                busy = false
                conns = (j["connectors"] as? [J] ?? []).map(ConnectorInfo.init)
                checkedAt = j.d("checked_at"); error = r.ok ? j.s("error") : r.err
                if refresh { store.reloadPlugins() }   // the plugin rows' "Uses:" line follows the new check
                if !refresh && checkedAt == nil && r.ok { load(refresh: true) }
            }
        }
    }
}
