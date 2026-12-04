import SwiftUI

/// CodexBar-inspired Canvas usage progress bar.
///
/// Drawn inside a single SwiftUI `Canvas` (Core Graphics backed, avoiding RenderBox/Metal
/// compositing overhead on macOS 26), supporting:
/// - Rounded pill track & semantic fill
/// - Expected pace tick marker (CodexBar-style elapsed window pace indicator)
/// - Quota warning threshold notch (e.g., 70% / 90%)
public struct CodexBarUsageBar: View {
    public let percent: Double
    public let tint: Color
    public let pacePercent: Double?
    public let warningMarkerPercents: [Double]
    public let height: CGFloat

    @Environment(\.colorScheme) private var colorScheme

    public init(
        percent: Double,
        tint: Color,
        pacePercent: Double? = nil,
        warningMarkerPercents: [Double] = [70, 90],
        height: CGFloat = 7
    ) {
        self.percent = percent
        self.tint = tint
        self.pacePercent = pacePercent
        self.warningMarkerPercents = warningMarkerPercents
        self.height = height
    }

    private var clampedPercent: Double {
        min(100, max(0, percent))
    }

    public var body: some View {
        Canvas { context, size in
            let rect = CGRect(origin: .zero, size: size)
            let radius = size.height / 2
            let cornerSize = CGSize(width: radius, height: radius)

            // 1. Frosted track
            let trackColor = colorScheme == .dark
                ? Color.white.opacity(0.13)
                : Color.black.opacity(0.10)
            let trackPath = Path(roundedRect: rect, cornerSize: cornerSize)
            context.fill(trackPath, with: .color(trackColor))

            // 2. Semantic fill bar
            let fillWidth = size.width * clampedPercent / 100.0
            if fillWidth > 0.5 {
                let clampedWidth = max(size.height, min(fillWidth, size.width))
                let fillRect = CGRect(x: 0, y: 0, width: clampedWidth, height: size.height)
                let fillPath = Path(roundedRect: fillRect, cornerSize: cornerSize)
                context.fill(fillPath, with: .color(tint))
            }

            // 3. Subtle warning threshold hairline notches
            for marker in warningMarkerPercents where marker > 0 && marker < 100 {
                let x = size.width * marker / 100.0
                let tickRect = CGRect(x: x - 0.5, y: 0.5, width: 1, height: max(1, size.height - 1))
                context.fill(
                    Path(tickRect),
                    with: .color(colorScheme == .dark ? Color.white.opacity(0.24) : Color.black.opacity(0.18))
                )
            }

            // 4. CodexBar pace indicator pin (expected usage at current elapsed window time)
            if let pacePercent {
                let clampedPace = min(100, max(0, pacePercent))
                let px = min(max(2, size.width * clampedPace / 100.0), size.width - 2)
                let haloRect = CGRect(x: px - 2, y: 0, width: 4, height: size.height)
                context.fill(
                    Path(roundedRect: haloRect, cornerRadius: 2),
                    with: .color(colorScheme == .dark ? Color.black.opacity(0.55) : Color.white.opacity(0.75))
                )
                let pinRect = CGRect(x: px - 1, y: 0.5, width: 2, height: max(1, size.height - 1))
                context.fill(
                    Path(roundedRect: pinRect, cornerRadius: 1),
                    with: .color(colorScheme == .dark ? Color.white.opacity(0.95) : Color.black.opacity(0.85))
                )
            }
        }
        .frame(height: height)
        .accessibilityValue("\(Int(clampedPercent.rounded()))%")
    }
}

/// Compact provider badge emblem matching CodexBar's clean visual identity.
public struct ProviderMarkBadge: View {
    public let agent: AgentQuotaDTO
    public let size: CGFloat

    public init(agent: AgentQuotaDTO, size: CGFloat = 28) {
        self.agent = agent
        self.size = size
    }

    private var accent: Color {
        AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex)
    }

    private var iconName: String {
        switch agent.agentId {
        case "claude_code": return "sparkles"
        case "codex": return "hexagon.fill"
        case "gemini": return "sparkle"
        case "antigravity": return "triangle.fill"
        case "deepseek_harness": return "water.waves"
        case "copilot": return "chevron.left.forwardslash.chevron.right"
        case "cursor": return "cursorarrow.rays"
        case "openrouter": return "point.3.connected.trianglepath.dotted"
        case "kimi": return "moon.stars.fill"
        default: return "cpu"
        }
    }

    public var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: size * 0.30, style: .continuous)
                .fill(accent.opacity(0.18))
                .overlay(
                    RoundedRectangle(cornerRadius: size * 0.30, style: .continuous)
                        .strokeBorder(accent.opacity(0.35), lineWidth: 1)
                )
            Image(systemName: iconName)
                .font(.system(size: size * 0.44, weight: .semibold))
                .foregroundStyle(accent)
        }
        .frame(width: size, height: size)
    }
}

/// Renders a single CodexBar-style quota window row with title, percent, reset countdown,
/// pace bar, and pace delta badge.
public struct QuotaWindowMetricRow: View {
    public let window: QuotaWindowDTO
    public let displayMode: QuotaDisplayMode
    public let providerAccent: Color
    public let compact: Bool

    public init(
        window: QuotaWindowDTO,
        displayMode: QuotaDisplayMode,
        providerAccent: Color,
        compact: Bool = false
    ) {
        self.window = window
        self.displayMode = displayMode
        self.providerAccent = providerAccent
        self.compact = compact
    }

    private var barTint: Color {
        if window.usedPct >= 90 { return .red }
        if window.usedPct >= 70 { return .orange }
        return providerAccent
    }

    private var displayedValue: Double {
        window.displayedPercent(mode: displayMode)
    }

    private var displayedPace: Double? {
        guard let pace = window.pacePct else { return nil }
        return displayMode == .used ? pace : max(0, min(100, 100 - pace))
    }

    private var paceCaption: String? {
        guard let status = window.paceStatus else { return nil }
        switch status {
        case "projected_exhaust": return "预计提前耗尽"
        case "ahead":
            if let delta = window.paceDeltaPct {
                return String(format: "快于节奏 +%.0f%%", abs(delta))
            }
            return "快于节奏"
        case "behind":
            if let delta = window.paceDeltaPct {
                return String(format: "富余 -%.0f%%", abs(delta))
            }
            return "节奏充裕"
        case "on_track": return "节奏平稳"
        default: return nil
        }
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: compact ? 4 : 6) {
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(window.displayTitle)
                    .font(compact ? .caption.weight(.medium) : .subheadline.weight(.medium))
                    .lineLimit(1)
                Spacer(minLength: 4)
                Text("\(Int(displayedValue.rounded()))% \(displayMode.suffix)")
                    .font((compact ? Font.caption : Font.subheadline).monospacedDigit().weight(.semibold))
                    .foregroundStyle(window.usedPct >= 90 ? .red : .primary)
            }

            CodexBarUsageBar(
                percent: displayedValue,
                tint: barTint,
                pacePercent: displayedPace,
                warningMarkerPercents: displayMode == .used ? [70, 90] : [10, 30],
                height: compact ? 6 : 8
            )

            if !compact {
                HStack(spacing: 8) {
                    let resetText = Formatters.relativeReset(iso: window.resetsAt, fallbackLabel: window.resetLabel)
                    if !resetText.isEmpty {
                        Label(resetText, systemImage: "clock.arrow.circlepath")
                            .font(.caption2)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    if let paceCaption {
                        Text(paceCaption)
                            .font(.caption2.weight(.medium))
                            .foregroundStyle(
                                window.paceStatus == "projected_exhaust" ? .red :
                                    window.paceStatus == "ahead" ? .orange : .secondary
                            )
                    }
                }
            }
        }
    }
}
