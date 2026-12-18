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
    var tapIdle = false              // "Idle" is a button too
    var tapWorking = false           // "Working" focuses that session's Terminal
    var tapAll = false               // (t47) every status focuses its Terminal, like clicking the name
    init(status: String, tapIdle: Bool = false, tapWorking: Bool = false, tapAll: Bool = false, onTap: (() -> Void)? = nil) {
        self.status = status; self.tapIdle = tapIdle; self.tapWorking = tapWorking; self.tapAll = tapAll; self.onTap = onTap
    }
    var body: some View {
        if tapAll || status == "waiting" || status == "needs_you" || (tapIdle && status == "idle")
            || (tapWorking && status == "working"), let tap = onTap {
            Button(action: tap) { pill }.buttonStyle(.plain)
                .help("Open its Terminal")
                .onHover { inside in if inside { NSCursor.pointingHand.push() } else { NSCursor.pop() } }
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

func openExamples(_ path: String) { NSWorkspace.shared.open(URL(fileURLWithPath: path)) }
