// Small views and helpers shared by every screen: Card, StatusPill, time/money/token formatting.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - Dashboard views

func ago(_ t: Double, _ now: Double) -> String {
    let m = Int(max(0, now - t) / 60)
    return m < 1 ? "now" : m < 60 ? "\(m)m" : "\(m / 60)h \(m % 60)m"
}
let clock: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h:mm a"; return f }()

struct Card<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        content
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 12).fill(Color(nsColor: .controlBackgroundColor)))
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.primary.opacity(0.08)))
    }
}

struct StatusPill: View {
    let status: String
    var onTap: (() -> Void)? = nil   // set for sessions in a Terminal: "Needs you" becomes a button that opens it
    var tapAll = false               // (t47) every status focuses its Terminal, like clicking the name
    init(status: String, tapAll: Bool = false, onTap: (() -> Void)? = nil) {
        self.status = status; self.tapAll = tapAll; self.onTap = onTap
    }
    var body: some View {
        if tapAll || status == "waiting" || status == "needs_you", let tap = onTap {
            Button(action: tap) { pill }.buttonStyle(.plain)
                .help("Open its Terminal")
                .handCursor()
        } else { pill }
    }
    @ViewBuilder private var pill: some View {
        let (label, color): (String, Color) = {
            switch status {
            case "working": return ("Working", .green)
            case "idle": return ("Idle", .secondary)
            case "waiting", "needs_you": return ("Needs you", .orange)
            case "starting": return ("Starting", .blue)
            case "done": return ("Done", .teal)
            case "stopped": return ("Stopped", .secondary)
            case "failed": return ("Didn't start", .red)
            case "exited": return ("Exited", .secondary)
            default: return (status.capitalized, .secondary)
            }
        }()
        Text(label).font(.caption.weight(.semibold)).padding(.horizontal, 8).padding(.vertical, 3)
            .background(Capsule().fill(color.opacity(0.15))).foregroundColor(color)
    }
}

/// "Opus 5.5" -> "O5.5", "Sonnet 5.5" -> "S5.5", "Haiku 5.5" -> "H5.5".
func modelTag(_ label: String) -> String {
    let parts = label.split(separator: " ")
    guard let fam = parts.first?.first else { return label }
    return String(fam).uppercased() + (parts.count > 1 ? String(parts[1]) : "")
}

func money(_ v: Double) -> String { v >= 100 ? String(format: "$%.0f", v) : v >= 1 ? String(format: "$%.2f", v) : String(format: "$%.3f", v) }
func tokens(_ n: Int) -> String { n >= 1_000_000 ? String(format: "%.1fM", Double(n) / 1e6) : n >= 1000 ? "\(n / 1000)K" : "\(n)" }

/// The pointing-hand cursor while the mouse is over a view. Pops it again when the view goes away while hovered (a row
/// re-rendering, a tab switch), which a bare push/pop in onHover misses and leaves the hand stuck.
struct HandCursor: ViewModifier {
    @State private var pushed = false
    func body(content: Content) -> some View {
        content
            .onHover { inside in
                if inside && !pushed { NSCursor.pointingHand.push(); pushed = true }
                else if !inside && pushed { NSCursor.pop(); pushed = false }
            }
            .onDisappear { if pushed { NSCursor.pop(); pushed = false } }
    }
}
extension View { func handCursor() -> some View { modifier(HandCursor()) } }

func openExamples(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }

/// The model dropdown on Bob's and Steve's rows (2026-12-18: people have different Claude plans). Shows the live model
/// when the agent is open, else the one in Settings; picking one saves it for the next time that agent opens.
struct ModelMenu: View {
    @EnvironmentObject var store: Store
    let which: String    // "main" or "dev"
    let live: String?    // the open session's model label, nil when closed
    var body: some View {
        let st = store.snap.settings
        let current = which == "main" ? st.mainModel : st.devModel
        let saved = which == "main" ? st.mainModelLabel : st.devModelLabel
        let name = which == "main" ? store.snap.mainName : store.snap.devName
        Menu {
            Section("Model for the next time \(name) opens") {
                ForEach(st.modelChoices, id: \.id) { m in
                    Button { store.actShowingRefusal(["settings", "set", "model." + which, m.id]) } label: {
                        let text = m.usable ? m.label : m.label + " (not on your plan)"
                        if m.id == current { Label(text, systemImage: "checkmark") } else { Text(text) }
                    }.disabled(!m.usable)
                }
            }
        } label: { Text(live ?? (saved.isEmpty ? "Model" : saved)).font(.caption) }
        .menuStyle(.borderlessButton).fixedSize()
        .help(live.map { l in "Running on \(l)" + (l == saved || saved.isEmpty ? "" : "; next time: \(saved)") + ". Click to pick the model for next time." }
              ?? "Click to pick \(name)'s model.")
    }
}

