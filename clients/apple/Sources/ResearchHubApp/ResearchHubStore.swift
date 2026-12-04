import Foundation
import Observation
import SwiftUI

@Observable
@MainActor
public final class ResearchHubStore {
    // MARK: - Connection & Preferences
    public var serverURLString: String
    public var accessToken: String
    public var appearanceMode: String = "system" // system | light | dark
    public var quotaDisplayMode: QuotaDisplayMode = .used

    // MARK: - Navigation & Chrome State
    public var selectedDestination: HubDestination = .overview
    public var isInspectorPresented: Bool = false
    public var assistantTab: AssistantTab = .chat
    public var isSpotlightPresented: Bool = false
    public var selectedPaper: PaperDTO?
    public var activePaperContext: PaperDTO?

    // MARK: - Domain Data
    public var overview: OverviewDTO?
    public var agentsSnapshot: AgentsSnapshotDTO?
    public var papers: [PaperDTO] = []
    public var currentReading: PaperReadingDTO?
    public var ideas: [IdeaDTO] = []
    public var gpuNodes: [GPUNodeDTO] = []
    public var trainingRuns: [TrainingRunDTO] = []
    public var deadlines: [DeadlineDTO] = []
    public var news: [NewsItemDTO] = []
    public var channels: [ChannelDTO] = []
    public var collabRuns: [CollabRunDTO] = []
    public var activeSession: AssistantSessionDTO?
    public var chatMessages: [AssistantMessageDTO] = []
    public var selectedChannelId: String = ""

    // MARK: - Transient UI State
    public var isRefreshing: Bool = false
    public var isRefreshingQuotas: Bool = false
    public var isSendingChat: Bool = false
    public var toastMessage: String?
    public var lastError: String?

    private var pollingTask: Task<Void, Never>?

    public init() {
        let envURL = ProcessInfo.processInfo.environment["RH_URL"]
        let savedURL = UserDefaults.standard.string(forKey: "rh.serverURL")
        let initial = (envURL?.isEmpty == false ? envURL : nil) ?? savedURL ?? "http://127.0.0.1:8765"
        self.serverURLString = Self.normalizeBaseURL(initial)
        self.accessToken = UserDefaults.standard.string(forKey: "rh.accessToken") ?? ""
        if let savedMode = UserDefaults.standard.string(forKey: "rh.quotaDisplayMode"),
           let parsed = QuotaDisplayMode(rawValue: savedMode)
        {
            self.quotaDisplayMode = parsed
        }
        if let savedTheme = UserDefaults.standard.string(forKey: "rh.appearanceMode") {
            self.appearanceMode = savedTheme
        }
    }

    public var client: ResearchHubAPIClient {
        let url = URL(string: serverURLString) ?? URL(string: "http://127.0.0.1:8765")!
        return ResearchHubAPIClient(baseURL: url, accessToken: accessToken)
    }

    public var preferredColorScheme: ColorScheme? {
        switch appearanceMode {
        case "dark": return .dark
        case "light": return .light
        default: return nil
        }
    }

    public var visibleAgents: [AgentQuotaDTO] {
        let items = agentsSnapshot?.items ?? overview?.agents ?? []
        return items.filter { $0.enabled ?? true }
    }

    public var allAgents: [AgentQuotaDTO] {
        agentsSnapshot?.items ?? overview?.agents ?? []
    }

    /// Worst-case percentage across active providers for the CodexBar-style MenuBarExtra badge.
    public var menuBarPeakPercent: Int? {
        let pcts = visibleAgents.compactMap(\.primaryUsedPct)
        guard let peak = pcts.max() else { return nil }
        return Int(peak.rounded())
    }

    public func saveConnection(urlString: String, token: String) {
        serverURLString = Self.normalizeBaseURL(urlString)
        accessToken = token
        UserDefaults.standard.set(serverURLString, forKey: "rh.serverURL")
        UserDefaults.standard.set(accessToken, forKey: "rh.accessToken")
        Task { await refreshAll() }
    }

    public func setAppearance(_ mode: String) {
        appearanceMode = mode
        UserDefaults.standard.set(mode, forKey: "rh.appearanceMode")
    }

    public func setQuotaDisplayMode(_ mode: QuotaDisplayMode) {
        quotaDisplayMode = mode
        UserDefaults.standard.set(mode.rawValue, forKey: "rh.quotaDisplayMode")
        Task {
            try? await client.updateQuotaSettings(displayMode: mode)
        }
    }

    public func toggleProviderEnabled(agentId: String, enabled: Bool) {
        Task {
            do {
                try await client.updateQuotaSettings(agentEnabled: (agentId, enabled))
                await refreshAgents(force: false)
                showToast(enabled ? "已启用 \(agentId)" : "已隐藏 \(agentId)")
            } catch {
                showToast("更新提供商失败：\(error.localizedDescription)")
            }
        }
    }

    public func startAutoPolling() {
        pollingTask?.cancel()
        pollingTask = Task {
            await refreshAll()
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(45))
                guard !Task.isCancelled else { break }
                await refreshAgents(force: false)
            }
        }
    }

    public func refreshAll() async {
        isRefreshing = true
        defer { isRefreshing = false }
        lastError = nil
        do {
            async let ov = client.fetchOverview()
            async let ag = client.fetchAgents(forceRefresh: false)
            async let ch = client.fetchChannels()
            let (overviewRes, agentsRes, channelsRes) = try await (ov, ag, ch)
            overview = overviewRes
            agentsSnapshot = agentsRes
            if let serverMode = agentsRes.displayMode, let parsed = QuotaDisplayMode(rawValue: serverMode) {
                quotaDisplayMode = parsed
            }
            channels = channelsRes.items
            if selectedChannelId.isEmpty, let first = channels.first(where: { $0.isDefault && $0.enabled }) ?? channels.first(where: \.enabled) {
                selectedChannelId = first.id
            }
        } catch {
            lastError = error.localizedDescription
        }
    }

    public func refreshAgents(force: Bool = true, agentId: String? = nil) async {
        isRefreshingQuotas = true
        defer { isRefreshingQuotas = false }
        do {
            if let agentId {
                agentsSnapshot = try await client.refreshAgent(agentId: agentId)
            } else {
                agentsSnapshot = try await client.fetchAgents(forceRefresh: force)
            }
            if force {
                showToast("多 AI 额度已刷新")
            }
        } catch {
            lastError = error.localizedDescription
            if force { showToast("额度刷新失败：\(error.localizedDescription)") }
        }
    }

    public func loadDestinationData(_ dest: HubDestination) async {
        do {
            switch dest {
            case .overview:
                await refreshAll()
            case .quotas:
                await refreshAgents(force: false)
            case .papers:
                papers = try await client.fetchPapers().items
            case .ideas:
                ideas = try await client.fetchIdeas().items
            case .telemetry:
                async let n = client.fetchGPUNodes()
                async let r = client.fetchTrainingRuns()
                let (nodesRes, runsRes) = try await (n, r)
                gpuNodes = nodesRes.items
                trainingRuns = runsRes.items
            case .deadlines:
                deadlines = try await client.fetchDeadlines().items
            case .news:
                news = try await client.fetchNews().items
            case .settings:
                await refreshAgents(force: false)
            }
        } catch {
            lastError = error.localizedDescription
        }
    }

    public func loadPaperReading(for paper: PaperDTO) async {
        selectedPaper = paper
        currentReading = nil
        do {
            currentReading = try await client.fetchPaperReading(paperId: paper.id)
        } catch {
            lastError = error.localizedDescription
        }
    }

    public func openAssistant(tab: AssistantTab = .chat, paper: PaperDTO? = nil) {
        if let paper {
            activePaperContext = paper
        }
        assistantTab = tab
        withAnimation(AppleLiquidGlass.fluidSpring) {
            isInspectorPresented = true
        }
        Task { await ensureAssistantReady() }
    }

    public func ensureAssistantReady() async {
        if channels.isEmpty {
            channels = (try? await client.fetchChannels().items) ?? []
        }
        if selectedChannelId.isEmpty,
           let def = channels.first(where: { $0.isDefault && $0.enabled }) ?? channels.first(where: \.enabled)
        {
            selectedChannelId = def.id
        }
        if activeSession == nil {
            if let list = try? await client.fetchSessions(), let first = list.items.first,
               let detail = try? await client.fetchSessionDetail(id: first.id)
            {
                activeSession = detail.session
                chatMessages = detail.messages
            }
        }
        if assistantTab == .collab {
            collabRuns = (try? await client.fetchCollabRuns().items) ?? []
        }
    }

    public func createNewChatSession() async {
        do {
            let title = activePaperContext.map { String($0.title.prefix(56)) } ?? "新科研对话"
            let detail = try await client.createSession(
                title: title,
                paperId: activePaperContext?.id,
                channelId: selectedChannelId.isEmpty ? nil : selectedChannelId
            )
            activeSession = detail.session
            chatMessages = detail.messages
        } catch {
            showToast("新建会话失败：\(error.localizedDescription)")
        }
    }

    public func sendChatPrompt(_ text: String) async {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, !isSendingChat else { return }
        isSendingChat = true
        defer { isSendingChat = false }

        if activeSession == nil {
            await createNewChatSession()
        }
        guard let session = activeSession else { return }

        let tempUser = AssistantMessageDTO(
            id: "local-\(UUID().uuidString)",
            role: "user",
            content: trimmed,
            status: "done",
            agentId: nil,
            model: nil,
            error: nil
        )
        chatMessages.append(tempUser)

        do {
            let ack = try await client.sendAssistantMessage(
                sessionId: session.id,
                content: trimmed,
                channelId: selectedChannelId.isEmpty ? nil : selectedChannelId,
                includePaperContext: activePaperContext != nil
            )
            chatMessages.append(ack.assistantMessage)
            let messageId = ack.assistantMessage.id

            for _ in 0 ..< 180 {
                try await Task.sleep(for: .milliseconds(500))
                let polled = try await client.pollAssistantMessage(messageId: messageId)
                if let idx = chatMessages.firstIndex(where: { $0.id == messageId }) {
                    chatMessages[idx] = polled.message
                }
                if polled.message.status != "pending" && polled.message.status != "streaming" {
                    break
                }
            }
        } catch {
            showToast("发送失败：\(error.localizedDescription)")
        }
    }

    public func showToast(_ message: String) {
        toastMessage = message
        Task {
            try? await Task.sleep(for: .seconds(2.8))
            if toastMessage == message {
                withAnimation(AppleLiquidGlass.fluidSpring) {
                    toastMessage = nil
                }
            }
        }
    }

    private static func normalizeBaseURL(_ raw: String) -> String {
        guard var components = URLComponents(string: raw.trimmingCharacters(in: .whitespacesAndNewlines)),
              let scheme = components.scheme?.lowercased(),
              scheme == "http" || scheme == "https",
              components.host != nil
        else {
            return "http://127.0.0.1:8765"
        }
        components.query = nil
        components.fragment = nil
        return (components.string ?? "http://127.0.0.1:8765").trimmingCharacters(in: CharacterSet(charactersIn: "/"))
    }
}
