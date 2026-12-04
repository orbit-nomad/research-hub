import SwiftUI

/// Research Hub Overview Bento Cockpit in macOS 26 & iOS 26 Official Liquid Glass.
public struct OverviewView: View {
    @Bindable var store: ResearchHubStore
    @Namespace private var glassNS

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                quotaHudStripCard

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 340, maximum: 600), spacing: 14)],
                    spacing: 14
                ) {
                    telemetryBentoCard
                    deadlinesBentoCard
                }

                papersBentoCard

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 340, maximum: 600), spacing: 14)],
                    spacing: 14
                ) {
                    ideasBentoCard
                    newsBentoCard
                }
            }
            .padding(20)
        }
        .navigationTitle("Research Hub")
        .refreshable {
            await store.refreshAll()
        }
    }

    // MARK: - Multi-AI CodexBar Quota Strip

    private var quotaHudStripCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("多 AI 实时额度 HUD", systemImage: "gauge.with.dots.needle.67percent")
                    .font(.headline)
                Spacer()
                LiquidGlassGroup(spacing: 8) {
                    HStack(spacing: 6) {
                        Button {
                            let next: QuotaDisplayMode = store.quotaDisplayMode == .used ? .remaining : .used
                            store.setQuotaDisplayMode(next)
                        } label: {
                            Text(store.quotaDisplayMode.title)
                                .font(.caption.weight(.medium))
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                        }
                        .buttonStyle(.plain)
                        .liquidGlassCapsule(interactive: true)

                        Button {
                            store.selectedDestination = .quotas
                        } label: {
                            Text("查看全部")
                                .font(.caption.weight(.medium))
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                        }
                        .buttonStyle(.plain)
                        .liquidGlassCapsule(tint: .blue, interactive: true)
                    }
                }
            }

            if store.visibleAgents.isEmpty {
                Text("正在连接本地服务端获取多 AI 额度…")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            } else {
                LiquidGlassGroup(spacing: 10) {
                    LazyVGrid(
                        columns: [GridItem(.adaptive(minimum: 185, maximum: 260), spacing: 10)],
                        spacing: 10
                    ) {
                        ForEach(store.visibleAgents) { agent in
                            OverviewQuotaMiniCard(
                                agent: agent,
                                displayMode: store.quotaDisplayMode
                            )
                            .liquidGlassMorphID("overview-quota-\(agent.agentId)", in: glassNS)
                            .onTapGesture {
                                withAnimation(AppleLiquidGlass.morphSpring) {
                                    store.selectedDestination = .quotas
                                }
                            }
                        }
                    }
                }
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .blue)
    }

    // MARK: - GPU & Training Telemetry

    private var telemetryBentoCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("集群 GPU & 训练遥测", systemImage: "waveform.path.ecg")
                    .font(.headline)
                Spacer()
                Button("详情") { store.selectedDestination = .telemetry }
                    .font(.caption)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }

            if let gpu = store.overview?.gpu {
                HStack(spacing: 12) {
                    MetricPill(title: "在线节点", value: "\(gpu.nodesOnline)")
                    MetricPill(title: "活跃 GPU", value: "\(gpu.gpusBusy)/\(gpu.gpusTotal)")
                    MetricPill(title: "平均负载", value: "\(Int(gpu.avgUtilPct.rounded()))%")
                    MetricPill(title: "最高温度", value: "\(Int(gpu.hottestC.rounded()))°C")
                }
                CodexBarUsageBar(
                    percent: gpu.avgUtilPct,
                    tint: gpu.hottestC >= 82 ? .orange : .green,
                    warningMarkerPercents: [80],
                    height: 8
                )
            }

            if let runs = store.overview?.runs, !runs.isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(runs.prefix(3)) { run in
                        HStack {
                            Circle().fill(.green).frame(width: 7, height: 7)
                            Text(run.name)
                                .font(.subheadline.weight(.medium))
                                .lineLimit(1)
                            Spacer()
                            if let loss = run.summary?["train/loss"]?.value {
                                Text(String(format: "loss %.4f", loss))
                                    .font(.caption.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                        }
                        .padding(.horizontal, 10)
                        .padding(.vertical, 7)
                        .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }
                }
            } else {
                Text("暂无运行中的训练任务")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .green)
    }

    // MARK: - Urgent CCF A Deadlines

    private var deadlinesBentoCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("CCF A 顶会截稿倒计时", systemImage: "calendar.badge.clock")
                    .font(.headline)
                Spacer()
                Button("全部") { store.selectedDestination = .deadlines }
                    .font(.caption)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }

            if let items = store.overview?.deadlines, !items.isEmpty {
                VStack(spacing: 8) {
                    ForEach(items.prefix(4), id: \.idValue) { ddl in
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("\(ddl.confTitle) \(ddl.year)")
                                    .font(.subheadline.weight(.semibold))
                                if let place = ddl.place, !place.isEmpty {
                                    Text(place)
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                            }
                            Spacer()
                            let color: Color = ddl.urgency == "critical" ? .red : ddl.urgency == "warning" ? .orange : .blue
                            Text(Formatters.countdown(seconds: ddl.secondsLeft))
                                .font(.caption.monospacedDigit().weight(.semibold))
                                .foregroundStyle(color)
                                .padding(.horizontal, 9)
                                .padding(.vertical, 4)
                                .background(color.opacity(0.14), in: Capsule())
                        }
                        .padding(.horizontal, 10)
                        .padding(.vertical, 8)
                        .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                }
            } else {
                Text("暂无临近截稿会议")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .pink)
    }

    // MARK: - Top Venue Papers

    private var papersBentoCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Label("今日顶会论文雷达", systemImage: "doc.text.magnifyingglass")
                    .font(.headline)
                Spacer()
                Button("全部论文") { store.selectedDestination = .papers }
                    .font(.caption)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }

            if let papers = store.overview?.papers, !papers.isEmpty {
                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 290, maximum: 520), spacing: 10)],
                    spacing: 10
                ) {
                    ForEach(papers.prefix(4)) { paper in
                        VStack(alignment: .leading, spacing: 6) {
                            HStack(spacing: 6) {
                                Text(paper.venueBadge)
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 7)
                                    .padding(.vertical, 3)
                                    .background(Color.indigo.opacity(0.18), in: Capsule())
                                    .foregroundStyle(.indigo)
                                Spacer()
                                if paper.hasReading == true || paper.readingStatus == "ready" {
                                    Label("14节精读", systemImage: "checkmark.seal.fill")
                                        .font(.caption2.weight(.medium))
                                        .foregroundStyle(.green)
                                }
                            }
                            Text(paper.title)
                                .font(.subheadline.weight(.semibold))
                                .lineLimit(2)
                            HStack(spacing: 8) {
                                Button("深度精读") {
                                    store.selectedDestination = .papers
                                    Task { await store.loadPaperReading(for: paper) }
                                }
                                .font(.caption)
                                .liquidGlassButton()

                                Button("问助手") {
                                    store.openAssistant(tab: .chat, paper: paper)
                                }
                                .font(.caption)
                                .liquidGlassButton()
                            }
                        }
                        .padding(12)
                        .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                }
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .indigo)
    }

    // MARK: - Ideas & News

    private var ideasBentoCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label("Idea Bank · §13 灵感", systemImage: "lightbulb")
                    .font(.headline)
                Spacer()
                Button("全部") { store.selectedDestination = .ideas }
                    .font(.caption)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }
            ForEach((store.overview?.ideas ?? []).prefix(4)) { idea in
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(idea.title)
                            .font(.subheadline.weight(.medium))
                            .lineLimit(1)
                        Text(idea.body)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                    Spacer()
                    Text(idea.status)
                        .font(.caption2.weight(.medium))
                        .padding(.horizontal, 7)
                        .padding(.vertical, 3)
                        .background(Color.orange.opacity(0.16), in: Capsule())
                        .foregroundStyle(.orange)
                }
                .padding(9)
                .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 11, style: .continuous))
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .orange)
    }

    private var newsBentoCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label("科技快讯 · 机器之心 / 在花", systemImage: "newspaper")
                    .font(.headline)
                Spacer()
                Button("全部") { store.selectedDestination = .news }
                    .font(.caption)
                    .buttonStyle(.plain)
                    .foregroundStyle(.secondary)
            }
            ForEach((store.overview?.news ?? []).prefix(4)) { item in
                HStack(alignment: .top, spacing: 8) {
                    Text(item.source == "jiqizhixin" ? "机器之心" : "在花")
                        .font(.caption2.weight(.semibold))
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(Color.purple.opacity(0.16), in: Capsule())
                        .foregroundStyle(.purple)
                    Text(item.title)
                        .font(.subheadline)
                        .lineLimit(2)
                    Spacer(minLength: 0)
                }
                .padding(9)
                .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 11, style: .continuous))
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 22, tint: .purple)
    }
}

private struct OverviewQuotaMiniCard: View {
    let agent: AgentQuotaDTO
    let displayMode: QuotaDisplayMode

    private var accent: Color {
        AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 7) {
                ProviderMarkBadge(agent: agent, size: 24)
                VStack(alignment: .leading, spacing: 1) {
                    Text(agent.name)
                        .font(.caption.weight(.semibold))
                        .lineLimit(1)
                    Text(agent.planType ?? agent.authRoute)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Spacer(minLength: 2)
                if let pct = agent.primaryUsedPct {
                    let val = displayMode == .used ? pct : max(0, 100 - pct)
                    Text("\(Int(val.rounded()))%")
                        .font(.subheadline.monospacedDigit().weight(.bold))
                        .foregroundStyle(AppleLiquidGlass.semanticColor(status: agent.status, usedPct: pct))
                } else if let bal = agent.resolvedBalance {
                    Text(bal.formattedAmount)
                        .font(.caption.monospacedDigit().weight(.semibold))
                } else {
                    Text(agent.statusDisplayText)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                }
            }

            if let first = agent.windows.first {
                let val = first.displayedPercent(mode: displayMode)
                let pace = first.pacePct.map { displayMode == .used ? $0 : max(0, 100 - $0) }
                CodexBarUsageBar(
                    percent: val,
                    tint: first.usedPct >= 90 ? .red : first.usedPct >= 70 ? .orange : accent,
                    pacePercent: pace,
                    height: 6
                )
            } else {
                CodexBarUsageBar(
                    percent: agent.detected ? 16 : 0,
                    tint: accent.opacity(0.6),
                    height: 6
                )
            }
        }
        .padding(11)
        .liquidGlassCard(cornerRadius: 16, tint: accent, interactive: true)
    }
}

private struct MetricPill: View {
    let title: String
    let value: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title)
                .font(.caption2)
                .foregroundStyle(.secondary)
            Text(value)
                .font(.subheadline.monospacedDigit().weight(.semibold))
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(8)
        .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }
}
