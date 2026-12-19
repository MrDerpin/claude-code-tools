// AI Check (a plugin window): local AI-writing checkers and their weighted Overall (no model), plus an on-demand Haiku "Deeper look".
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - AI Check tab
// Drop files or paste writing, then run the local AI-writing checkers (app/checkers/run_checks.py) on it.
// Text is extracted here (.docx via AppKit, .pdf via PDFKit, .pptx via app/checkers/extract_pptx.py) and piped to the runner; nothing leaves this Mac.

let aiCheckRunner = toolFolder + "/app/checkers/run_checks.py"

/// Plain text from a dropped file, or an error line saying why it couldn't be read.
func extractText(_ u: URL) -> (text: String?, error: String?) {
    let name = u.lastPathComponent
    switch u.pathExtension.lowercased() {
    case "txt", "md", "markdown", "text":
        if let s = try? String(contentsOf: u, encoding: .utf8) { return (s, nil) }
        if let d = try? Data(contentsOf: u), let s = String(data: d, encoding: .isoLatin1) { return (s, nil) }
        return (nil, "\(name): couldn't read it as text.")
    case "docx":
        if let a = try? NSAttributedString(url: u, options: [.documentType: NSAttributedString.DocumentType.officeOpenXML], documentAttributes: nil) { return (a.string, nil) }
        return (nil, "\(name): couldn't open this Word file.")
    case "pptx":   // slide text in deck order, then each slide's speaker notes (app/checkers/extract_pptx.py, stdlib zip + XML)
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        p.arguments = ["python3", "-I", toolFolder + "/app/checkers/extract_pptx.py", u.path]
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
        p.environment = env
        let out = Pipe(); p.standardOutput = out; p.standardError = FileHandle.nullDevice
        guard (try? p.run()) != nil else { return (nil, "\(name): couldn't start python3 to read it.") }
        let data = out.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
        if p.terminationStatus == 0, let s = String(data: data, encoding: .utf8), !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return (s, nil) }
        return (nil, p.terminationStatus == 0 ? "\(name): no text on these slides." : "\(name): couldn't read this PowerPoint file.")
    case "pdf":
        if let d = PDFDocument(url: u), let s = d.string, !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { return (s, nil) }
        return (nil, "\(name): no text in this PDF (scanned pages have no text layer).")
    default:
        return (nil, "\(name): only .txt, .md, .docx, .pptx and .pdf files.")
    }
}

struct AICheckResult: Identifiable { let id = UUID(); let name: String; let score: Double?; let note: String }
/// Sentence length in words (the runner's "sentence_lengths"). A style signal shown next to the scores, never part of the average.
struct SentenceLengths { let sentences: Int; let mean: Double; let sd: Double; let outsideBy: Int; let outside: Int; let shorter: Int; let longer: Int
    var lines: [String] {
        ["Sentence length (style signal, not a verdict)",
         "Mean: \(String(format: "%.1f", mean)) words · SD: \(String(format: "%.1f", sd)) words · \(sentences) sentences",
         "\(outside) of \(sentences) are \(outsideBy)+ words from the mean (\(shorter) shorter, \(longer) longer)"]
    }
}
/// The runner's "overall" (app/checkers/overall.py): weighted average of the checkers that scored, verdict, top reasons. No model.
struct AICheckOverall { let score: Double; let verdict: String; let level: String; let reasons: [String]; let note: String
    var lines: [String] { ["Overall: \(pct(score)) · \(verdict)"] + reasons.map { "- " + $0 } + [note] }
}
struct AICheckRun { let words: Int; let results: [AICheckResult]; let average: Double?; let median: Double?; var lengths: SentenceLengths? = nil
    var overall: AICheckOverall? = nil; var shares: [String: Double] = [:]; let text: String; var raw = Data() }

/// Runs the checker runner on `text` (blocking; call off the main thread).
func runAIChecks(_ text: String) -> (run: AICheckRun?, error: String?) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/usr/bin/env")
    p.arguments = ["python3", "-I", aiCheckRunner]
    var env = ProcessInfo.processInfo.environment
    env["PATH"] = NSHomeDirectory() + "/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    p.environment = env
    let inp = Pipe(), out = Pipe(), err = Pipe()
    p.standardInput = inp; p.standardOutput = out; p.standardError = err
    do { try p.run() } catch { return (nil, "Couldn't start the checkers (python3 not found).") }
    // stdin is written and stderr drained on their own threads, so a runner that dies early or writes a lot of errors
    // can't leave the app stuck on a full pipe (SIGPIPE is ignored at launch, so a dead reader can't kill the app)
    let payload = text.data(using: .utf8) ?? Data()
    DispatchQueue.global().async { inp.fileHandleForWriting.write(payload); try? inp.fileHandleForWriting.close() }
    var errData = Data(); let errDone = DispatchSemaphore(value: 0)
    DispatchQueue.global().async { errData = err.fileHandleForReading.readDataToEndOfFile(); errDone.signal() }
    let data = out.fileHandleForReading.readDataToEndOfFile()
    errDone.wait()
    let e = String(data: errData, encoding: .utf8) ?? ""
    p.waitUntilExit()
    guard p.terminationStatus == 0, let j = try? JSONSerialization.jsonObject(with: data) as? J else {
        return (nil, "The checkers failed: " + (e.split(separator: "\n").last.map(String.init) ?? "no output"))
    }
    let rs = (j["results"] as? [J] ?? []).map { AICheckResult(name: $0.s("name"), score: $0.d("score"), note: $0.s("note")) }
    let sl = (j["sentence_lengths"] as? J).flatMap { x -> SentenceLengths? in
        guard let n = x.i("sentences"), let m = x.d("mean"), let sd = x.d("sd") else { return nil }
        return SentenceLengths(sentences: n, mean: m, sd: sd, outsideBy: x.i("outside_by") ?? 0, outside: x.i("outside") ?? 0, shorter: x.i("shorter") ?? 0, longer: x.i("longer") ?? 0)
    }
    let o = j["overall"] as? J
    let ov = o.flatMap { x -> AICheckOverall? in
        guard let sc = x.d("score") else { return nil }
        return AICheckOverall(score: sc, verdict: x.s("verdict"), level: x.s("level"), reasons: x["reasons"] as? [String] ?? [], note: x.s("note"))
    }
    var shares: [String: Double] = [:]   // checker name -> its share of the Overall
    for w in (o?["weights"] as? [J] ?? []) { if let sh = w.d("share") { shares[w.s("name")] = sh } }
    return (AICheckRun(words: j.i("words") ?? 0, results: rs, average: j.d("average"), median: j.d("median"), lengths: sl,
                       overall: ov, shares: shares, text: text, raw: data), nil)
}

func pct(_ v: Double) -> String { String(format: "%.2f%%", v) }

/// Kept outside the view so the text and results survive switching tabs.
final class AICheckModel: ObservableObject {
    static let shared = AICheckModel()
    @Published var text = ""
    @Published var files: [String] = []
    @Published var problems: [String] = []
    @Published var running = false
    @Published var run: AICheckRun?
    @Published var error = ""
    @Published var synthId = ""        // the Deeper look (ai-synthesis) Worker for the latest run, only after the button is clicked
    @Published var synthError = ""
    @Published var synthStarting = false
    @Published var synthNote = ""          // gray line above a reused Deeper look
    private var reports: [String: String] = [:]

    /// Deeper look (Haiku), only when its button is clicked, never automatic. Saves the run to state/aicheck/<time>/
    /// (check.json = the runner's output with each checker's reasons and the Overall, text.txt) and starts an ai-synthesis
    /// Worker there (plugins/ai-check/playbooks/ai-synthesis, Haiku). Its report is the Deeper look box.
    /// The same text as an earlier Deeper look reuses that report (no Worker) unless `force`. Keeps the 20 newest run folders.
    func startSynthesis(_ r: AICheckRun, force: Bool = false) {
        let old = synthId
        synthId = ""; synthError = ""; synthNote = ""; synthStarting = true
        DispatchQueue.global(qos: .userInitiated).async {
            let root = toolFolder + "/state/aicheck"
            let fm = FileManager.default
            let sha = SHA256.hash(data: Data(r.text.utf8)).map { String(format: "%02x", $0) }.joined()
            let indexPath = root + "/synth-index.json"   // sha256 of text.txt -> {id, stamp} of the run that got a Synthesis
            var index = ((try? Data(contentsOf: URL(fileURLWithPath: indexPath))).flatMap { try? JSONSerialization.jsonObject(with: $0) }) as? [String: [String: String]] ?? [:]
            // (1) Same text as an earlier run whose report still exists: show that Synthesis, no Worker.
            if !force, let e = index[sha], let eid = e["id"], !eid.isEmpty, fm.fileExists(atPath: toolFolder + "/state/results/\(eid).md") {
                let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"
                var when = e["stamp"] ?? "an earlier time"
                if let d = f.date(from: when) { let o = DateFormatter(); o.dateFormat = Calendar.current.isDateInToday(d) ? "h:mm a" : "MMM d, h:mm a"; when = o.string(from: d) }
                if !old.isEmpty && old != eid { runCLI(["kill", old]) }
                DispatchQueue.main.async {
                    self.synthStarting = false; self.synthId = eid
                    self.synthNote = "Same text as the run at \(when), reusing its Deeper look (no new Worker)."
                }
                return
            }
            if !old.isEmpty { runCLI(["kill", old]) }
            let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"
            let stamp = f.string(from: Date())
            let dir = root + "/" + stamp
            try? fm.createDirectory(atPath: dir, withIntermediateDirectories: true)
            try? r.raw.write(to: URL(fileURLWithPath: dir + "/check.json"))
            try? r.text.write(toFile: dir + "/text.txt", atomically: true, encoding: .utf8)
            if let all = try? fm.contentsOfDirectory(atPath: root) { for o in all.sorted().filter({ $0.first?.isNumber == true }).dropLast(20) { try? fm.removeItem(atPath: root + "/" + o) } }
            let res = runCLIResult(["spawn", "ai-synthesis", "Write the Synthesis for the AI Check run in this folder (check.json, text.txt). Follow your playbook. Don't edit any file.", "--dir", dir])
            let out = String(data: res.out, encoding: .utf8) ?? ""
            let id = out.range(of: "Spawned (w\\d+)", options: .regularExpression).map { String(out[$0].dropFirst(8)) } ?? ""
            if !id.isEmpty {
                index[sha] = ["id": id, "stamp": stamp]
                if let d = try? JSONSerialization.data(withJSONObject: index) { try? d.write(to: URL(fileURLWithPath: indexPath)) }
            }
            DispatchQueue.main.async {
                self.synthStarting = false
                if id.isEmpty { self.synthError = "Couldn't start the Deeper look Worker. " + (res.err.isEmpty ? out : res.err).trimmingCharacters(in: .whitespacesAndNewlines) }
                else { self.synthId = id }
            }
        }
    }
    /// The Worker's report once it exists (read once, then cached).
    private var missedAt: [String: Date] = [:]
    func report(_ id: String) -> String? {
        if let r = reports[id] { return r }
        if let t = missedAt[id], Date().timeIntervalSince(t) < 2 { return nil }   // not there yet: look again at most every 2 s
        guard let r = try? String(contentsOfFile: toolFolder + "/state/results/\(id).md", encoding: .utf8) else { missedAt[id] = Date(); return nil }
        let t = r.trimmingCharacters(in: .whitespacesAndNewlines); reports[id] = t; return t
    }

    /// Appends each file's text to the box (so what gets checked is always visible and editable).
    /// Reading runs off the main thread (a big .docx/.pdf, or python for a .pptx, would freeze the window).
    func add(_ urls: [URL], done: (() -> Void)? = nil) {   // `done` runs on the main thread once the text is in (render test)
        problems = []
        DispatchQueue.global(qos: .userInitiated).async {
            let read = urls.map { ($0, extractText($0)) }
            DispatchQueue.main.async {
                for (u, r) in read {
                    if let t = r.text {
                        let body = t.trimmingCharacters(in: .whitespacesAndNewlines)
                        self.text = self.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? body : self.text + "\n\n" + body
                        if !self.files.contains(u.lastPathComponent) { self.files.append(u.lastPathComponent) }
                    } else if let e = r.error { self.problems.append(e) }
                }
                done?()
            }
        }
    }
    func start() {
        guard !running, !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        let t = text; running = true; error = ""
        DispatchQueue.global(qos: .userInitiated).async {
            let r = runAIChecks(t)
            DispatchQueue.main.async {
                self.running = false
                if let x = r.run { self.run = x; self.dropSynthesis() } else { self.error = r.error ?? "" }
            }
        }
    }
    /// A new run or Clear hides the last run's Deeper look and stops its Worker if it's still going (a finished one is left alone by `kill`).
    func dropSynthesis() {
        let old = synthId
        synthId = ""; synthError = ""; synthNote = ""; synthStarting = false
        if !old.isEmpty { DispatchQueue.global(qos: .utility).async { _ = runCLI(["kill", old]) } }
    }
    func clear() { text = ""; files = []; problems = []; run = nil; error = ""; dropSynthesis() }
    /// The results block as plain text, in the same layout as the window (Overall first).
    func resultLines(_ r: AICheckRun) -> [String] {
        (r.overall.map { $0.lines + [""] } ?? [])
        + r.results.compactMap { x in x.score.map { "\(x.name): \(pct($0))" + (r.shares[x.name].map { " (weight \(Int(($0 * 100).rounded()))%)" } ?? "") } }
        + (r.lengths.map { [""] + $0.lines } ?? [])
    }
}

struct AICheckView: View {
    @ObservedObject var m = AICheckModel.shared
    @EnvironmentObject var store: Store
    @State private var hovering = false
    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .top, spacing: 16) {
                VStack(spacing: 10) {
                    Spacer()
                    Image(systemName: "doc.text.magnifyingglass").font(.system(size: 34)).foregroundColor(hovering ? mainOrange : .secondary)
                    Text("Drop files here").font(.headline)
                    Text(".txt  .md  .docx  .pptx  .pdf").font(.caption).foregroundColor(.secondary)
                    Button("Choose File…") {
                        let panel = NSOpenPanel(); panel.allowsMultipleSelection = true
                        panel.allowedContentTypes = ["txt", "md", "docx", "pptx", "pdf"].compactMap { UTType(filenameExtension: $0) }
                        if panel.runModal() == .OK { m.add(panel.urls) }
                    }.controlSize(.small)
                    if !m.files.isEmpty {
                        Text("Loaded: " + m.files.joined(separator: ", ")).font(.caption).foregroundColor(.secondary)
                            .lineLimit(3).multilineTextAlignment(.center).padding(.horizontal, 8)
                    }
                    Spacer()
                }
                .frame(width: 240, height: 260)
                .background(RoundedRectangle(cornerRadius: 12).fill(hovering ? mainOrange.opacity(0.08) : Color(nsColor: .controlBackgroundColor)))
                .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(style: StrokeStyle(lineWidth: 1.5, dash: [6, 4]))
                    .foregroundColor(hovering ? mainOrange : .secondary.opacity(0.5)))
                .onDrop(of: [UTType.fileURL], isTargeted: $hovering) { providers in
                    let group = DispatchGroup(); var urls: [URL] = []
                    for p in providers {
                        group.enter()
                        _ = p.loadObject(ofClass: URL.self) { url, _ in if let u = url { DispatchQueue.main.async { urls.append(u) } }; group.leave() }
                    }
                    group.notify(queue: .main) { m.add(urls) }
                    return true
                }

                ZStack(alignment: .topLeading) {
                    TextEditor(text: $m.text).font(.body).frame(height: 260)
                        .scrollContentBackground(.hidden).padding(6)
                        .background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .textBackgroundColor)))
                        .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.primary.opacity(0.12)))
                    if m.text.isEmpty {
                        Text("Paste your writing here").foregroundColor(.secondary.opacity(0.7))
                            .padding(.horizontal, 11).padding(.vertical, 14).allowsHitTesting(false)
                    }
                }
            }
            ForEach(m.problems, id: \.self) { Text($0).font(.caption).foregroundColor(.orange) }
            HStack(spacing: 10) {
                let words = m.text.split(whereSeparator: { $0.isWhitespace || $0.isNewline }).count
                Text("\(words) words · checkers run on this Mac only").font(.caption).foregroundColor(.secondary)
                Spacer()
                if m.running { ProgressView().controlSize(.small) }
                Button("Clear") { m.clear() }.disabled(m.text.isEmpty && m.run == nil && m.files.isEmpty)
                Button("Run Checks") { m.start() }
                    .buttonStyle(.borderedProminent).tint(mainOrange)
                    .disabled(m.running || m.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
            if !m.error.isEmpty { Text(m.error).font(.callout).foregroundColor(.red) }
            if let r = m.run {
                AICheckResults(r: r, stale: r.text != m.text, lines: m.resultLines(r))
                overallCard(r)
            }
            if m.run != nil && (m.synthStarting || !m.synthId.isEmpty || !m.synthError.isEmpty) { synthesisBox }
        }
    }

    /// The Overall card: the runner's weighted average, verdict and top reasons (computed with the checkers, no model),
    /// plus the optional Deeper look (Haiku) button.
    func overallCard(_ r: AICheckRun) -> some View {
        let busy = m.synthStarting || (!m.synthId.isEmpty && (store.snap.workers.first { $0.id == m.synthId }?.live ?? false))
        return VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("Overall").font(.title3.weight(.semibold))
                Spacer()
                if r.overall != nil {
                    Button("Deeper look (Haiku)") { m.startSynthesis(r) }.controlSize(.small)
                        .disabled(busy || r.text != m.text)
                        .help("Optional. A Haiku Worker reads the checker reasons, your text and context/writing/NOTES.md and says what to act on. Sends the text to Claude (about $0.01). Never runs on its own.")
                }
            }
            Card {
                VStack(alignment: .leading, spacing: 8) {
                    if let o = r.overall {
                        HStack(alignment: .firstTextBaseline, spacing: 12) {
                            Text(pct(o.score)).font(.system(.title, design: .monospaced).weight(.bold))
                            Text(o.verdict).font(.title3.weight(.semibold)).foregroundColor(verdictColor(o.level))
                        }
                        if o.reasons.isEmpty { Text("No specific patterns stood out.").foregroundColor(.secondary) }
                        ForEach(Array(o.reasons.enumerated()), id: \.offset) { _, x in
                            HStack(alignment: .firstTextBaseline, spacing: 6) {
                                Text("•").foregroundColor(.secondary)
                                Text(x).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                            }
                        }
                        Text(o.note).font(.caption).foregroundColor(.secondary)
                    } else {
                        Text("No checker could score this text, so there's no Overall.").foregroundColor(.secondary)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }
    func verdictColor(_ level: String) -> Color { level == "strong" ? .red : level == "some" ? .orange : .green }

    /// The Deeper look box: the ai-synthesis Worker's report, or where it is.
    var synthesisBox: some View {
        let w = store.snap.workers.first { $0.id == m.synthId }
        // a just-spawned Worker isn't in the feed yet: that's "starting", not "gone" (unless its report is already there)
        let done = !m.synthId.isEmpty && (w.map { !$0.live } ?? (m.report(m.synthId) != nil))
        let rep = done ? m.report(m.synthId) : nil
        return VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("Deeper look").font(.title3.weight(.semibold))
                Spacer()
                if let w = w, w.cost > 0 { Text("\(w.id) · \(w.model) · \(money(w.cost))").font(.caption).foregroundColor(.secondary) }
            }
            Card {
                VStack(alignment: .leading, spacing: 6) {
                    if !m.synthError.isEmpty { Text(m.synthError).font(.callout).foregroundColor(.orange) }
                    else if let rep = rep {
                        if !m.synthNote.isEmpty { Text(m.synthNote).font(.caption).foregroundColor(.secondary) }
                        MarkdownBlock(text: rep)
                    }
                    else if done { Text("The Deeper look Worker \(m.synthId) stopped without writing a report (\(w?.status ?? "gone")).").foregroundColor(.secondary) }
                    else {
                        HStack(spacing: 8) {
                            ProgressView().controlSize(.small)
                            Text(m.synthStarting ? "Starting the Deeper look Worker…" : "\(m.synthId) is writing the Deeper look" + ((w?.activity ?? "").isEmpty ? "…" : " · " + (w?.activity ?? "")))
                                .foregroundColor(.secondary).lineLimit(1)
                        }
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }
}

struct AICheckResults: View {
    let r: AICheckRun; let stale: Bool; let lines: [String]
    var body: some View {
        let left = r.results.filter { $0.score == nil }
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("Results").font(.title3.weight(.semibold))
                if stale { Text("text changed since this run").font(.caption).foregroundColor(.secondary) }
                Spacer()
                Button("Copy") {   // Overall, then each checker, then sentence length
                    NSPasteboard.general.clearContents(); NSPasteboard.general.setString(lines.joined(separator: "\n"), forType: .string)
                }.controlSize(.small).disabled(lines.isEmpty)
            }
            Card {
                VStack(alignment: .leading, spacing: 6) {
                    if r.results.allSatisfy({ $0.score == nil }) {
                        Text("No checker could score this text.").foregroundColor(.secondary)
                    } else {
                        Text("Each checker (weight in the Overall)").font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    }
                    ForEach(r.results.filter { $0.score != nil }) { x in
                        Text("\(x.name): \(pct(x.score!))" + (r.shares[x.name].map { "  (weight \(Int(($0 * 100).rounded()))%)" } ?? ""))
                            .font(.system(.body, design: .monospaced)).textSelection(.enabled).help(x.note)
                    }
                    if let sl = r.lengths {
                        Divider().padding(.vertical, 4)
                        let l = sl.lines
                        Text(l[0]).font(.caption.weight(.semibold)).foregroundColor(.secondary)
                        ForEach(l.dropFirst(), id: \.self) { Text($0).font(.system(.body, design: .monospaced)).textSelection(.enabled) }
                            .help("How much sentence length varies, in words. Headings and short labels are skipped. It isn't a checker and isn't in the average; compare it with how you normally write, not with a target.")
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            ForEach(left) { x in Text("Left out: \(x.name), \(x.note)").font(.caption).foregroundColor(.secondary) }
            Text("Scores are each checker's own pattern-based estimate, not proof of who wrote the text. The Overall below weights them by how reliable each is and how much of the text it could score.").font(.caption2).foregroundColor(.secondary)
        }
    }
}
