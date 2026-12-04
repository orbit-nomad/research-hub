import SwiftUI

// MARK: - AppleLiquidGlass System Layer (macOS 26 & iOS 26 Official APIs)
//
// Wraps Apple's official Liquid Glass primitives (`glassEffect(_:in:)`,
// `GlassEffectContainer`, `glassEffectID(_:in:)`, `.buttonStyle(.glass)`,
// `.buttonStyle(.glassProminent)`) with CodexBar-inspired frosted surface
// calibration, specular rim highlights, and Apple WWDC Fluid Interface springs.

public enum AppleLiquidGlass {
    /// Default critically-damped Apple spring (no distracting overshoot).
    public static let fluidSpring = Animation.spring(response: 0.36, dampingFraction: 1.0)
    /// Momentum-aware spring for gesture/pill morphing and tactile selections.
    public static let morphSpring = Animation.spring(response: 0.34, dampingFraction: 0.84)
    /// Fast press response curve.
    public static let pressSpring = Animation.spring(response: 0.20, dampingFraction: 0.92)

    /// CodexBar-aligned provider accent colors.
    public static func providerColor(for agentId: String, hexOverride: String? = nil) -> Color {
        if let hexOverride, let parsed = Color(hexString: hexOverride) {
            return parsed
        }
        switch agentId {
        case "claude_code": return Color(red: 0.85, green: 0.47, blue: 0.34) // Terracotta Amber
        case "codex": return Color(red: 0.24, green: 0.78, blue: 0.56)       // Emerald
        case "gemini": return Color(red: 0.26, green: 0.54, blue: 0.96)      // Gemini Sapphire
        case "antigravity": return Color(red: 0.62, green: 0.45, blue: 0.98) // Violet Prism
        case "deepseek_harness": return Color(red: 0.22, green: 0.72, blue: 0.97) // Glacial Sky
        case "copilot": return Color(red: 0.48, green: 0.56, blue: 0.96)     // Indigo
        case "cursor": return Color(red: 0.20, green: 0.82, blue: 0.80)      // Cyan
        case "openrouter": return Color(red: 0.92, green: 0.58, blue: 0.24)  // Solar Orange
        case "kimi": return Color(red: 0.88, green: 0.42, blue: 0.66)        // Rose Magenta
        default: return .accentColor
        }
    }

    /// Strict semantic telemetry colors (CodexBar & Apple HIG calibrated).
    public static func semanticColor(status: String, usedPct: Double? = nil) -> Color {
        switch status {
        case "exhausted", "critical": return .red
        case "warning": return .orange
        case "ok": return .green
        case "unavailable": return .secondary
        default:
            if let usedPct {
                if usedPct >= 90 { return .red }
                if usedPct >= 70 { return .orange }
                return .green
            }
            return .secondary
        }
    }
}

// MARK: - Ambient Liquid Glass Refraction Field

public struct LiquidGlassAmbientBackdrop: View {
    @Environment(\.colorScheme) private var colorScheme

    public init() {}

    public var body: some View {
        ZStack {
            if colorScheme == .dark {
                Color(red: 0.045, green: 0.050, blue: 0.068)
                RadialGradient(
                    colors: [
                        Color(red: 0.22, green: 0.56, blue: 0.98).opacity(0.18),
                        .clear,
                    ],
                    center: .topLeading,
                    startRadius: 20,
                    endRadius: 560
                )
                RadialGradient(
                    colors: [
                        Color(red: 0.52, green: 0.36, blue: 0.96).opacity(0.14),
                        .clear,
                    ],
                    center: .topTrailing,
                    startRadius: 30,
                    endRadius: 520
                )
                RadialGradient(
                    colors: [
                        Color(red: 0.16, green: 0.72, blue: 0.66).opacity(0.10),
                        .clear,
                    ],
                    center: .bottom,
                    startRadius: 20,
                    endRadius: 620
                )
            } else {
                Color(red: 0.935, green: 0.948, blue: 0.972)
                RadialGradient(
                    colors: [
                        Color(red: 0.38, green: 0.72, blue: 1.0).opacity(0.22),
                        .clear,
                    ],
                    center: .topLeading,
                    startRadius: 20,
                    endRadius: 560
                )
                RadialGradient(
                    colors: [
                        Color(red: 0.68, green: 0.56, blue: 1.0).opacity(0.15),
                        .clear,
                    ],
                    center: .topTrailing,
                    startRadius: 30,
                    endRadius: 520
                )
                RadialGradient(
                    colors: [
                        Color.white.opacity(0.75),
                        .clear,
                    ],
                    center: .bottom,
                    startRadius: 10,
                    endRadius: 600
                )
            }
        }
        .ignoresSafeArea()
    }
}

// MARK: - Official macOS 26 & iOS 26 Glass Surface Modifiers

public extension View {
    /// Applies official macOS 26 / iOS 26 `glassEffect(_:in:)` for rounded glass cards,
    /// with CodexBar-calibrated frosted depth and specular rim.
    @ViewBuilder
    func liquidGlassCard(
        cornerRadius: CGFloat = 20,
        tint: Color? = nil,
        interactive: Bool = false
    ) -> some View {
        if #available(macOS 26.0, iOS 26.0, *) {
            let base: Glass = {
                var glass = Glass.regular
                if let tint {
                    glass = glass.tint(tint.opacity(0.14))
                }
                if interactive {
                    glass = glass.interactive()
                }
                return glass
            }()
            self
                .glassEffect(base, in: .rect(cornerRadius: cornerRadius))
        } else {
            self
                .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: cornerRadius, style: .continuous))
                .overlay(
                    RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
                        .strokeBorder(.primary.opacity(0.10), lineWidth: 1)
                )
        }
    }

    /// Applies official macOS 26 / iOS 26 interactive capsule `glassEffect(.regular.interactive(), in: .capsule)`.
    @ViewBuilder
    func liquidGlassCapsule(
        tint: Color? = nil,
        interactive: Bool = true
    ) -> some View {
        if #available(macOS 26.0, iOS 26.0, *) {
            let base: Glass = {
                var glass = Glass.regular
                if let tint {
                    glass = glass.tint(tint.opacity(0.22))
                }
                if interactive {
                    glass = glass.interactive()
                }
                return glass
            }()
            self.glassEffect(base, in: .capsule)
        } else {
            self
                .background(.regularMaterial, in: Capsule())
                .overlay(Capsule().strokeBorder(.primary.opacity(0.12), lineWidth: 1))
        }
    }

    /// Applies official macOS 26 / iOS 26 `glassEffectID` when available for morphing inside `GlassEffectContainer`.
    @ViewBuilder
    func liquidGlassMorphID(_ id: some Hashable & Sendable, in namespace: Namespace.ID) -> some View {
        if #available(macOS 26.0, iOS 26.0, *) {
            self.glassEffectID(id, in: namespace)
        } else {
            self
        }
    }

    /// Native macOS 26 / iOS 26 glass button style with backwards-compatible fallback.
    @ViewBuilder
    func liquidGlassButton(prominent: Bool = false) -> some View {
        if #available(macOS 26.0, iOS 26.0, *) {
            if prominent {
                self.buttonStyle(.glassProminent)
            } else {
                self.buttonStyle(.glass)
            }
        } else {
            if prominent {
                self.buttonStyle(.borderedProminent)
            } else {
                self.buttonStyle(.bordered)
            }
        }
    }
}

/// Official `GlassEffectContainer` wrapper that groups adjacent Liquid Glass elements
/// so Apple's system compositor merges and refracts them seamlessly as one optical layer.
public struct LiquidGlassGroup<Content: View>: View {
    private let spacing: CGFloat
    private let content: Content

    public init(spacing: CGFloat = 12, @ViewBuilder content: () -> Content) {
        self.spacing = spacing
        self.content = content()
    }

    public var body: some View {
        if #available(macOS 26.0, iOS 26.0, *) {
            GlassEffectContainer(spacing: spacing) {
                content
            }
        } else {
            content
        }
    }
}

// MARK: - Color Hex Helper

public extension Color {
    init?(hexString: String) {
        let cleaned = hexString.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: "#", with: "")
        guard cleaned.count == 6, let value = UInt64(cleaned, radix: 16) else { return nil }
        let r = Double((value & 0xFF0000) >> 16) / 255.0
        let g = Double((value & 0x00FF00) >> 8) / 255.0
        let b = Double(value & 0x0000FF) / 255.0
        self.init(red: r, green: g, blue: b)
    }
}
