// First-run setup window (2026-12-18): Claude login and models, your name, plugins, five questions, done.
// Shown on launch while `setup_done` is false (AppDelegate.afterFeed) and from Settings > Run setup again.
// Reads `conductor welcome status --json`; Finish runs `conductor welcome save`.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI

struct WelcomeQuestion: Identifiable { let id, question, hint: String }
struct WelcomePlugin: Identifiable { let id, name, about, why: String; let available: Bool }

final class WelcomeModel: ObservableObject {
    @Published var loaded = false
    @Published var checking = false
    @Published var login = ""          // ok | not signed in | unknown
    @Published var models: [String] = []
    @Published var name = ""
    @Published var pronouns = ""
    @Published var plugins: [WelcomePlugin] = []
    @Published var picked: Set<String> = []
    @Published var questions: [WelcomeQuestion] = []
    @Published var answers: [String: String] = [:]
    @Published var contextPath = ""
    @Published var error = ""
    @Published var saving = false

    /// `force` = the Check again button: checks the models even if the last check is recent. `check: false` reads only
    /// what's cached and runs no model check (the --render-welcome test).
    func load(force: Bool = false, check: Bool = true) {
        checking = true
        let args = ["welcome", "status", "--json"] + (check ? ["--check"] : []) + (check && force ? ["--refresh"] : [])
        DispatchQueue.global().async {
            let r = runCLIResult(args)
            let j = (try? JSONSerialization.jsonObject(with: r.out)) as? J
            DispatchQueue.main.async {
                self.checking = false
                guard let j = j else { self.login = "unknown"; self.error = r.err.isEmpty ? "Couldn't run the conductor command." : r.err; return }
                self.error = ""   // an earlier failed check's message goes once one works
                self.login = j.s("login"); self.models = (j["models"] as? [String]) ?? []
                self.contextPath = j.s("context_path")
                if !self.loaded {   // the rest is filled in once, so Check again never wipes what was typed
                    self.name = j.s("user_name"); self.pronouns = j.s("user_pronouns")
                    let ps = (j["plugins"] as? [J]) ?? []
                    self.plugins = ps.map { WelcomePlugin(id: $0.s("id"), name: $0.s("name"), about: $0.s("about"), why: $0.s("why"),
                                                          available: ($0["available"] as? Bool) ?? true) }
                    self.picked = Set(ps.filter { $0.b("added") }.map { $0.s("id") })
                    self.questions = ((j["questions"] as? [J]) ?? []).map { WelcomeQuestion(id: $0.s("id"), question: $0.s("question"), hint: $0.s("hint")) }
                    self.loaded = true
                }
            }
        }
    }

    var nameError: String {
        if name.count > 40 { return "Your name can be at most 40 characters." }
        if pronouns.count > 40 { return "Pronouns can be at most 40 characters." }
        return ""
    }

    /// Runs `welcome save` with everything (or, for Skip setup, nothing: that only marks setup done).
    func save(everything: Bool, done: @escaping (Bool) -> Void) {
        var args = ["welcome", "save"]
        if everything {
            args += ["--name", name.trimmingCharacters(in: .whitespaces), "--pronouns", pronouns.trimmingCharacters(in: .whitespaces)]
            if loaded && !plugins.isEmpty { args += ["--plugins", picked.sorted().joined(separator: ",")] }
            let given = answers.mapValues { $0.trimmingCharacters(in: .whitespacesAndNewlines) }.filter { !$0.value.isEmpty }
            if !given.isEmpty, let data = try? JSONSerialization.data(withJSONObject: given) {
                let p = NSTemporaryDirectory() + "conductor-welcome-\(ProcessInfo.processInfo.processIdentifier).json"
                if (try? data.write(to: URL(fileURLWithPath: p))) != nil { args += ["--answers", p] }
            }
        }
        saving = true; error = ""
        DispatchQueue.global().async {
            let r = runCLIResult(args)
            if let i = args.firstIndex(of: "--answers") { try? FileManager.default.removeItem(atPath: args[i + 1]) }
            DispatchQueue.main.async {
                self.saving = false
                if !r.ok { self.error = r.err.isEmpty ? "Setup couldn't be saved." : r.err }
                done(r.ok)
            }
        }
    }
}

struct WelcomeView: View {
    @EnvironmentObject var store: Store
    @Environment(\.dismiss) private var dismiss
    @StateObject private var m = WelcomeModel()
    @State private var step: Int
    @FocusState private var focusedAnswer: String?   // step 4: Return moves to the next question instead of finishing
    private let check: Bool                          // false: no model check (the --render-welcome test)
    static let titles = ["Claude login", "Your name", "Plugins", "About you", "Done"]
    init(step: Int = 0, check: Bool = true) { _step = State(initialValue: step); self.check = check }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            VStack(alignment: .leading, spacing: 6) {
                Text("Welcome to Claude Dashboard").font(.title2.weight(.bold))
                Text("Step \(step + 1) of \(Self.titles.count): \(Self.titles[step])").font(.subheadline).foregroundColor(.secondary)
                HStack(spacing: 4) {
                    ForEach(0..<Self.titles.count, id: \.self) { i in
                        Capsule().fill(i <= step ? Color.accentColor : Color.primary.opacity(0.12)).frame(height: 4)
                    }
                }.padding(.top, 4)
            }
            .padding([.horizontal, .top], 22).padding(.bottom, 14)
            ScrollView {
                VStack(alignment: .leading, spacing: 12) { content }
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 22).padding(.vertical, 4)
            }
            Divider()
            HStack {
                if step > 0 { Button("Back") { step -= 1 }.disabled(m.saving) }
                if step == 0 {
                    Button("Skip setup") { m.save(everything: false) { ok in if ok { store.refresh(); dismiss() } } }
                        .help("You can run it any time from Settings.")
                }
                Spacer()
                if step == 3 { Button("Skip") { m.answers = [:]; step = 4 } }
                if step < 4 {
                    // no Return shortcut on the questions step: Return there moves between answers (questionsStep)
                    Button("Next") { step += 1 }.keyboardShortcut(step == 3 ? nil : KeyboardShortcut.defaultAction)
                        .disabled(step == 1 && !m.nameError.isEmpty)   // not held up by the login check: a slow one can take a minute or two
                } else {
                    Button(m.saving ? "Saving…" : "Finish") {
                        m.save(everything: true) { ok in if ok { store.refresh(); dismiss() } }
                    }.keyboardShortcut(.defaultAction).disabled(m.saving)
                }
            }
            .padding(16)
        }
        .frame(width: 540, height: 560)
        .interactiveDismissDisabled()
        .onAppear { if !m.loaded && !m.checking { m.load(check: check) } }
    }

    @ViewBuilder private var content: some View {
        switch step {
        case 0: loginStep
        case 1: nameStep
        case 2: pluginsStep
        case 3: questionsStep
        default: doneStep
        }
    }

    private func note(_ s: String) -> some View {
        Text(s).font(.callout).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
    }

    @ViewBuilder private var loginStep: some View {
        note("Two minutes and you're set. You can change all of this later in Settings.")
        if m.checking || !m.loaded && m.error.isEmpty {
            HStack(spacing: 8) { ProgressView().controlSize(.small); Text("Checking your Claude login…") }.padding(.top, 6)
        } else if m.login == "ok" {
            Label("You're signed in to Claude.", systemImage: "checkmark.circle.fill").foregroundColor(.green).font(.headline).padding(.top, 6)
            if m.models.isEmpty { note("Your models haven't been checked yet. Settings > Models > Check again does that.") }
            else { note("Models you can use: " + m.models.joined(separator: ", ") + ".") }
        } else if m.login == "unknown" {   // the check itself couldn't run: not the same as signed out
            Label("Couldn't check. Is Claude Code installed?", systemImage: "questionmark.circle.fill").foregroundColor(.orange).font(.headline).padding(.top, 6)
            note("Open Terminal and type claude. If that says command not found, install Claude Code first (claude.com/claude-code). Then come back here and click Check again.")
            HStack {
                Button("Open Terminal") { NSWorkspace.shared.open(URL(fileURLWithPath: "/System/Applications/Utilities/Terminal.app")) }
                Button("Check again") { m.load(force: true, check: check) }
            }
        } else {
            Label("Claude isn't signed in yet.", systemImage: "exclamationmark.triangle.fill").foregroundColor(.orange).font(.headline).padding(.top, 6)
            note("Open Terminal, type claude and press Return, then follow the steps to sign in. Come back here and click Check again.")
            HStack {
                Button("Open Terminal") { NSWorkspace.shared.open(URL(fileURLWithPath: "/System/Applications/Utilities/Terminal.app")) }
                Button("Check again") { m.load(force: true, check: check) }
            }
        }
        if !m.error.isEmpty { Text(m.error).font(.caption).foregroundColor(.red) }
    }

    @ViewBuilder private var nameStep: some View {
        Text("What should Claude call you?").font(.headline)
        TextField("Your name", text: $m.name).textFieldStyle(.roundedBorder)
        TextField("Pronouns (optional), like she/her or they/them", text: $m.pronouns).textFieldStyle(.roundedBorder)
        note("\(store.snap.mainName), \(store.snap.devName) and every Worker use this name. Leave it empty and \(store.snap.mainName) will ask.")
        if !m.nameError.isEmpty { Text(m.nameError).font(.caption).foregroundColor(.red) }
    }

    @ViewBuilder private var pluginsStep: some View {
        note("Plugins add helpers and folders for one kind of work. Add or remove them any time on the Plugins page.")
        ForEach(m.plugins) { p in
            Toggle(isOn: Binding(get: { m.picked.contains(p.id) },
                                 set: { on in if on { m.picked.insert(p.id) } else { m.picked.remove(p.id) } })) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(p.name).font(.body.weight(.semibold))
                    Text(p.available ? p.about : p.why).font(.caption).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                }
            }
            .toggleStyle(.checkbox).disabled(!p.available && !m.picked.contains(p.id))
        }
        if m.plugins.isEmpty && m.loaded { note("No plugins are installed.") }
    }

    @ViewBuilder private var questionsStep: some View {
        note("All optional. Your answers go in About me.md in the You folder of your Context folder, which every agent reads.")
        ForEach(m.questions) { q in
            VStack(alignment: .leading, spacing: 4) {
                Text(q.question).font(.body.weight(.semibold))
                TextField(q.hint, text: Binding(get: { m.answers[q.id] ?? "" }, set: { m.answers[q.id] = $0 }), axis: .vertical)
                    .lineLimit(1...3).textFieldStyle(.roundedBorder)
                    .focused($focusedAnswer, equals: q.id)
                    .onSubmit {   // Return: on to the next question (the last one just leaves the field); Next is a click
                        let ids = m.questions.map(\.id)
                        if let i = ids.firstIndex(of: q.id) { focusedAnswer = i + 1 < ids.count ? ids[i + 1] : nil }
                    }
            }
        }
    }

    @ViewBuilder private var doneStep: some View {
        Text(m.name.trimmingCharacters(in: .whitespaces).isEmpty ? "You're set." : "You're set, \(m.name.trimmingCharacters(in: .whitespaces)).")
            .font(.headline)
        note("Your Context folder is on the Desktop. Drop a few samples of your own work into its folders, then click Learn on the Context tab, so Claude matches your style.")
        note("To start, type claude in Terminal to open \(store.snap.mainName), or drop files on the Agents tab.")
        note("Quick Start (the ? button) has the rest.")
        if !m.error.isEmpty { Text(m.error).font(.caption).foregroundColor(.red).fixedSize(horizontal: false, vertical: true) }
    }
}
