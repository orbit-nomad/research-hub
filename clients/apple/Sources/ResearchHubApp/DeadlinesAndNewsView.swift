import SwiftUI

// MARK: - CCF A Deadlines

public struct DeadlinesView: View {
    @Bindable var store: ResearchHubStore

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text("CCF A 顶会截稿追踪")
                    .font(.title2.weight(.semibold))

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 300, maximum: 500), spacing: 12)],
                    spacing: 12
                ) {
                    ForEach(store.deadlines, id: \.idValue) { ddl in
                        let tint: Color = ddl.urgency == "critical" ? .red : ddl.urgency == "warning" ? .orange : .blue
                        VStack(alignment: .leading, spacing: 8) {
                            HStack {
                                Text("\(ddl.confTitle) \(ddl.year)")
                                    .font(.headline)
                                Spacer()
                                Text(Formatters.countdown(seconds: ddl.secondsLeft))
                                    .font(.caption.monospacedDigit().weight(.bold))
                                    .foregroundStyle(tint)
                                    .padding(.horizontal, 9)
                                    .padding(.vertical, 4)
                                    .background(tint.opacity(0.16), in: Capsule())
                            }
                            if let full = ddl.confFullName, !full.isEmpty {
                                Text(full)
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                                    .lineLimit(2)
                            }
                            HStack {
                                if let place = ddl.place, !place.isEmpty {
                                    Label(place, systemImage: "mappin.and.ellipse")
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                if let tz = ddl.timezone {
                                    Text(tz)
                                        .font(.caption2.monospaced())
                                        .foregroundStyle(.secondary)
                                }
                            }
                        }
                        .padding(14)
                        .liquidGlassCard(cornerRadius: 18, tint: tint)
                    }
                }
            }
            .padding(20)
        }
        .navigationTitle("CCF A 截稿")
        .task {
            await store.loadDestinationData(.deadlines)
        }
    }
}

// MARK: - Dual-Source Tech News

public struct NewsView: View {
    @Bindable var store: ResearchHubStore
    @State private var sourceFilter: String = "all"
    @Namespace private var glassNS

    public init(store: ResearchHubStore) {
        self.store = store
    }

    private var filteredNews: [NewsItemDTO] {
        if sourceFilter == "all" { return store.news }
        return store.news.filter { $0.source == sourceFilter }
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                HStack {
                    Text("科技快讯")
                        .font(.title2.weight(.semibold))
                    Spacer()
                    LiquidGlassGroup(spacing: 8) {
                        HStack(spacing: 8) {
                            ForEach([("all", "全部"), ("jiqizhixin", "机器之心"), ("zaihua", "在花科技圈")], id: \.0) { key, label in
                                let active = sourceFilter == key
                                Button {
                                    withAnimation(AppleLiquidGlass.morphSpring) {
                                        sourceFilter = key
                                    }
                                } label: {
                                    Text(label)
                                        .font(.caption.weight(.medium))
                                        .padding(.horizontal, 11)
                                        .padding(.vertical, 6)
                                }
                                .buttonStyle(.plain)
                                .liquidGlassCapsule(tint: active ? .purple : nil, interactive: true)
                                .liquidGlassMorphID("news-\(key)", in: glassNS)
                            }
                        }
                    }
                }

                LazyVStack(spacing: 10) {
                    ForEach(filteredNews) { item in
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text(item.source == "jiqizhixin" ? "机器之心" : "在花科技圈")
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 7)
                                    .padding(.vertical, 3)
                                    .background(Color.purple.opacity(0.16), in: Capsule())
                                    .foregroundStyle(.purple)
                                Spacer()
                                if let urlStr = item.url, let url = URL(string: urlStr) {
                                    Link("原文", destination: url)
                                        .font(.caption)
                                }
                            }
                            Text(item.title)
                                .font(.headline)
                            if let summary = item.summary, !summary.isEmpty {
                                Text(summary)
                                    .font(.subheadline)
                                    .foregroundStyle(.secondary)
                                    .lineLimit(3)
                            }
                        }
                        .padding(14)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .liquidGlassCard(cornerRadius: 18, tint: .purple)
                    }
                }
            }
            .padding(20)
        }
        .navigationTitle("科技快讯")
        .task {
            await store.loadDestinationData(.news)
        }
    }
}
