// The Usage tab: stat tiles and charts.
// Part of Claude Dashboard (app/Sources/); build with `bash app/build.sh`.
import AppKit
import SwiftUI
import UniformTypeIdentifiers
import Charts
import PDFKit
import CryptoKit
import UserNotifications

struct StatTile: View {
    let title: String; let cost: Double; let toks: Int
    var body: some View {
        Card {
            VStack(alignment: .leading, spacing: 4) {
                Text(title).font(.caption).foregroundColor(.secondary)
                Text(money(cost)).font(.title2.weight(.semibold).monospacedDigit())
                Text("\(tokens(toks)) tokens").font(.caption2).foregroundColor(.secondary)
            }
        }
    }
}

/// Daily spend, last 14 days: one series, so one hue and no legend; thin bars, rounded tops, hover tooltip per bar.
struct DayChart: View {
    let days: [DayBar]
    @State private var hover: String?
    var body: some View {
        let maxV = max(days.map(\.cost).max() ?? 0, 0.01)
        VStack(alignment: .leading, spacing: 6) {
            HStack(alignment: .bottom, spacing: 6) {
                ForEach(days) { d in
                    VStack(spacing: 4) {
                        Text(hover == d.id ? money(d.cost) : " ").font(.caption2.monospacedDigit()).foregroundColor(.primary)
                        UnevenRoundedBars(height: CGFloat(d.cost / maxV) * 120, highlighted: hover == d.id)
                        Text(String(d.label.prefix(3))).font(.caption2).foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity)
                    .contentShape(Rectangle())
                    .onHover { hover = $0 ? d.id : (hover == d.id ? nil : hover) }
                    .help("\(d.label): \(money(d.cost)) · \(tokens(d.tokens)) tokens")
                }
            }
            .frame(height: 160, alignment: .bottom)
            Divider().opacity(0.5)
        }
    }
}

/// Usage chart: Bar | Line on top, range buttons along the bottom. One series ($ per period), so one hue, no legend;
/// hover shows a crosshair and the exact value.
struct UsageChart: View {
    let series: [String: [ChartPoint]]
    @AppStorage("usageChartKind") private var kind = "bar"
    @AppStorage("usageChartRange") private var range = "14D"
    @State private var hover: Int?
    static let ranges: [(String, String)] = [("1D", "Past day"), ("7D", "7 days"), ("14D", "14 days"), ("1M", "Past month"),
                                             ("3M", "3 months"), ("6M", "6 months"), ("1Y", "Past year"), ("3Y", "3 years")]
    var body: some View {
        let pts = series[range] ?? []
        let total = pts.reduce(0) { $0 + $1.cost }, toks = pts.reduce(0) { $0 + $1.tokens }
        let every = max(1, pts.count / 8)  // about 8 axis labels whatever the range
        let tint = Color(hex: "#4A90D9")
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(money(total)).font(.title2.weight(.semibold).monospacedDigit())
                    Text("\(tokens(toks)) tokens · \(Self.ranges.first { $0.0 == range }?.1.lowercased() ?? "")")
                        .font(.caption).foregroundColor(.secondary)
                }
                Spacer()
                Picker("", selection: $kind) { Text("Bar").tag("bar"); Text("Line").tag("line") }
                    .pickerStyle(.segmented).labelsHidden().frame(width: 140)
            }
            Chart {
                ForEach(pts) { p in
                    if kind == "line" {
                        LineMark(x: .value("Period", p.id), y: .value("Spend", p.cost))
                            .lineStyle(StrokeStyle(lineWidth: 2)).foregroundStyle(tint).interpolationMethod(.monotone)
                        AreaMark(x: .value("Period", p.id), y: .value("Spend", p.cost))
                            .foregroundStyle(tint.opacity(0.12)).interpolationMethod(.monotone)
                    } else {
                        BarMark(x: .value("Period", p.id), y: .value("Spend", p.cost),
                                width: .fixed(max(3, min(26, 720 / CGFloat(max(pts.count, 1)) * 0.6))))
                            .foregroundStyle(tint.opacity(hover == nil || hover == p.id ? 1 : 0.55))
                            .cornerRadius(4)
                    }
                }
                if let h = hover, h < pts.count {
                    RuleMark(x: .value("Period", h)).foregroundStyle(Color.secondary.opacity(0.35))
                    if kind == "line" {
                        PointMark(x: .value("Period", h), y: .value("Spend", pts[h].cost)).symbolSize(70).foregroundStyle(tint)
                    }
                }
            }
            .chartXScale(domain: -0.5...(Double(max(pts.count, 1)) - 0.5))
            .chartXAxis {
                AxisMarks(values: Array(stride(from: 0, to: pts.count, by: every))) { v in
                    AxisValueLabel { if let i = v.as(Int.self), i < pts.count { Text(pts[i].label).font(.caption2) } }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading) { v in
                    AxisGridLine().foregroundStyle(Color.secondary.opacity(0.15))
                    AxisValueLabel { if let d = v.as(Double.self) { Text(money(d)).font(.caption2) } }
                }
            }
            .chartOverlay { proxy in
                GeometryReader { g in
                    Rectangle().fill(Color.clear).contentShape(Rectangle())
                        .onContinuousHover { phase in
                            switch phase {
                            case .active(let loc):
                                let x = loc.x - g[proxy.plotAreaFrame].origin.x
                                if let v: Double = proxy.value(atX: x) { hover = min(max(Int(v.rounded()), 0), max(pts.count - 1, 0)) }
                            case .ended: hover = nil
                            }
                        }
                }
            }
            .frame(height: 210)
            .overlay(alignment: .topTrailing) {
                if let h = hover, h < pts.count {
                    VStack(alignment: .trailing, spacing: 2) {
                        Text(pts[h].full).font(.caption.weight(.semibold))
                        Text("\(money(pts[h].cost)) · \(tokens(pts[h].tokens)) tokens").font(.caption.monospacedDigit()).foregroundColor(.secondary)
                    }
                    .padding(8).background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .windowBackgroundColor).opacity(0.95)))
                    .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.primary.opacity(0.1)))
                }
            }
            Picker("", selection: $range) { ForEach(Self.ranges, id: \.0) { Text($0.1).tag($0.0) } }
                .pickerStyle(.segmented).labelsHidden()
        }
    }
}

/// One row of `conductor usage --by-plugin --json`: a plugin's Workers (or Bob's or Steve's own sessions) over 7 days.
struct PluginCost: Identifiable {
    let id, name: String; let cost, saved: Double; let tokens, workers: Int
    /// Runs on the poll queue (Store.loadUsage).
    static func load() -> [PluginCost] {
        guard let j = (try? JSONSerialization.jsonObject(with: runCLI(["usage", "--by-plugin", "--days", "7", "--json"]))) as? J else { return [] }
        return ((j["groups"] as? [J]) ?? []).map {
            PluginCost(id: $0.s("id"), name: $0.s("name"), cost: $0.d("cost") ?? 0, saved: $0.d("saved") ?? 0,
                       tokens: $0.i("tokens") ?? 0, workers: $0.i("workers") ?? 0)
        }
    }
}

/// "By plugin (7 days)": one bar per plugin, sorted by cost. One series, so one hue and no legend.
struct PluginCostCard: View {
    let rows: [PluginCost]
    var body: some View {
        let maxV = max(rows.map(\.cost).max() ?? 0, 0.0001)
        let tint = Color(hex: "#4A90D9")
        Card {
            VStack(alignment: .leading, spacing: 8) {
                if rows.isEmpty { Text("Nothing ran in the last 7 days.").foregroundColor(.secondary) }
                if !rows.isEmpty {
                    HStack {
                        Text("Plugin").frame(width: 150, alignment: .leading)
                        Text("Cost").frame(maxWidth: .infinity, alignment: .leading)
                        Text("Workers").frame(width: 70, alignment: .trailing); Text("Tokens").frame(width: 70, alignment: .trailing)
                        Text("Saved vs Opus").frame(width: 100, alignment: .trailing)
                    }.font(.caption.weight(.semibold)).foregroundColor(.secondary)
                }
                ForEach(rows) { r in
                    HStack {
                        Text(r.name).lineLimit(1).frame(width: 150, alignment: .leading)
                        HStack(spacing: 8) {
                            GeometryReader { g in
                                RoundedRectangle(cornerRadius: 3).fill(tint)
                                    .frame(width: max(2, g.size.width * CGFloat(r.cost / maxV)), height: 10)
                                    .frame(maxHeight: .infinity, alignment: .center)
                            }
                            .frame(height: 14)
                            Text(money(r.cost)).frame(width: 64, alignment: .trailing)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        Text(r.workers > 0 ? "\(r.workers)" : "–").frame(width: 70, alignment: .trailing).foregroundColor(.secondary)
                        Text(tokens(r.tokens)).frame(width: 70, alignment: .trailing).foregroundColor(.secondary)
                        Text(r.saved >= 0.005 ? money(r.saved) : "–").frame(width: 100, alignment: .trailing)
                    }
                    .font(.caption.monospacedDigit())
                    .help("\(r.name): \(money(r.cost)) · \(r.workers) Worker\(r.workers == 1 ? "" : "s") · \(tokens(r.tokens)) tokens")
                }
            }
        }
    }
}

struct UnevenRoundedBars: View {
    let height: CGFloat; let highlighted: Bool
    var body: some View {
        RoundedRectangle(cornerRadius: 4)
            .fill(Color(hex: "#4A90D9").opacity(highlighted ? 1 : 0.8))
            .frame(width: 14, height: max(height, 2))
            .padding(.bottom, -4).clipped()  // square the bottom so the bar sits on the baseline
    }
}

struct UsageView: View {
    @EnvironmentObject var store: Store
    var body: some View {
        let u = store.usage, b = store.snap.budget
        VStack(alignment: .leading, spacing: 16) {
            Card {
                HStack(spacing: 24) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Session limit").font(.caption).foregroundColor(.secondary)
                        Text(b.used.map { "\(Int($0))%" } ?? "–").font(.system(size: 34, weight: .bold).monospacedDigit())
                        Text(b.minutesLeft.map { "resets in \($0 / 60 > 0 ? "\($0 / 60)h " : "")\($0 % 60)m" } ?? "no live reading")
                            .font(.caption).foregroundColor(.secondary)
                    }
                    if let used = b.used {
                        ProgressView(value: min(used, 100), total: 100).tint(b.mode == "conserve" ? .red : b.mode == "burn" ? mainOrange : .blue)
                            .frame(maxWidth: .infinity)  // t60: fills the space the budget notice used to take
                    }
                    Spacer(minLength: 0)  // keeps the mode label at the right edge when there's no live reading (no bar)
                    Text(b.mode.uppercased()).font(.caption.weight(.heavy))  // t60: "x min left … lost at reset" notice removed
                }
            }
            if !u.ledgerFound && u.loaded {
                Text("No usage ledger found. Install the Claude Usage status line, or set usage_ledger_path in config.json.").foregroundColor(.secondary)
            }
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: 5), spacing: 12) {
                ForEach([("This window", "window"), ("Today", "today"), ("This week", "week"), ("This month", "month"), ("This year", "year")], id: \.1) { t in
                    StatTile(title: t.0, cost: u.totals[t.1]?.cost ?? 0, toks: u.totals[t.1]?.tokens ?? 0)
                }
            }
            Text("Spend").font(.title3.weight(.semibold))
            Card { UsageChart(series: u.series) }
            HStack {
                Text("Workers today").font(.title3.weight(.semibold))
                Spacer()
                Text("\(money(u.workersCost)) spent · \(money(u.workersSaved)) saved vs Opus").font(.callout).foregroundColor(.secondary)
            }
            Card {
                VStack(alignment: .leading, spacing: 8) {
                    if u.rows.isEmpty { Text("No Workers yet today.").foregroundColor(.secondary) }
                    if !u.rows.isEmpty {
                        HStack {
                            Text("Worker").frame(width: 190, alignment: .leading); Text("Model").frame(width: 90, alignment: .leading)
                            Text("Task").frame(maxWidth: .infinity, alignment: .leading)
                            Text("Tokens").frame(width: 70, alignment: .trailing); Text("Cost").frame(width: 70, alignment: .trailing)
                            Text("On Opus").frame(width: 70, alignment: .trailing); Text("Saved").frame(width: 70, alignment: .trailing)
                        }.font(.caption.weight(.semibold)).foregroundColor(.secondary)
                    }
                    ForEach(u.rows) { r in
                        HStack {
                            HStack(spacing: 6) { Circle().fill(Color(hex: r.color)).frame(width: 8, height: 8); Text("\(r.wid) · \(r.role)").lineLimit(1) }
                                .frame(width: 190, alignment: .leading)
                            Text(r.model).frame(width: 90, alignment: .leading)
                            Text(r.task).lineLimit(1).foregroundColor(.secondary).frame(maxWidth: .infinity, alignment: .leading)
                            Text(tokens(r.tokens)).frame(width: 70, alignment: .trailing)
                            Text(money(r.cost)).frame(width: 70, alignment: .trailing)
                            Text(money(r.opus)).frame(width: 70, alignment: .trailing).foregroundColor(.secondary)
                            Text(money(r.saved)).frame(width: 70, alignment: .trailing)
                        }.font(.caption.monospacedDigit())
                    }
                }
            }
            HStack {
                Text("By plugin (7 days)").font(.title3.weight(.semibold))
                Spacer()
                if !u.byPlugin.isEmpty {
                    Text("\(money(u.byPlugin.reduce(0) { $0 + $1.cost })) · \(u.byPlugin.reduce(0) { $0 + $1.workers }) Workers · \(money(u.byPlugin.reduce(0) { $0 + $1.saved })) saved vs Opus")
                        .font(.callout).foregroundColor(.secondary)
                }
            }
            PluginCostCard(rows: u.byPlugin)
            if let cc = u.mainCost { Text("\(store.snap.mainName)'s own session so far: \(money(cc))").font(.caption).foregroundColor(.secondary) }
            Text("$ are estimates at Anthropic's public API list prices (the same table as the Claude Usage tool), not what your plan bills.")
                .font(.caption2).foregroundColor(.secondary)
        }
        .onAppear { store.refreshUsageNow() }
    }
}
