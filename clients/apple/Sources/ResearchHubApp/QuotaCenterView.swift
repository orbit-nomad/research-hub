import SwiftUI

/// Multi-AI Quota Center completely modeled after steipete/CodexBar, rendered with
/// macOS 26 & iOS 26 official `glassEffect()` and `GlassEffectContainer`.
public struct QuotaCenterView: View {
    @Bindable var store: ResearchHubStore
    @Namespace private var glassNS
    @State private var selectedGroup: String = "all"

    public init(store: ResearchHubStore) {
        self.store = store
    }

    private var filteredAgents: [AgentQuotaDTO] {
        let base = store.allAgents
        switch selectedGroup {
        case "active":
            return base.filter { $0.detected || !$0.windows.isEmpty || $0.resolvedBalance != nil }
        case "cli":
            return base.filter { ($0.providerGroup ?? "cli") == "cli" }
        case "cloud":
            return base.filter { $0.providerGroup == "cloud" || $0.providerGroup == "api" }
        default:
            return base
        }
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                headerBar

                if store.agentsSnapshot?.paused == true {
                    HStack(spacing: 10) {
                        Image(systemName: "exclamationmark.octagon.fill")
                            .foregroundStyle(.red)
                        Text("自动暂停已触发：\(store.agentsSnapshot?.pauseReason ?? "存在已耗尽的 AI 额度")")
                            .font(.subheadline.weight(.medium))
                        Spacer()
                    }
                    .padding(14)
                    .liquidGlassCard(cornerRadius: 16, tint: .red)
                }

                summaryStrip

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 310, maximum: 480), spacing: 14)],
                    spacing: 14
                ) {
                    ForEach(filteredAgents) { agent in
                        ProviderQuotaCard(
                            agent: agent,
                            displayMode: store.quotaDisplayMode,
                            onRefresh: {
                                Task { await store.refreshAgents(force: true, agentId: agent.agentId) }
                            },
                            onToggleEnabled: { next in
                                store.toggleProviderEnabled(agentId: agent.agentId, enabled: next)
                            }
                        )
                    }
                }
            }
            .padding(20)
        }
        .navigationTitle("多 AI 额度监控")
        .refreshable {
            await store.refreshAgents(force: true)
        }
        .task {
            await store.refreshAgents(force: false)
        }
    }

    private var headerBar: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .center, spacing: 12) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("CodexBar 多 AI 实时额度")
                        .font(.title2.weight(.semibold))
                    Text("支持 Claude Code · Codex · Gemini (Pro / Flash / Lite) · Antigravity · DeepSeek · Copilot · Cursor · OpenRouter · Kimi")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                Spacer()
                LiquidGlassGroup(spacing: 8) {
                    HStack(spacing: 8) {
                        Picker("展示方式", selection: Binding(
                            get: { store.quotaDisplayMode },
                            set: { store.setQuotaDisplayMode($0) }
                        )) {
                            ForEach(QuotaDisplayMode.allCases) { mode in
                                Text(mode.title).tag(mode)
                            }
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 156)

                        Button {
                            Task { await store.refreshAgents(force: true) }
                        } label: {
                            Label(store.isRefreshingQuotas ? "刷新中" : "全部刷新", systemImage: "arrow.clockwise")
                        }
                        .liquidGlassButton(prominent: true)
                        .disabled(store.isRefreshingQuotas)
                    }
                }
            }

            // Filter capsules inside official GlassEffectContainer
            LiquidGlassGroup(spacing: 8) {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach([
                            ("all", "全部提供商"),
                            ("active", "已检测 / 有数据"),
                            ("cli", "本地 CLI / 账号"),
                            ("cloud", "云端 API / 余额"),
                        ], id: \.0) { key, label in
                            let active = selectedGroup == key
                            Button {
                                withAnimation(AppleLiquidGlass.morphSpring) {
                                    selectedGroup = key
                                }
                            } label: {
                                Text(label)
                                    .font(.caption.weight(.medium))
                                    .padding(.horizontal, 12)
                                    .padding(.vertical, 6)
                            }
                            .buttonStyle(.plain)
                            .liquidGlassCapsule(tint: active ? .blue : nil, interactive: true)
                            .liquidGlassMorphID("filter-\(key)", in: glassNS)
                        }
                    }
                    .padding(.vertical, 2)
                }
            }
        }
    }

    private var summaryStrip: some View {
        let items = store.allAgents
        let detectedCount = items.filter { $0.detected || !$0.windows.isEmpty || $0.resolvedBalance != nil }.count
        let warnCount = items.filter { $0.status == "warning" || $0.status == "critical" || $0.exhausted }.count
        let gemini = items.first(where: { $0.agentId == "gemini" })

        return LiquidGlassGroup(spacing: 12) {
            HStack(spacing: 12) {
                QuotaStatChip(
                    title: "已接入提供商",
                    value: "\(detectedCount) / \(items.count)",
                    icon: "square.stack.3d.up.fill",
                    tint: .blue
                )
                QuotaStatChip(
                    title: "告警 / 耗尽",
                    value: "\(warnCount)",
                    icon: "exclamationmark.triangle.fill",
                    tint: warnCount > 0 ? .orange : .green
                )
                if let gemini {
                    let gText = gemini.primaryUsedPct.map {
                        let v = store.quotaDisplayMode == .used ? $0 : max(0, 100 - $0)
                        return "\(Int(v.rounded()))% \(store.quotaDisplayMode.suffix)"
                    } ?? gemini.statusDisplayText
                    QuotaStatChip(
                        title: "Gemini 主窗口",
                        value: gText,
                        icon: "sparkle",
                        tint: AppleLiquidGlass.providerColor(for: "gemini")
                    )
                }
                if store.agentsSnapshot?.codexbarCliAvailable == true {
                    QuotaStatChip(
                        title: "CodexBar CLI",
                        value: "已桥接",
                        icon: "link.circle.fill",
                        tint: .teal
                    )
                }
            }
        }
    }
}

private struct QuotaStatChip: View {
    let title: String
    let value: String
    let icon: String
    let tint: Color

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: icon)
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(tint)
                .frame(width: 28, height: 28)
                .background(tint.opacity(0.16), in: RoundedRectangle(cornerRadius: 8, style: .continuous))
            VStack(alignment: .leading, spacing: 1) {
                Text(title)
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                Text(value)
                    .font(.subheadline.monospacedDigit().weight(.semibold))
            }
            Spacer(minLength: 0)
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .liquidGlassCard(cornerRadius: 16, tint: tint)
    }
}

public struct ProviderQuotaCard: View {
    public let agent: AgentQuotaDTO
    public let displayMode: QuotaDisplayMode
    public let onRefresh: () -> Void
    public let onToggleEnabled: (Bool) -> Void

    private var accent: Color {
        AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex)
    }

    private var statusColor: Color {
        AppleLiquidGlass.semanticColor(status: agent.status, usedPct: agent.primaryUsedPct)
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            // Card Header
            HStack(spacing: 10) {
                ProviderMarkBadge(agent: agent, size: 32)
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 6) {
                        Text(agent.name)
                            .font(.headline)
                        if let plan = agent.planType, !plan.isEmpty {
                            Text(plan)
                                .font(.caption2.weight(.semibold))
                                .padding(.horizontal, 6)
                                .padding(.vertical, 2)
                                .background(accent.opacity(0.18), in: Capsule())
                                .foregroundStyle(accent)
                        }
                    }
                    Text(agent.accountLabel ?? "路由：\(agent.authRoute) · 来源：\(agent.source)")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Spacer(minLength: 4)
                HStack(spacing: 6) {
                    Circle()
                        .fill(statusColor)
                        .frame(width: 8, height: 8)
                    Text(agent.statusDisplayText)
                        .font(.caption.weight(.medium))
                        .foregroundStyle(statusColor)
                }
                .padding(.horizontal, 9)
                .padding(.vertical, 4)
                .background(statusColor.opacity(0.14), in: Capsule())
            }

            // Windows (Session / Weekly / Gemini Pro / Flash / Flash Lite / Premium)
            if !agent.windows.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(agent.windows) { window in
                        QuotaWindowMetricRow(
                            window: window,
                            displayMode: displayMode,
                            providerAccent: accent
                        )
                    }
                }
            }

            // Per-model breakdown (Gemini Pro / Flash / Flash Lite & Antigravity model buckets)
            if let models = agent.modelQuotas, !models.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text("模型细分额度")
                        .font(.caption2.weight(.semibold))
                        .foregroundStyle(.secondary)
                    FlowBadgeRow(models: models, displayMode: displayMode, accent: accent)
                }
            }

            // Credits / Balance (DeepSeek, OpenRouter, Kimi, Codex Credits, Relays)
            if let balance = agent.resolvedBalance {
                HStack {
                    Label("账户余额", systemImage: "creditcard")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    Spacer()
                    Text(balance.formattedAmount)
                        .font(.subheadline.monospacedDigit().weight(.semibold))
                    if let granted = balance.granted, let topped = balance.toppedUp {
                        Text("(充值 \(String(format: "%.1f", topped)) · 赠金 \(String(format: "%.1f", granted)))")
                            .font(.caption2.monospacedDigit())
                            .foregroundStyle(.secondary)
                    }
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 7)
                .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            }

            if agent.windows.isEmpty && agent.resolvedBalance == nil {
                Text(agent.error ?? (agent.detected ? "已检测到本地 CLI，等待额度上报" : "未检测到本地认证或 CLI"))
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            Divider().opacity(0.25)

            // Footer
            HStack(spacing: 8) {
                if let burn = agent.burnRatePctPerHour, burn > 0 {
                    Label(String(format: "%.1f%%/h", burn), systemImage: "flame")
                        .font(.caption2.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
                if let cli = agent.install?.cliPath {
                    Text(URL(fileURLWithPath: cli).lastPathComponent)
                        .font(.caption2.monospaced())
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Spacer()
                Button(action: onRefresh) {
                    Image(systemName: "arrow.clockwise")
                        .font(.caption.weight(.semibold))
                }
                .liquidGlassButton()
                .help("刷新 \(agent.name) 额度")

                Toggle("", isOn: Binding(
                    get: { agent.enabled ?? true },
                    set: { onToggleEnabled($0) }
                ))
                .labelsHidden()
                .toggleStyle(.switch)
                .controlSize(.mini)
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 20, tint: agent.exhausted ? .red : accent)
    }
}

private struct FlowBadgeRow: View {
    let models: [ModelQuotaDTO]
    let displayMode: QuotaDisplayMode
    let accent: Color

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 6) {
                ForEach(models) { item in
                    let pct = displayMode == .used ? item.usedPct : (item.remainingPct ?? max(0, 100 - item.usedPct))
                    HStack(spacing: 4) {
                        Text(item.modelId)
                            .font(.caption2.monospaced())
                            .lineLimit(1)
                        Text("\(Int(pct.rounded()))%")
                            .font(.caption2.monospacedDigit().weight(.semibold))
                            .foregroundStyle(item.usedPct >= 90 ? .red : accent)
                    }
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(.primary.opacity(0.055), in: Capsule())
                }
            }
        }
    }
}

// MARK: - CodexBar-Style macOS MenuBarExtra Popover

#if os(macOS)
public struct MenuBarQuotaView: View {
    @Bindable var store: ResearchHubStore
    @Environment(\.openWindow) private var openWindow

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("Research Hub · AI 额度", systemImage: "sparkles")
                    .font(.headline)
                Spacer()
                Button {
                    Task { await store.refreshAgents(force: true) }
                } label: {
                    Image(systemName: "arrow.clockwise")
                }
                .buttonStyle(.borderless)
                .disabled(store.isRefreshingQuotas)
            }

            Picker("", selection: Binding(
                get: { store.quotaDisplayMode },
                set: { store.setQuotaDisplayMode($0) }
            )) {
                ForEach(QuotaDisplayMode.allCases) { mode in
                    Text(mode.title).tag(mode)
                }
            }
            .pickerStyle(.segmented)
            .labelsHidden()

            ScrollView {
                VStack(alignment: .leading, spacing: 10) {
                    ForEach(store.visibleAgents) { agent in
                        let accent = AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex)
                        VStack(alignment: .leading, spacing: 6) {
                            HStack(spacing: 8) {
                                ProviderMarkBadge(agent: agent, size: 22)
                                Text(agent.name)
                                    .font(.subheadline.weight(.semibold))
                                if let plan = agent.planType, !plan.isEmpty {
                                    Text(plan)
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text(agent.statusDisplayText)
                                    .font(.caption2.weight(.medium))
                                    .foregroundStyle(AppleLiquidGlass.semanticColor(status: agent.status, usedPct: agent.primaryUsedPct))
                            }
                            if !agent.windows.isEmpty {
                                ForEach(agent.windows.prefix(2)) { win in
                                    QuotaWindowMetricRow(
                                        window: win,
                                        displayMode: store.quotaDisplayMode,
                                        providerAccent: accent,
                                        compact: true
                                    )
                                }
                            } else if let balance = agent.resolvedBalance {
                                HStack {
                                    Text("余额")
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                    Spacer()
                                    Text(balance.formattedAmount)
                                        .font(.caption.monospacedDigit().weight(.semibold))
                                }
                            }
                        }
                        .padding(10)
                        .liquidGlassCard(cornerRadius: 14, tint: accent)
                    }
                }
            }
            .frame(maxHeight: 380)

            Divider()

            HStack {
                Button("打开主工作台") {
                    openWindow(id: "main")
                    NSApp.activate(ignoringOtherApps: true)
                }
                .liquidGlassButton(prominent: true)
                Spacer()
                Button("退出") {
                    NSApp.terminate(nil)
                }
                .liquidGlassButton()
            }
        }
        .padding(14)
        .frame(width: 340)
    }
}
#endif
