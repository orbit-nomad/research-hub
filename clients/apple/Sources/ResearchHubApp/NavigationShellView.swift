import SwiftUI

/// Cross-platform Apple HIG Navigation Shell:
/// - **macOS 26**: `NavigationSplitView` floating Liquid Glass sidebar + native `.toolbar`
///   with `GlassEffectContainer` clusters + native `.inspector(isPresented:)` for the
///   non-occluding Split AI Assistant + `⌘K` Spotlight command sheet.
/// - **iOS 26**: Native `TabView` with modern `Tab` & `Tab(role: .search)` +
///   `.tabBarMinimizeBehavior(.onScrollDown)` floating Liquid Glass tab bar +
///   native `.sheet` with `.presentationDetents([.medium, .large])` for the AI Assistant.
public struct NavigationShellView: View {
    @Bindable var store: ResearchHubStore
    @State private var globalSearchText: String = ""

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ZStack(alignment: .bottom) {
            #if os(macOS)
            macOSNavigationShell
            #else
            iOSNavigationShell
            #endif

            if let toast = store.toastMessage {
                HStack(spacing: 8) {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(.green)
                    Text(toast)
                        .font(.caption.weight(.medium))
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 9)
                .liquidGlassCapsule(tint: .blue, interactive: false)
                .padding(.bottom, 18)
                .transition(.move(edge: .bottom).combined(with: .opacity))
            }
        }
        .preferredColorScheme(store.preferredColorScheme)
        .sheet(isPresented: $store.isSpotlightPresented) {
            SpotlightCommandSheet(store: store)
        }
        .onAppear {
            store.startAutoPolling()
        }
    }

    // MARK: - macOS 26 Native NavigationSplitView + Inspector

    #if os(macOS)
    private var macOSNavigationShell: some View {
        NavigationSplitView {
            List(selection: Binding(
                get: { Optional(store.selectedDestination) },
                set: { next in
                    if let next {
                        store.selectedDestination = next
                        Task { await store.loadDestinationData(next) }
                    }
                }
            )) {
                Section("工作台") {
                    sidebarRow(.overview)
                    sidebarRow(.quotas, badge: "\(store.visibleAgents.count)")
                    sidebarRow(.papers)
                    sidebarRow(.ideas)
                }
                Section("遥测与动态") {
                    sidebarRow(.telemetry)
                    sidebarRow(.deadlines)
                    sidebarRow(.news)
                }
                Section("系统与跨端") {
                    sidebarRow(.settings)
                }
            }
            .listStyle(.sidebar)
            .navigationSplitViewColumnWidth(min: 200, ideal: 228, max: 280)
        } detail: {
            ZStack {
                LiquidGlassAmbientBackdrop()
                destinationView(store.selectedDestination)
            }
            .inspector(isPresented: $store.isInspectorPresented) {
                AssistantInspectorView(store: store)
                    .inspectorColumnWidth(min: 330, ideal: 410, max: 660)
            }
            .toolbar {
                ToolbarItemGroup(placement: .principal) {
                    LiquidGlassGroup(spacing: 6) {
                        HStack(spacing: 6) {
                            ForEach(store.visibleAgents.prefix(5)) { agent in
                                let pctText: String = {
                                    if let p = agent.primaryUsedPct {
                                        let v = store.quotaDisplayMode == .used ? p : max(0, 100 - p)
                                        return "\(Int(v.rounded()))%"
                                    }
                                    return agent.resolvedBalance?.formattedAmount ?? "—"
                                }()
                                Button {
                                    store.selectedDestination = .quotas
                                } label: {
                                    HStack(spacing: 5) {
                                        Circle()
                                            .fill(AppleLiquidGlass.semanticColor(status: agent.status, usedPct: agent.primaryUsedPct))
                                            .frame(width: 7, height: 7)
                                        Text(agent.mark)
                                            .font(.caption2.monospaced().weight(.bold))
                                        Text(pctText)
                                            .font(.caption2.monospacedDigit().weight(.semibold))
                                    }
                                    .padding(.horizontal, 9)
                                    .padding(.vertical, 4)
                                }
                                .buttonStyle(.plain)
                                .liquidGlassCapsule(
                                    tint: AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex),
                                    interactive: true
                                )
                                .help("\(agent.name) · \(agent.statusDisplayText)")
                            }
                        }
                    }
                }

                ToolbarItemGroup(placement: .primaryAction) {
                    Button {
                        store.isSpotlightPresented = true
                    } label: {
                        Label("搜索 ⌘K", systemImage: "magnifyingglass")
                    }
                    .keyboardShortcut("k", modifiers: .command)

                    Button {
                        Task { await store.refreshAgents(force: true) }
                    } label: {
                        Label("刷新额度", systemImage: "arrow.clockwise")
                    }

                    Button {
                        withAnimation(AppleLiquidGlass.fluidSpring) {
                            store.isInspectorPresented.toggle()
                        }
                    } label: {
                        Label("AI 助手", systemImage: "sidebar.trailing")
                    }
                    .keyboardShortcut("i", modifiers: [.command, .option])
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
    }

    private func sidebarRow(_ dest: HubDestination, badge: String? = nil) -> some View {
        HStack {
            Label(dest.title, systemImage: dest.systemImage)
            Spacer()
            if let badge {
                Text(badge)
                    .font(.caption2.monospacedDigit())
                    .foregroundStyle(.secondary)
            }
        }
        .tag(dest)
    }
    #endif

    // MARK: - iOS 26 Native Floating Liquid Glass TabView + Detented Sheet

    #if os(iOS)
    private var iOSNavigationShell: some View {
        iOSTabContent
            .sheet(isPresented: $store.isInspectorPresented) {
                NavigationStack {
                    AssistantInspectorView(store: store)
                }
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
            }
    }

    @ViewBuilder
    private var iOSTabContent: some View {
        let tabs = TabView(selection: $store.selectedDestination) {
            Tab("总览", systemImage: "square.grid.2x2", value: HubDestination.overview) {
                NavigationStack {
                    ZStack {
                        LiquidGlassAmbientBackdrop()
                        OverviewView(store: store)
                    }
                    .toolbar { iOSAssistantToolbarItem }
                }
            }
            Tab("AI 额度", systemImage: "gauge.with.dots.needle.67percent", value: HubDestination.quotas) {
                NavigationStack {
                    ZStack {
                        LiquidGlassAmbientBackdrop()
                        QuotaCenterView(store: store)
                    }
                    .toolbar { iOSAssistantToolbarItem }
                }
            }
            Tab("论文", systemImage: "doc.text.magnifyingglass", value: HubDestination.papers) {
                NavigationStack {
                    ZStack {
                        LiquidGlassAmbientBackdrop()
                        PapersView(store: store)
                    }
                    .toolbar { iOSAssistantToolbarItem }
                }
            }
            Tab("灵感", systemImage: "lightbulb", value: HubDestination.ideas) {
                NavigationStack {
                    ZStack {
                        LiquidGlassAmbientBackdrop()
                        IdeasView(store: store)
                    }
                    .toolbar { iOSAssistantToolbarItem }
                }
            }
            Tab("更多", systemImage: "ellipsis.circle", value: HubDestination.telemetry) {
                NavigationStack {
                    List {
                        NavigationLink("实验 & GPU 遥测") { TelemetryView(store: store) }
                        NavigationLink("CCF A 顶会截稿") { DeadlinesView(store: store) }
                        NavigationLink("科技快讯") { NewsView(store: store) }
                        NavigationLink("设置与小组件") { SettingsAndWidgetView(store: store) }
                    }
                    .navigationTitle("更多模块")
                    .toolbar { iOSAssistantToolbarItem }
                }
            }
        }

        if #available(iOS 26.0, *) {
            tabs.tabBarMinimizeBehavior(.onScrollDown)
        } else {
            tabs
        }
    }

    private var iOSAssistantToolbarItem: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Button {
                store.openAssistant(tab: .chat)
            } label: {
                Image(systemName: "sparkles")
            }
        }
    }
    #endif

    // MARK: - Shared Destination Router

    @ViewBuilder
    private func destinationView(_ destination: HubDestination) -> some View {
        switch destination {
        case .overview: OverviewView(store: store)
        case .quotas: QuotaCenterView(store: store)
        case .papers: PapersView(store: store)
        case .ideas: IdeasView(store: store)
        case .telemetry: TelemetryView(store: store)
        case .deadlines: DeadlinesView(store: store)
        case .news: NewsView(store: store)
        case .settings: SettingsAndWidgetView(store: store)
        }
    }
}
