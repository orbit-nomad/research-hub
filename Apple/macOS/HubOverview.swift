import SwiftUI

/// Expanded notch HUD overview. Parent provides the Liquid Glass / material shell and poll loop.
@MainActor
struct HubOverview: View {
    @ObservedObject var store: HubStore
    let onOpen: () -> Void
    let onSettings: () -> Void

    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @Environment(\.colorScheme) private var scheme

    init(store: HubStore, onOpen: @escaping () -> Void, onSettings: @escaping () -> Void) {
        self.store = store
        self.onOpen = onOpen
        self.onSettings = onSettings
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 11) {
            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Research Hub")
                        .font(.system(size: 16, weight: .semibold))
                    HStack(spacing: 5) {
                        Circle()
                            .fill(statusColor)
                            .frame(width: 6, height: 6)
                            .accessibilityHidden(true)
                        Text(statusText)
                            .font(.caption.monospacedDigit())
                            .foregroundStyle(.secondary)
                    }
                }
                Spacer(minLength: 4)
                Button {
                    Task { await store.refresh() }
                } label: {
                    Image(systemName: "arrow.clockwise")
                        .font(.system(size: 12, weight: .medium))
                        .frame(width: 24, height: 24)
                }
                .buttonStyle(.borderless)
                .disabled(store.isLoading)
                .help("立即刷新")
                .accessibilityLabel("立即刷新")

                Button(action: onSettings) {
                    Image(systemName: "gearshape")
                        .font(.system(size: 12, weight: .medium))
                        .frame(width: 24, height: 24)
                }
                .buttonStyle(.borderless)
                .help("连接设置")
                .accessibilityLabel("连接设置")

                Button(action: onOpen) {
                    Label("打开工作台", systemImage: "macwindow")
                        .font(.system(size: 12, weight: .medium))
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.small)
            }

            if let data = store.dashboard {
                GeometryReader { geometry in
                    ScrollView(.vertical) {
                        let count = geometry.size.width >= 560 ? 3 : geometry.size.width >= 400 ? 2 : 1
                        LazyVGrid(
                            columns: Array(repeating: GridItem(.flexible(minimum: 0), spacing: 9), count: count),
                            alignment: .leading,
                            spacing: 9
                        ) {
                            experimentsCard(data.experiments)
                            gpuCard(data.gpus)
                            deadlinesCard(data.deadlines)
                            papersCard(data.papers)
                            newsCard(data.news)
                            quotaCard(store.quota)
                        }
                    }
                }
            } else {
                Spacer()
                VStack(spacing: 8) {
                    Image(systemName: store.isLoading ? "arrow.triangle.2.circlepath" : "network")
                        .font(.title2)
                        .foregroundStyle(.secondary)
                    Text(store.isLoading ? "正在读取工作台" : "尚未取得工作台数据")
                        .font(.headline)
                    if let error = store.lastError, !error.isEmpty {
                        Text(error)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .lineLimit(3)
                            .multilineTextAlignment(.center)
                    }
                    if !store.isLoading {
                        Button("设置服务器连接", action: onSettings)
                            .buttonStyle(.borderedProminent)
                            .controlSize(.small)
                    }
                }
                .frame(maxWidth: .infinity)
                Spacer()
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 13)
    }

    private var statusColor: Color {
        if store.lastError != nil { return .orange }
        return store.dashboard == nil ? .secondary : .green
    }

    private var statusText: String {
        guard let data = store.dashboard else {
            return store.isLoading ? "正在连接" : "等待连接"
        }
        let stamp = parseTimestamp(data.updatedAt)?.formatted(date: .abbreviated, time: .shortened)
        if store.lastError != nil { return stamp.map { "离线 · 上次更新 " + $0 } ?? "离线 · 显示上次记录" }
        return stamp.map { "已同步 · " + $0 } ?? "已连接"
    }

    private func card<Content: View>(
        _ title: String,
        symbol: String,
        tint: Color,
        detail: String,
        @ViewBuilder content: () -> Content
    ) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 5) {
                Image(systemName: symbol)
                    .font(.system(size: 11, weight: .semibold))
                    .foregroundStyle(tint)
                    .accessibilityHidden(true)
                Text(title)
                    .font(.system(size: 12.5, weight: .semibold))
                Spacer(minLength: 2)
                Text(detail)
                    .font(.system(size: 10.5, weight: .medium).monospacedDigit())
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            content()
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, minHeight: 88, alignment: .topLeading)
        .padding(10)
        .background {
            let shape = RoundedRectangle(cornerRadius: 12, style: .continuous)
            let alphaScale = min(max((store.dashboard?.preferences?.opacity ?? 72) / 100.0, 0.30), 1.0)
            let useBlur = (store.dashboard?.preferences?.blur ?? true) && !reduceTransparency
            if reduceTransparency {
                shape.fill(Color(nsColor: .controlBackgroundColor))
            } else if useBlur {
                // Clear specular crystal pane over the live behind-window macOS blur (avoids double-blurred gray)
                shape.fill(
                    LinearGradient(
                        colors: scheme == .dark
                            ? [Color.white.opacity(0.11 * alphaScale + 0.03), Color.white.opacity(0.04 * alphaScale + 0.01)]
                            : [Color.white.opacity(0.36 * alphaScale + 0.10), Color.white.opacity(0.16 * alphaScale + 0.04)],
                        startPoint: .topLeading,
                        endPoint: .bottomTrailing
                    )
                )
            } else {
                shape.fill(Color(nsColor: .controlBackgroundColor).opacity(alphaScale))
            }
            shape.strokeBorder(
                LinearGradient(
                    colors: scheme == .dark
                        ? [Color.white.opacity(0.24), Color.white.opacity(0.08)]
                        : [Color.white.opacity(0.88), Color.black.opacity(0.08)],
                    startPoint: .top,
                    endPoint: .bottom
                ),
                lineWidth: 0.7
            )
        }
        .accessibilityElement(children: .combine)
    }

    private func subject(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 12, weight: .medium))
            .lineLimit(2)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func note(_ text: String) -> some View {
        Text(text)
            .font(.caption)
            .foregroundStyle(.secondary)
            .lineLimit(2)
    }

    private func experimentsCard(_ runs: [HubExperiment]) -> some View {
        let active = runs.filter { $0.status == "running" }
        return card("实验监控", symbol: "waveform.path.ecg", tint: .green, detail: "\(active.count) 运行") {
            if let run = active.first ?? runs.first {
                subject(run.name)
                if let progress = run.progress, progress.isFinite {
                    let value = min(max(progress, 0), 100)
                    HStack(spacing: 6) {
                        ProgressView(value: value, total: 100)
                            .controlSize(.mini)
                            .tint(.green)
                            .accessibilityHidden(true)
                        Text("\(Int(value.rounded()))%")
                            .font(.caption2.monospacedDigit())
                            .foregroundStyle(.secondary)
                            .accessibilityLabel("进度百分之\(Int(value.rounded()))")
                    }
                }
                if let line = run.logs.last(where: { !$0.isEmpty }) {
                    Text(line)
                        .font(.system(size: 10, design: .monospaced))
                        .lineLimit(1)
                        .foregroundStyle(.secondary)
                } else {
                    note(run.host)
                }
            } else {
                note("等待首个实验注册")
            }
        }
    }

    private func gpuCard(_ hosts: [HubHost]) -> some View {
        let online = hosts.filter(\.online)
        let selected = online.first(where: { !$0.gpus.isEmpty }) ?? online.first ?? hosts.first
        return card("GPU 节点", symbol: "cpu", tint: .cyan, detail: "\(online.count)/\(hosts.count) 在线") {
            if let host = selected {
                subject(host.name)
                if let gpu = host.gpus.first, host.online {
                    if let usage = gpu.utilization, usage.isFinite {
                        let clamped = min(max(usage, 0), 100)
                        HStack(spacing: 6) {
                            ProgressView(value: clamped, total: 100)
                                .controlSize(.mini)
                                .tint(clamped > 85 ? .orange : .cyan)
                            Text("\(Int(clamped.rounded()))%")
                                .font(.caption2.monospacedDigit())
                                .foregroundStyle(.secondary)
                        }
                    }
                    let vram: String = {
                        if let used = gpu.memoryUsedMb, let total = gpu.memoryTotalMb, total > 0 {
                            return String(format: "%.1f/%.1f GiB", used / 1024, total / 1024)
                        }
                        return gpu.name
                    }()
                    let temp = gpu.temperatureC.map { " · \(Int($0.rounded()))°C" } ?? ""
                    Text(vram + temp)
                        .font(.caption2.monospacedDigit())
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                } else {
                    note(host.online ? "尚无显卡读数" : "节点已离线")
                }
            } else {
                note("等待 GPU 节点上报")
            }
        }
    }

    private func deadlinesCard(_ entries: [HubDeadline]) -> some View {
        let now = Date()
        let future: [(HubDeadline, Date)] = entries.compactMap { entry in
            guard let date = parseTimestamp(entry.deadline), date > now else { return nil }
            return (entry, date)
        }.sorted { $0.1 < $1.1 }
        return card("会议截稿", symbol: "calendar", tint: .orange, detail: "CCF A") {
            if let (item, date) = future.first {
                let remaining = date.timeIntervalSince(now)
                let urgency: Color = remaining < 3 * 86400 ? .red : remaining < 14 * 86400 ? .orange : .secondary
                subject(item.title)
                note(date.formatted(date: .abbreviated, time: .shortened))
                (Text("剩余 ") + Text(date, style: .relative))
                    .font(.caption.weight(.semibold).monospacedDigit())
                    .foregroundStyle(urgency)
            } else {
                note("暂无待截稿会议")
            }
        }
    }

    private func papersCard(_ papers: [HubPaper]) -> some View {
        card("论文雷达", symbol: "doc.text.magnifyingglass", tint: .purple, detail: "\(papers.count) 篇") {
            if let paper = papers.first {
                subject(paper.title)
                note([paper.venue, paper.award].filter { !$0.isEmpty }.joined(separator: " · "))
            } else {
                note("等待已核验的入选论文")
            }
        }
    }

    private func newsCard(_ news: [HubArticle]) -> some View {
        card("科技快讯", symbol: "newspaper", tint: .blue, detail: "\(news.count) 条") {
            if let item = news.first {
                subject(item.title)
                note(item.source)
            } else {
                note("暂无已同步文章")
            }
        }
    }

    private func quotaCard(_ services: [HubQuota]) -> some View {
        let connected = services.filter(\.configured)
        return card("AI 额度", symbol: "gauge.medium", tint: .mint, detail: "\(connected.count) 个已连接") {
            if !connected.isEmpty {
                VStack(alignment: .leading, spacing: 5) {
                    ForEach(connected.prefix(3)) { service in
                        let maxPct = service.windows.compactMap(\.usedPercent).filter(\.isFinite).max()
                        let shortName = service.label.replacingOccurrences(of: "（账号登录）", with: "")
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 4) {
                                Text(shortName)
                                    .font(.system(size: 11, weight: .medium))
                                    .lineLimit(1)
                                Spacer(minLength: 4)
                                Text(maxPct.map { "\(Int(min(max($0, 0), 100).rounded()))%" } ?? "待观测")
                                    .font(.caption2.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                            if let pct = maxPct {
                                let clamped = min(max(pct, 0), 100)
                                ProgressView(value: clamped, total: 100)
                                    .controlSize(.mini)
                                    .tint(clamped >= 90 ? .red : clamped >= 75 ? .orange : .mint)
                            }
                        }
                    }
                }
            } else {
                note("等待供应商或本机 CLI 额度记录")
            }
        }
    }
}

private func parseTimestamp(_ value: String) -> Date? {
    let format = ISO8601DateFormatter()
    format.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
    if let date = format.date(from: value) { return date }
    format.formatOptions = [.withInternetDateTime]
    return format.date(from: value)
}
