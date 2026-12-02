import SwiftUI

@MainActor
struct MobileWorkspace: View {
    @StateObject private var store = HubStore()
    var tablet: Bool

    var body: some View {
        Group {
            if tablet {
                NavigationSplitView {
                    NavigationLink("实时工作台", destination: workspace)
                    NavigationLink("AI 额度", destination: quotas)
                    NavigationLink("连接设置", destination: HubConnectionView(store: store))
                } detail: { workspace }
            } else {
                TabView {
                    NavigationStack { workspace }.tabItem { Label("工作台", systemImage: "rectangle.3.group") }
                    NavigationStack { quotas }.tabItem { Label("AI 额度", systemImage: "gauge.with.dots.needle.67percent") }
                    NavigationStack { HubConnectionView(store: store) }
                        .tabItem { Label("连接", systemImage: "gearshape") }
                }
            }
        }
        .task { await store.refresh() }
    }

    private var workspace: some View {
        Group {
            if let connection = store.connection { HubWebView(connection: connection) }
            else { HubConnectionView(store: store) }
        }
        .navigationTitle("科研工作台")
        .navigationBarTitleDisplayMode(.inline)
    }

    private var quotas: some View {
        List {
            if let error = store.quotaError { Text(error).foregroundStyle(.secondary) }
            if store.quota.isEmpty { Text("等待 AI 额度数据").foregroundStyle(.secondary) }
            QuotaList(services: store.quota)
        }
        .navigationTitle("AI 额度")
        .refreshable { await store.refresh() }
        .task {
            while !Task.isCancelled {
                await store.refresh()
                try? await Task.sleep(for: .seconds(30))
            }
        }
    }
}
