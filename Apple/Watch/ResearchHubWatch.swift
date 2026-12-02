import SwiftUI

@main
struct ResearchHubWatch: App {
    var body: some Scene { WindowGroup { WatchOverview() } }
}

@MainActor
private struct WatchOverview: View {
    @StateObject private var store = HubStore()

    var body: some View {
        NavigationStack {
            List {
                if let dashboard = store.dashboard {
                    Section("实时实验") {
                        Text("\(dashboard.experiments.filter { $0.status == "running" }.count) 项运行中")
                        ForEach(dashboard.experiments.prefix(4)) { run in
                            VStack(alignment: .leading) {
                                Text(run.name).lineLimit(2)
                                if let progress = run.progress {
                                    ProgressView(value: min(100, max(0, progress)), total: 100)
                                }
                            }
                        }
                    }
                    Section("接近截稿") {
                        ForEach(dashboard.deadlines.prefix(3)) { item in
                            VStack(alignment: .leading) {
                                Text(item.title)
                                if let date = ISO8601DateFormatter().date(from: item.deadline) {
                                    Text(date, style: .relative).font(.caption2)
                                }
                            }
                        }
                    }
                }
                if let error = store.lastError { Text(error).font(.caption) }
                NavigationLink("AI 额度") {
                    List {
                        if let error = store.quotaError { Text(error).font(.caption2) }
                        if store.quota.isEmpty { Text("等待 AI 额度数据") }
                        QuotaList(services: store.quota)
                    }
                    .navigationTitle("AI 额度")
                }
                NavigationLink("连接设置") { HubConnectionView(store: store) }
                Button(store.isLoading ? "更新中…" : "立即更新") { Task { await store.refresh() } }
                    .disabled(store.isLoading || store.connection == nil)
            }
            .navigationTitle("Research Hub")
        }
        .task {
            while !Task.isCancelled {
                await store.refresh()
                try? await Task.sleep(for: .seconds(30))
            }
        }
    }
}
