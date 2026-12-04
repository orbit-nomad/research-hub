import SwiftUI

// MARK: - ⌘K Spotlight Global Command Palette

public struct SpotlightCommandSheet: View {
    @Bindable var store: ResearchHubStore
    @Environment(\.dismiss) private var dismiss
    @State private var query: String = ""
    @State private var groups: [SearchGroupDTO] = []
    @State private var isSearching: Bool = false

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 10) {
                Image(systemName: "magnifyingglass")
                    .foregroundStyle(.secondary)
                TextField("搜索论文、截稿、灵感、AI 额度或命令…", text: $query)
                    .textFieldStyle(.plain)
                    .font(.title3)
                    .onChange(of: query) { _, newValue in
                        Task { await runSearch(newValue) }
                    }
                if isSearching {
                    ProgressView().controlSize(.small)
                }
                Button("ESC") { dismiss() }
                    .font(.caption.monospaced())
                    .liquidGlassButton()
            }
            .padding(16)

            Divider().opacity(0.25)

            ScrollView {
                LazyVStack(alignment: .leading, spacing: 14) {
                    if query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                        quickActionsSection
                    } else {
                        ForEach(groups) { group in
                            if !group.items.isEmpty {
                                VStack(alignment: .leading, spacing: 6) {
                                    Text(group.type.uppercased())
                                        .font(.caption2.weight(.semibold))
                                        .foregroundStyle(.secondary)
                                    ForEach(group.items) { item in
                                        Button {
                                            handleSelection(item)
                                        } label: {
                                            HStack {
                                                VStack(alignment: .leading, spacing: 2) {
                                                    Text(item.title)
                                                        .font(.subheadline.weight(.medium))
                                                        .lineLimit(1)
                                                    if let sub = item.subtitle, !sub.isEmpty {
                                                        Text(sub)
                                                            .font(.caption)
                                                            .foregroundStyle(.secondary)
                                                            .lineLimit(1)
                                                    }
                                                }
                                                Spacer()
                                                Image(systemName: "arrow.up.right")
                                                    .font(.caption)
                                                    .foregroundStyle(.secondary)
                                            }
                                            .padding(10)
                                        }
                                        .buttonStyle(.plain)
                                        .liquidGlassCard(cornerRadius: 12, interactive: true)
                                    }
                                }
                            }
                        }
                    }
                }
                .padding(16)
            }
        }
        .frame(minWidth: 520, minHeight: 380)
    }

    private var quickActionsSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("快捷命令")
                .font(.caption2.weight(.semibold))
                .foregroundStyle(.secondary)

            spotlightActionRow(title: "刷新多 AI 额度（Claude / Codex / Gemini / Copilot）", icon: "gauge.with.dots.needle.67percent") {
                Task { await store.refreshAgents(force: true) }
                store.selectedDestination = .quotas
                dismiss()
            }
            spotlightActionRow(title: "打开分屏 AI 科研助手", icon: "sparkles") {
                store.openAssistant(tab: .chat)
                dismiss()
            }
            spotlightActionRow(title: "切换外观（跟随系统 / 浅色 / 深色）", icon: "circle.lefthalf.filled") {
                let next = store.appearanceMode == "system" ? "dark" : store.appearanceMode == "dark" ? "light" : "system"
                store.setAppearance(next)
                dismiss()
            }
            spotlightActionRow(title: "前往顶会论文雷达", icon: "doc.text.magnifyingglass") {
                store.selectedDestination = .papers
                dismiss()
            }
        }
    }

    private func spotlightActionRow(title: String, icon: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 10) {
                Image(systemName: icon)
                    .foregroundStyle(.blue)
                    .frame(width: 22)
                Text(title)
                    .font(.subheadline)
                Spacer()
            }
            .padding(10)
        }
        .buttonStyle(.plain)
        .liquidGlassCard(cornerRadius: 12, interactive: true)
    }

    private func runSearch(_ raw: String) async {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            groups = []
            return
        }
        isSearching = true
        defer { isSearching = false }
        groups = (try? await store.client.search(query: trimmed).groups) ?? []
    }

    private func handleSelection(_ item: SearchItemDTO) {
        if item.route.hasPrefix("action:") {
            let action = String(item.route.dropFirst("action:".count))
            switch action {
            case "detect_quotas":
                Task { await store.refreshAgents(force: true) }
                store.selectedDestination = .quotas
            case "open_assistant":
                store.openAssistant(tab: .chat)
            case "toggle_theme":
                let next = store.appearanceMode == "system" ? "dark" : store.appearanceMode == "dark" ? "light" : "system"
                store.setAppearance(next)
            default:
                store.selectedDestination = .settings
            }
        } else if item.route.contains("/papers") {
            store.selectedDestination = .papers
        } else if item.route.contains("/ideas") {
            store.selectedDestination = .ideas
        } else if item.route.contains("/deadlines") {
            store.selectedDestination = .deadlines
        } else if item.route.contains("/news") {
            store.selectedDestination = .news
        }
        dismiss()
    }
}

// MARK: - Native Settings & iOS Scriptable Widget Studio

public struct SettingsAndWidgetView: View {
    @Bindable var store: ResearchHubStore
    @State private var urlDraft: String = ""
    @State private var tokenDraft: String = ""
    @State private var widgetScriptPreview: String = ""

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                Text("设置与跨端同步")
                    .font(.title2.weight(.semibold))

                // Connection Card
                VStack(alignment: .leading, spacing: 12) {
                    Label("本地 / 局域网后端连接", systemImage: "network")
                        .font(.headline)
                    TextField("服务器地址 (http://127.0.0.1:8765)", text: $urlDraft)
                        .textFieldStyle(.roundedBorder)
                    SecureField("访问令牌 RH_ACCESS_TOKEN（本机可留空）", text: $tokenDraft)
                        .textFieldStyle(.roundedBorder)
                    HStack {
                        Button("保存并重新连接") {
                            store.saveConnection(urlString: urlDraft, token: tokenDraft)
                            store.showToast("已保存连接配置")
                        }
                        .liquidGlassButton(prominent: true)
                        Spacer()
                    }
                }
                .padding(16)
                .liquidGlassCard(cornerRadius: 20, tint: .blue)

                // Appearance & CodexBar Quota Preferences
                VStack(alignment: .leading, spacing: 12) {
                    Label("Apple Liquid Glass 外观与额度展示", systemImage: "paintbrush.pointed")
                        .font(.headline)

                    HStack {
                        Text("界面主题")
                        Spacer()
                        Picker("界面主题", selection: Binding(
                            get: { store.appearanceMode },
                            set: { store.setAppearance($0) }
                        )) {
                            Text("跟随系统").tag("system")
                            Text("浅色").tag("light")
                            Text("深色").tag("dark")
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 240)
                    }

                    HStack {
                        Text("CodexBar 额度百分比口径")
                        Spacer()
                        Picker("口径", selection: Binding(
                            get: { store.quotaDisplayMode },
                            set: { store.setQuotaDisplayMode($0) }
                        )) {
                            ForEach(QuotaDisplayMode.allCases) { mode in
                                Text(mode.title).tag(mode)
                            }
                        }
                        .pickerStyle(.segmented)
                        .frame(width: 200)
                    }
                }
                .padding(16)
                .liquidGlassCard(cornerRadius: 20, tint: .indigo)

                // Multi-AI Provider Switches
                VStack(alignment: .leading, spacing: 10) {
                    Label("多 AI 提供商开关（CodexBar 架构）", systemImage: "slider.horizontal.3")
                        .font(.headline)
                    ForEach(store.allAgents) { agent in
                        HStack(spacing: 10) {
                            ProviderMarkBadge(agent: agent, size: 24)
                            VStack(alignment: .leading, spacing: 1) {
                                Text(agent.name)
                                    .font(.subheadline.weight(.medium))
                                Text("\(agent.agentId) · \(agent.source)")
                                    .font(.caption2.monospaced())
                                    .foregroundStyle(.secondary)
                            }
                            Spacer()
                            Toggle("", isOn: Binding(
                                get: { agent.enabled ?? true },
                                set: { store.toggleProviderEnabled(agentId: agent.agentId, enabled: $0) }
                            ))
                            .labelsHidden()
                            .toggleStyle(.switch)
                        }
                        .padding(.vertical, 4)
                    }
                }
                .padding(16)
                .liquidGlassCard(cornerRadius: 20)

                // iOS Scriptable Widget Studio
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        Label("iOS 桌面小组件 (Scriptable)", systemImage: "iphone")
                            .font(.headline)
                        Spacer()
                        Button("拉取并复制脚本") {
                            Task {
                                if let script = try? await store.client.fetchWidgetScript(serverURL: store.serverURLString) {
                                    widgetScriptPreview = script
                                    #if os(macOS)
                                    NSPasteboard.general.clearContents()
                                    NSPasteboard.general.setString(script, forType: .string)
                                    #elseif os(iOS)
                                    UIPasteboard.general.string = script
                                    #endif
                                    store.showToast("已复制带服务地址的 Scriptable 脚本")
                                }
                            }
                        }
                        .liquidGlassButton(prominent: true)
                    }
                    Text("自动注入当前服务端地址（\(store.serverURLString)），兼容 Small / Medium / Large / Lock Screen 4 种尺寸。")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                    if !widgetScriptPreview.isEmpty {
                        Text(String(widgetScriptPreview.prefix(320)) + "…")
                            .font(.caption2.monospaced())
                            .foregroundStyle(.secondary)
                            .padding(10)
                            .background(.primary.opacity(0.05), in: RoundedRectangle(cornerRadius: 10))
                    }
                }
                .padding(16)
                .liquidGlassCard(cornerRadius: 20, tint: .cyan)
            }
            .padding(20)
        }
        .navigationTitle("设置")
        .onAppear {
            urlDraft = store.serverURLString
            tokenDraft = store.accessToken
        }
    }
}
