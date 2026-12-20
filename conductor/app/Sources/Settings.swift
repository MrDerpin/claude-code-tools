// Settings (gear) and Quick Start (?).
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - Settings (gear) and Quick Start (?)

/// Runs the last action for a key only after a pause, so dragging in a ColorPicker doesn't run dozens of commands.
final class Debouncer {
    private var items: [String: DispatchWorkItem] = [:]
    func run(_ key: String, after: Double = 0.4, _ f: @escaping () -> Void) {
        items[key]?.cancel()
        let w = DispatchWorkItem(block: f); items[key] = w
        DispatchQueue.main.asyncAfter(deadline: .now() + after, execute: w)
    }
    func cancelAll() { items.values.forEach { $0.cancel() }; items = [:] }
}

struct SettingsView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    @State private var notifOverride: [String: Bool] = [:]
    @State private var colorOverride: [String: Color] = [:]
    @State private var mainName = ""
    @State private var dev = ""
    @State private var error = ""
    @State private var debounce = Debouncer()
    @State private var userName = ""      // what agents call you (2026-12-18)
    @State private var pronouns = ""
    @State private var userNote = ""
    @State private var userError = ""
    @State private var secContact = ""    // sec_user_agent (2026-12-19)
    @State private var secNote = ""
    @State private var secError = ""

    private func notif(_ key: String, _ title: String) -> some View {
        Toggle(title, isOn: Binding(
            get: { notifOverride[key] ?? store.snap.settings.notif[key] ?? true },
            set: { notifOverride[key] = $0; store.act(["settings", "set", "notify." + key, $0 ? "on" : "off"]) }))
    }
    private func picker(_ key: String, _ title: String, _ hex: String) -> some View {
        ColorPicker(title, selection: Binding(
            get: { colorOverride[key] ?? Color(hex: hex) },
            set: { c in
                colorOverride[key] = c
                debounce.run(key) { store.act(["settings", "set", "color." + key, hexString(c)]) }
            }), supportsOpacity: false)
    }

    @State private var modelOverride: [String: String] = [:]
    @State private var checking = false
    private func modelPicker(_ which: String, _ title: String, _ current: String) -> some View {
        Picker(title, selection: Binding(
            get: { modelOverride[which] ?? current },
            set: { modelOverride[which] = $0
                   store.actShowingRefusal(["settings", "set", "model." + which, $0]) { modelOverride[which] = nil } })) {
            ForEach(store.snap.settings.modelChoices, id: \.id) { m in Text(m.usable ? m.label : m.label + " (not on your plan)").tag(m.id) }
            if !current.isEmpty && !store.snap.settings.modelChoices.contains(where: { $0.id == current }) { Text(current).tag(current) }
        }
    }

    var body: some View {
        let st = store.snap.settings
        VStack(spacing: 0) {
            Form {
                Section("You") {
                    TextField("Your name", text: $userName)
                    TextField("Pronouns", text: $pronouns, prompt: Text("optional, like she/her"))
                    HStack {
                        Text(userNote.isEmpty ? "\(st.mainName), \(st.devName) and Workers call you this from their next start." : userNote)
                            .font(.caption).foregroundColor(.secondary)
                        Spacer()
                        Button("Save") { saveUser() }
                    }
                    if !userError.isEmpty { Text(userError).font(.caption).foregroundColor(.red) }
                    HStack {
                        Text("Login, name, plugins and a few questions about you.").font(.caption).foregroundColor(.secondary)
                        Spacer()
                        Button("Run setup again") { store.sheet = .welcome }
                    }
                }
                Section("SEC filings (Model Builder)") {
                    TextField("Your name and email", text: $secContact, prompt: Text("Jane Doe jane@example.com"))
                    HStack {
                        Text(secNote.isEmpty ? "The SEC asks anyone downloading filings to say who they are. Sent only to the SEC, so the Model Builder can read segment numbers." : secNote)
                            .font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                        Spacer()
                        Button("Save") { saveSEC() }
                    }
                    if !secError.isEmpty { Text(secError).font(.caption).foregroundColor(.red) }
                }
                Section("Notifications") {
                    notif("enabled", "Show notifications")
                    Group {
                        notif("finished", "Finished jobs")
                        notif("needs_you", "Needs you")
                        notif("usage", "Monthly usage")
                        notif("weekly_recap", "Weekly recap (Fridays after 5 pm)")
                    }
                    .padding(.leading, 16)
                    .disabled(!(notifOverride["enabled"] ?? st.notif["enabled"] ?? true))
                }
                Section("Models") {
                    modelPicker("main", "Main agent", st.mainModel)
                    modelPicker("dev", "Developer", st.devModel)
                    HStack(alignment: .top) {
                        Text("Lists only the models your Claude plan includes" + (st.modelsChecked > 0 ? " (checked \(Date(timeIntervalSince1970: st.modelsChecked).formatted(date: .abbreviated, time: .omitted)))" : "") + ". An open session keeps its model until it closes. Workers use each playbook's own model (mostly Haiku or Sonnet).")
                            .font(.caption).foregroundColor(.secondary)
                        Spacer()
                        Button(checking ? "Checking…" : "Check again") {
                            checking = true
                            DispatchQueue.global().async { _ = runCLI(["models", "--refresh"]); DispatchQueue.main.async { checking = false; store.refresh() } }
                        }.disabled(checking)
                    }
                }
                Section("Names") {
                    TextField("Main agent", text: $mainName)
                    TextField("Developer", text: $dev)
                    HStack {
                        Text("Open sessions keep their names until they close. New ones use these.")
                            .font(.caption).foregroundColor(.secondary)
                        Spacer()
                        Button("Save") { saveNames() }
                    }
                    if !error.isEmpty { Text(error).font(.caption).foregroundColor(.red) }
                }
                Section("Colors") {
                    picker("main", "Main agent", st.colors["main"] ?? "#D97757")
                    picker("dev", "Developer", st.colors["dev"] ?? "#00A2FF")
                    picker("worker", "Worker figures", st.colors["worker"] ?? "#228B22")
                    ForEach(st.roles, id: \.id) { r in picker("role." + r.id, r.role, r.color) }
                    ForEach(st.warnings, id: \.self) { w in
                        Label(w, systemImage: "exclamationmark.triangle.fill").font(.caption).foregroundColor(.orange)
                    }
                    HStack { Spacer(); Button("Reset to defaults") {
                        debounce.cancelAll(); colorOverride = [:]; store.act(["settings", "reset", "colors"])
                    } }
                }
            }
            .formStyle(.grouped)
            HStack { Spacer(); Button("Done") { dismiss() }.keyboardShortcut(.defaultAction) }.padding([.horizontal, .bottom], 16)
        }
        .frame(width: 460, height: 640)
        .onAppear {
            mainName = store.snap.settings.mainName; dev = store.snap.settings.devName
            userName = store.snap.settings.userName; pronouns = store.snap.settings.userPronouns
            secContact = store.snap.settings.secContact
        }
    }

    private func saveUser() {
        userError = ""; userNote = ""
        let n = userName.trimmingCharacters(in: .whitespaces), p = pronouns.trimmingCharacters(in: .whitespaces)
        DispatchQueue.global().async {
            var r = runCLIResult(["settings", "set", "user_name", n])
            if r.ok { r = runCLIResult(["settings", "set", "user_pronouns", p]) }
            DispatchQueue.main.async {
                if r.ok { userNote = "Saved." } else { userError = r.err.isEmpty ? "That wasn't accepted." : r.err }
                store.refresh()
            }
        }
    }

    private func saveSEC() {
        secError = ""; secNote = ""
        let v = secContact.trimmingCharacters(in: .whitespaces)
        DispatchQueue.global().async {
            let r = runCLIResult(["settings", "set", "sec_user_agent", v])
            DispatchQueue.main.async {
                if r.ok { secNote = v.isEmpty ? "Cleared." : "Saved." } else { secError = r.err.isEmpty ? "That wasn't accepted." : r.err }
                store.refresh()
            }
        }
    }

    private func saveNames() {
        error = ""
        let m = mainName.trimmingCharacters(in: .whitespaces)
        let dv = dev.trimmingCharacters(in: .whitespaces)
        DispatchQueue.global().async {
            // swapping the two names: whichever order is refused first works the other way round
            var r = runCLIResult(["settings", "set", "main_name", m])
            if r.ok { r = runCLIResult(["settings", "set", "dev_name", dv]) }
            else if runCLIResult(["settings", "set", "dev_name", dv]).ok { r = runCLIResult(["settings", "set", "main_name", m]) }
            DispatchQueue.main.async { error = r.ok ? "" : (r.err.isEmpty ? "That wasn't accepted." : r.err); store.refresh() }
        }
    }
}

/// QUICKSTART.md from the tool folder, shown as simple formatted text. `first` = the first-launch welcome (adds the examples note).
struct QuickStartView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    let first: Bool
    @State private var lines: [String] = QuickStartView.load()   // read once per sheet, not on every redraw
    private static func load() -> [String] {
        guard let t = try? String(contentsOfFile: toolFolder + "/QUICKSTART.md", encoding: .utf8) else { return [] }
        return t.components(separatedBy: "\n")
    }

    private func md(_ s: String) -> Text {
        Text((try? AttributedString(markdown: s, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(s))
    }
    @ViewBuilder private func line(_ l: String) -> some View {
        let t = l.trimmingCharacters(in: .whitespaces)
        if t.isEmpty { EmptyView() }
        else if t.hasPrefix("# ") { md(String(t.dropFirst(2))).font(.title2.weight(.bold)) }
        else if t.hasPrefix("## ") { md(String(t.dropFirst(3))).font(.headline).padding(.top, 8) }
        else if t.hasPrefix("- ") || t.hasPrefix("* ") {
            HStack(alignment: .firstTextBaseline, spacing: 6) { Text("•"); md(String(t.dropFirst(2))).fixedSize(horizontal: false, vertical: true) }.padding(.leading, 6)
        } else { md(t).fixedSize(horizontal: false, vertical: true) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ScrollView {
                VStack(alignment: .leading, spacing: 6) {
                    if lines.isEmpty { Text("Quick Start isn't available (QUICKSTART.md is missing from the tool folder, \(toolFolder)).").foregroundColor(.secondary) }
                    ForEach(Array(lines.enumerated()), id: \.offset) { _, l in line(l) }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            if first {
                Text("Workers match your style best when they've seen your work: drop a few samples of your own work into a folder in the Context folder (Writing, Modeling, PowerPoint), then click Learn on the Context tab.")
                    .font(.caption).foregroundColor(.secondary)
            }
            HStack {
                Spacer()
                if first { Button("Open Context Folder") { openExamples(store.snap.examplesPath); dismiss() } }
                Button("Done") { dismiss() }.keyboardShortcut(.defaultAction)
            }
        }
        .padding(20).frame(width: 520, height: 560)
    }
}
