// Colors, theme, the sheet enum, and the little Claude figure (also the app icon).
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

// MARK: - Colors

extension Color {
    init(hex: String) {
        let h = hex.trimmingCharacters(in: CharacterSet(charactersIn: "#"))
        let v = UInt64(h, radix: 16) ?? 0x9AA0A6
        self.init(red: Double((v >> 16) & 0xFF) / 255, green: Double((v >> 8) & 0xFF) / 255, blue: Double(v & 0xFF) / 255)
    }
}
// The three figure colors follow Settings (applyTheme runs on every snapshot); these are the fallbacks before the first one.
var mainOrange = Color(hex: "#D97757")
var forestGreen = Color(hex: "#228B22")
var devBlue = Color(hex: "#00A2FF")
let idleGray = Color(hex: "#9AA0A6").opacity(0.45)
var nsOrange = NSColor(srgbRed: 0xD9 / 255.0, green: 0x77 / 255.0, blue: 0x57 / 255.0, alpha: 1)
var nsGreen = NSColor(srgbRed: 0x22 / 255.0, green: 0x8B / 255.0, blue: 0x22 / 255.0, alpha: 1)
var nsBlue = NSColor(srgbRed: 0x00 / 255.0, green: 0xA2 / 255.0, blue: 0xFF / 255.0, alpha: 1)

func nsColor(hex: String) -> NSColor {
    let v = UInt64(hex.trimmingCharacters(in: CharacterSet(charactersIn: "#")), radix: 16) ?? 0x9AA0A6
    return NSColor(srgbRed: CGFloat((v >> 16) & 0xFF) / 255, green: CGFloat((v >> 8) & 0xFF) / 255, blue: CGFloat(v & 0xFF) / 255, alpha: 1)
}
func hexString(_ c: Color) -> String {
    let n = NSColor(c).usingColorSpace(.sRGB) ?? .gray
    return String(format: "#%02X%02X%02X", Int((n.redComponent * 255).rounded()), Int((n.greenComponent * 255).rounded()), Int((n.blueComponent * 255).rounded()))
}
func applyTheme(_ st: AppSettings) {
    mainOrange = Color(hex: st.colors["main"] ?? "#D97757")
    forestGreen = Color(hex: st.colors["worker"] ?? "#228B22")
    nsOrange = nsColor(hex: st.colors["main"] ?? "#D97757")
    nsGreen = nsColor(hex: st.colors["worker"] ?? "#228B22")
    devBlue = Color(hex: st.colors["dev"] ?? "#00A2FF")
    nsBlue = nsColor(hex: st.colors["dev"] ?? "#00A2FF")
}

enum AppSheet: Identifiable, Hashable {
    case settings, quickStart, welcome, plugins
    case changes(wid: String, role: String)   // a Worker's Changes sheet (WorkerChanges.swift), shown from the window so a tab switch can't close it
    var id: Int { hashValue }
}

// MARK: - The little Claude figure (from Claude Code's welcome banner), drawn as pixels

enum Clawd {
    static let width = 18, height = 5
    /// Filled cells per row. Row 1's gaps are the eyes. Row 4 is the legs (two frames for a walking step).
    static func rows(frame: Int) -> [[Int]] {
        [Array(3...14),
         [3, 4] + Array(6...11) + [13, 14],
         Array(1...16),
         Array(3...14),
         frame == 0 ? [4, 6, 11, 13] : [3, 5, 12, 14]]
    }
}

struct ClawdView: View {
    var color: Color
    var px: CGFloat = 3          // cell width; cells are twice as tall as wide, like terminal quadrant blocks
    var frame: Int = 0
    var body: some View {
        Canvas { ctx, _ in
            // One path filled once: filling each cell separately left seams, and with a see-through
            // color (idle gray) the overlaps drew darker, so the figure looked crossed with grid lines.
            var path = Path()
            for (r, cols) in Clawd.rows(frame: frame).enumerated() {
                for c in cols {
                    path.addRect(CGRect(x: CGFloat(c) * px, y: CGFloat(r) * px * 2, width: px, height: px * 2))
                }
            }
            ctx.fill(path, with: .color(color))
        }
        .frame(width: CGFloat(Clawd.width) * px, height: CGFloat(Clawd.height) * px * 2)
    }
}

/// App icon: gold figure on a dark rounded square. Used for the Dock (at runtime) and the .icns (build.sh).
func renderIcon(size: CGFloat, bgColor: NSColor? = nil, fgColor: NSColor? = nil) -> NSImage {
    let img = NSImage(size: NSSize(width: size, height: size))
    img.lockFocus()
    let inset = size * 0.1
    let bg = NSBezierPath(roundedRect: NSRect(x: inset, y: inset, width: size - 2 * inset, height: size - 2 * inset),
                          xRadius: size * 0.18, yRadius: size * 0.18)
    (bgColor ?? NSColor(srgbRed: 0.13, green: 0.12, blue: 0.11, alpha: 1)).setFill()
    bg.fill()
    let px = (size - 2 * inset) * 0.75 / CGFloat(Clawd.width)
    let w = px * CGFloat(Clawd.width), h = px * 2 * CGFloat(Clawd.height)
    let ox = (size - w) / 2, oy = (size - h) / 2
    (fgColor ?? NSColor(srgbRed: 0xD4/255.0, green: 0xA7/255.0, blue: 0x2C/255.0, alpha: 1)).setFill()   // gold #D4A72C
    let figure = NSBezierPath()   // one path filled once, so cells meet without seams
    for (r, cols) in Clawd.rows(frame: 0).enumerated() {
        for c in cols {
            // AppKit's origin is bottom-left, so flip rows
            figure.appendRect(NSRect(x: ox + CGFloat(c) * px, y: oy + h - CGFloat(r + 1) * px * 2, width: px, height: px * 2))
        }
    }
    figure.windingRule = .nonZero
    figure.fill()
    img.unlockFocus()
    return img
}
