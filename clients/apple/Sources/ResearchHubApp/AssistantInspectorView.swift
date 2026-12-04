import SwiftUI

/// Non-occluding Split-Screen AI Research Assistant (macOS 26 `.inspector` / iOS 26 `.sheet` detents)
/// with official `GlassEffectContainer` 4-panel switcher: 对话 | 协作 | 模型 | 额度.
public struct AssistantInspectorView: View {
    @Bindable var store: ResearchHubStore
    @State private var draftMessage: String = ""
    @Namespace private var tabNS

    private let quickPrompts = [
        "提炼核心第一性原理并给一个 3 步直觉示例",
        "指出本文最脆弱的 2 个假设及可证伪反例",
        "设计一周最小可复现实验计划（数据/指标/算力）",
    ]

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        VStack(spacing: 0) {
            // Header + GlassEffectContainer 4-Tab Segmented Switcher
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Label("AI 科研助手", systemImage: "sparkles")
                        .font(.headline)
                    Spacer()
                    Button {
                        Task { await store.createNewChatSession() }
                    } label: {
                        Label("新建", systemImage: "plus")
                            .font(.caption)
                    }
                    .liquidGlassButton()

                    Button {
                        withAnimation(AppleLiquidGlass.fluidSpring) {
                            store.isInspectorPresented = false
                        }
                    } label: {
                        Image(systemName: "xmark")
                            .font(.caption.weight(.semibold))
                    }
                    .liquidGlassButton()
                }

                LiquidGlassGroup(spacing: 4) {
                    HStack(spacing: 4) {
                        ForEach(AssistantTab.allCases) { tab in
                            let active = store.assistantTab == tab
                            Button {
                                withAnimation(AppleLiquidGlass.morphSpring) {
                                    store.assistantTab = tab
                                }
                                Task { await store.ensureAssistantReady() }
                            } label: {
                                HStack(spacing: 4) {
                                    Image(systemName: tab.systemImage)
                                        .font(.caption2)
                                    Text(tab.title)
                                        .font(.caption.weight(.medium))
                                }
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 6)
                            }
                            .buttonStyle(.plain)
                            .liquidGlassCapsule(tint: active ? .blue : nil, interactive: true)
                            .liquidGlassMorphID("assistant-tab-\(tab.rawValue)", in: tabNS)
                        }
                    }
                }

                if let ctx = store.activePaperContext {
                    HStack(spacing: 8) {
                        Text(ctx.venueBadge)
                            .font(.caption2.weight(.semibold))
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(Color.indigo.opacity(0.22), in: Capsule())
                        Text(ctx.title)
                            .font(.caption)
                            .lineLimit(1)
                        Spacer()
                        Button {
                            store.activePaperContext = nil
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .foregroundStyle(.secondary)
                        }
                        .buttonStyle(.plain)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 6)
                    .liquidGlassCard(cornerRadius: 12, tint: .indigo)
                }
            }
            .padding(14)

            Divider().opacity(0.25)

            // Active Panel Content
            Group {
                switch store.assistantTab {
                case .chat: chatBody
                case .collab: collabBody
                case .models: modelsBody
                case .quota: quotaBody
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .task {
            await store.ensureAssistantReady()
        }
    }

    // MARK: - 1. Chat Panel

    private var chatBody: some View {
        VStack(spacing: 0) {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 10) {
                    if store.chatMessages.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("快捷科研提问")
                                .font(.caption.weight(.semibold))
                                .foregroundStyle(.secondary)
                            ForEach(quickPrompts, id: \.self) { prompt in
                                Button {
                                    Task { await store.sendChatPrompt(prompt) }
                                } label: {
                                    HStack {
                                        Image(systemName: "sparkles")
                                            .foregroundStyle(.blue)
                                        Text(prompt)
                                            .font(.caption)
                                            .multilineTextAlignment(.leading)
                                        Spacer()
                                    }
                                    .padding(10)
                                }
                                .buttonStyle(.plain)
                                .liquidGlassCard(cornerRadius: 14, tint: .blue, interactive: true)
                            }
                        }
                    } else {
                        ForEach(store.chatMessages) { msg in
                            let isUser = msg.role == "user"
                            VStack(alignment: .leading, spacing: 4) {
                                if !isUser {
                                    HStack {
                                        Text(msg.agentId ?? msg.model ?? "Assistant")
                                            .font(.caption2.weight(.semibold))
                                            .foregroundStyle(.secondary)
                                        Spacer()
                                        Text(msg.status)
                                            .font(.caption2.monospaced())
                                            .foregroundStyle(.secondary)
                                    }
                                }
                                Text(msg.content.isEmpty && msg.status == "streaming" ? "思考中…" : msg.content)
                                    .font(.subheadline)
                                    .textSelection(.enabled)
                                if let err = msg.error, !err.isEmpty {
                                    Text(err)
                                        .font(.caption2)
                                        .foregroundStyle(.red)
                                }
                            }
                            .padding(11)
                            .frame(maxWidth: .infinity, alignment: isUser ? .trailing : .leading)
                            .liquidGlassCard(cornerRadius: 14, tint: isUser ? .blue : nil)
                        }
                    }
                }
                .padding(14)
            }

            Divider().opacity(0.25)

            VStack(spacing: 8) {
                if !store.channels.isEmpty {
                    Picker("通道", selection: $store.selectedChannelId) {
                        ForEach(store.channels) { ch in
                            Text("\(ch.label) (\(ch.kind))").tag(ch.id)
                        }
                    }
                    .pickerStyle(.menu)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }

                HStack(alignment: .bottom, spacing: 8) {
                    TextField("输入科研问题…", text: $draftMessage, axis: .vertical)
                        .lineLimit(1 ... 4)
                        .textFieldStyle(.roundedBorder)
                        .onSubmit {
                            let text = draftMessage
                            draftMessage = ""
                            Task { await store.sendChatPrompt(text) }
                        }

                    Button {
                        let text = draftMessage
                        draftMessage = ""
                        Task { await store.sendChatPrompt(text) }
                    } label: {
                        Image(systemName: store.isSendingChat ? "hourglass" : "arrow.up.circle.fill")
                            .font(.title3)
                    }
                    .liquidGlassButton(prominent: true)
                    .disabled(store.isSendingChat || draftMessage.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
            .padding(12)
        }
    }

    // MARK: - 2. Multi-Agent Collab Panel

    private var collabBody: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text("多 Agent 协作任务")
                        .font(.subheadline.weight(.semibold))
                    Spacer()
                    Button {
                        Task { store.collabRuns = (try? await store.client.fetchCollabRuns().items) ?? [] }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .liquidGlassButton()
                }
                if store.collabRuns.isEmpty {
                    Text("暂无多 Agent 协作运行记录，可在 Web 工作台或 API 发起并行 / 分阶段圆桌协作。")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                } else {
                    ForEach(store.collabRuns) { run in
                        VStack(alignment: .leading, spacing: 6) {
                            HStack {
                                Text(run.goal)
                                    .font(.subheadline.weight(.medium))
                                    .lineLimit(2)
                                Spacer()
                                Text(run.status)
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 7)
                                    .padding(.vertical, 2)
                                    .background(Color.purple.opacity(0.16), in: Capsule())
                            }
                            if let synth = run.synthesis, !synth.isEmpty {
                                Text(synth)
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                                    .lineLimit(4)
                            }
                        }
                        .padding(12)
                        .liquidGlassCard(cornerRadius: 14, tint: .purple)
                    }
                }
            }
            .padding(14)
        }
    }

    // MARK: - 3. Models & Channels Panel

    private var modelsBody: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 10) {
                ForEach(store.channels) { ch in
                    VStack(alignment: .leading, spacing: 4) {
                        HStack {
                            Text(ch.label)
                                .font(.subheadline.weight(.semibold))
                            Spacer()
                            if ch.isDefault {
                                Text("默认")
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 6)
                                    .padding(.vertical, 2)
                                    .background(Color.blue.opacity(0.18), in: Capsule())
                                    .foregroundStyle(.blue)
                            }
                        }
                        Text("\(ch.agentId) · \(ch.kind) · \(ch.model ?? "default")")
                            .font(.caption.monospaced())
                            .foregroundStyle(.secondary)
                    }
                    .padding(11)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .liquidGlassCard(cornerRadius: 14)
                }
            }
            .padding(14)
        }
    }

    // MARK: - 4. Compact CodexBar Quota Panel

    private var quotaBody: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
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

                    Button {
                        Task { await store.refreshAgents(force: true) }
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .liquidGlassButton()
                }

                ForEach(store.visibleAgents) { agent in
                    let accent = AppleLiquidGlass.providerColor(for: agent.agentId, hexOverride: agent.accentHex)
                    VStack(alignment: .leading, spacing: 8) {
                        HStack(spacing: 8) {
                            ProviderMarkBadge(agent: agent, size: 24)
                            Text(agent.name)
                                .font(.subheadline.weight(.semibold))
                            Spacer()
                            Text(agent.statusDisplayText)
                                .font(.caption2.weight(.medium))
                                .foregroundStyle(AppleLiquidGlass.semanticColor(status: agent.status, usedPct: agent.primaryUsedPct))
                        }
                        if !agent.windows.isEmpty {
                            ForEach(agent.windows) { win in
                                QuotaWindowMetricRow(
                                    window: win,
                                    displayMode: store.quotaDisplayMode,
                                    providerAccent: accent,
                                    compact: true
                                )
                            }
                        } else if let balance = agent.resolvedBalance {
                            Text("余额：\(balance.formattedAmount)")
                                .font(.caption.monospacedDigit())
                        }
                    }
                    .padding(11)
                    .liquidGlassCard(cornerRadius: 14, tint: accent)
                }
            }
            .padding(14)
        }
    }
}
