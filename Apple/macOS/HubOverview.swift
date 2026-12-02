import SwiftUI

/// Expanded notch panel. Its parent provides the glass surface and owns the poll loop.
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
            HStack(spacing: 9) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("研究工作台")
                        .font(.system(size: 18, weight: .semibold))
                    HStack(spacing: 5) {
                        Circle().fill(statusColor).frame(width: 6, height: 6)
                            .accessibilityHidden(true)
                        Text(statusText).font(.caption).foregroundStyle(.secondary)
                    }
                }
                Spacer(minLength: 4)
                Button(action: onSettings) {
                    Image(systemName: "gearshape").frame(width: 22, height: 22)
                }
                .buttonStyle(.borderless)
                .help("连接设置")
                .accessibilityLabel("连接设置")
                Button(action: onOpen) {
                    Label("打开工作台", systemImage: "macwindow")
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
            }

            if let data = store.dashboard {
                GeometryReader { geometry in
                    ScrollView(.vertical) {
                        let count = geometry.size.width >= 560 ? 3 : geometry.size.width >= 400 ? 2 : 1
                        LazyVGrid(columns: Array(repeating: GridItem(.flexible(minimum: 0), spacing: 8),
                                                 count: count),
                                  alignment: .leading, spacing: 8) {
                            experimentsCard(data.experiments)
                            deadlinesCard(data.deadlines)
                            papersCard(data.papers)
                            gpuCard(data.gpus)
                            newsCard(data.news)
                            quotaCard(store.quota)
                        }
                    }
                }
            } else {
                Spacer()
                VStack(spacing: 8) {
                    Image(systemName: store.isLoading ? "arrow.triangle.2.circlepath" : "network")
                        .font(.title2).foregroundStyle(.secondary)
                    Text(store.isLoading ? "正在读取工作台" : "尚未取得工作台数据")
                        .font(.headline)
                    if let error = store.lastError, !error.isEmpty {
                        Text(error).font(.caption).foregroundStyle(.secondary)
                            .lineLimit(3).multilineTextAlignment(.center)
                    }
                    if !store.isLoading {
                        Button("设置服务器连接", action: onSettings).controlSize(.small)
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
        return stamp.map { "更新于 " + $0 } ?? "已连接"
    }

    private func card<Content: View>(_ title: String, symbol: String, detail: String,
                                     @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 5) {
                Image(systemName: symbol).font(.caption.weight(.medium)).accessibilityHidden(true)
                Text(title).font(.subheadline.weight(.semibold))
                Spacer(minLength: 1)
                Text(detail).font(.caption2.monospacedDigit()).foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            content()
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, minHeight: 82, alignment: .topLeading)
        .padding(10)
        .background {
            let shape = RoundedRectangle(cornerRadius: 11, style: .continuous)
            if reduceTransparency {
                shape.fill(Color(nsColor: .controlBackgroundColor))
            } else {
                shape.fill(Color.white.opacity(scheme == .dark ? 0.08 : 0.28))
            }
            shape.strokeBorder(Color.primary.opacity(0.12), lineWidth: 0.6)
        }
        .accessibilityElement(children: .combine)
    }

    private func subject(_ text: String) -> some View {
        Text(text).font(.system(size: 12, weight: .medium)).lineLimit(2)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func note(_ text: String) -> some View {
        Text(text).font(.caption).foregroundStyle(.secondary).lineLimit(2)
    }

    private func experimentsCard(_ runs: [HubExperiment]) -> some View {
        let active = runs.filter { $0.status == "running" }
        return card("实验", symbol: "waveform.path.ecg", detail: "\(active.count) 个运行中") {
            if let run = active.first ?? runs.first {
                subject(run.name)
                if let progress = run.progress, progress.isFinite {
                    let value = min(max(progress, 0), 100)
                    HStack(spacing: 6) {
                        ProgressView(value: value, total: 100).controlSize(.mini)
                            .accessibilityHidden(true)
                        Text("\(Int(value.rounded()))%").font(.caption.monospacedDigit())
                            .accessibilityLabel("进度百分之\(Int(value.rounded()))")
                    }
                }
                if let line = run.logs.last(where: { !$0.isEmpty }) {
                    Text(line).font(.system(size: 10, design: .monospaced)).lineLimit(1)
                        .foregroundStyle(.secondary)
                } else {
                    note(run.host)
                }
            } else { note("等待首个实验注册") }
        }
    }

    private func gpuCard(_ hosts: [HubHost]) -> some View {
        let online = hosts.filter(\.online)
        let selected = online.first(where: { !$0.gpus.isEmpty }) ?? online.first ?? hosts.first
        return card("GPU", symbol: "cpu", detail: "\(online.count) / \(hosts.count) 在线") {
            if let host = selected {
                subject(host.name)
                if let gpu = host.gpus.first, host.online {
                    note(gpu.name)
                    if let usage = gpu.utilization, usage.isFinite {
                        note("利用率 \(Int(min(max(usage, 0), 100).rounded()))%")
                    }
                } else { note(host.online ? "尚无显卡读数" : "节点已离线") }
            } else { note("等待 GPU 节点上报") }
        }
    }

    private func deadlinesCard(_ entries: [HubDeadline]) -> some View {
        let now = Date()
        let future: [(HubDeadline, Date)] = entries.compactMap { entry in
            guard let date = parseTimestamp(entry.deadline), date > now else { return nil }
            return (entry, date)
        }.sorted { $0.1 < $1.1 }
        return card("会议截稿", symbol: "calendar", detail: "CCF A") {
            if let (item, date) = future.first {
                subject(item.title)
                note(date.formatted(date: .abbreviated, time: .shortened))
                (Text("剩余 ") + Text(date, style: .relative)).font(.caption.weight(.semibold))
            } else { note("暂无待截稿会议") }
        }
    }

    private func papersCard(_ papers: [HubPaper]) -> some View {
        card("精选论文", symbol: "doc.text.magnifyingglass", detail: "\(papers.count) 篇") {
            if let paper = papers.first {
                subject(paper.title)
                note([paper.venue, paper.award].filter { !$0.isEmpty }.joined(separator: " · "))
            } else { note("等待已核验的入选论文") }
        }
    }

    private func newsCard(_ news: [HubArticle]) -> some View {
        card("科技快讯", symbol: "newspaper", detail: "\(news.count) 条") {
            if let item = news.first {
                subject(item.title)
                note(item.source)
            } else { note("暂无已同步文章") }
        }
    }

    private func quotaCard(_ services: [HubQuota]) -> some View {
        let connected = services.filter(\.configured)
        let observed = connected.filter { $0.status == "observed" }
        let rows = observed.flatMap { service in
            service.windows.compactMap { window -> (String, Double)? in
                guard let percent = window.usedPercent, percent.isFinite else { return nil }
                return (service.label, min(max(percent, 0), 100))
            }
        }
        return card("AI 用量", symbol: "gauge", detail: "\(connected.count) 个已配置") {
            if let busiest = rows.max(by: { $0.1 < $1.1 }) {
                subject(busiest.0)
                note("已用 \(Int(busiest.1.rounded()))%")
            } else if let service = connected.first {
                subject(service.label)
                note("暂无已报告的用量比例")
            } else { note("等待供应商额度记录") }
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
