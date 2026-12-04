import Foundation

// MARK: - Navigation & App State

public enum HubDestination: String, CaseIterable, Identifiable, Hashable, Sendable {
    case overview
    case quotas
    case papers
    case ideas
    case telemetry
    case deadlines
    case news
    case settings

    public var id: String { rawValue }

    public var title: String {
        switch self {
        case .overview: "总览"
        case .quotas: "AI 额度"
        case .papers: "顶会论文"
        case .ideas: "Idea Bank"
        case .telemetry: "实验 & GPU"
        case .deadlines: "CCF A 截稿"
        case .news: "科技快讯"
        case .settings: "设置"
        }
    }

    public var systemImage: String {
        switch self {
        case .overview: "square.grid.2x2"
        case .quotas: "gauge.with.dots.needle.67percent"
        case .papers: "doc.text.magnifyingglass"
        case .ideas: "lightbulb"
        case .telemetry: "waveform.path.ecg"
        case .deadlines: "calendar.badge.clock"
        case .news: "newspaper"
        case .settings: "gearshape"
        }
    }

    public var sectionGroup: String {
        switch self {
        case .overview, .quotas, .papers, .ideas: "工作台"
        case .telemetry, .deadlines, .news: "遥测与动态"
        case .settings: "系统与跨端"
        }
    }
}

public enum AssistantTab: String, CaseIterable, Identifiable, Sendable {
    case chat
    case collab
    case models
    case quota

    public var id: String { rawValue }

    public var title: String {
        switch self {
        case .chat: "对话"
        case .collab: "协作"
        case .models: "模型"
        case .quota: "额度"
        }
    }

    public var systemImage: String {
        switch self {
        case .chat: "bubble.left.and.text.bubble.right"
        case .collab: "person.3.sequence"
        case .models: "cpu"
        case .quota: "gauge.medium"
        }
    }
}

public enum QuotaDisplayMode: String, CaseIterable, Identifiable, Codable, Sendable {
    case used
    case remaining

    public var id: String { rawValue }

    public var title: String {
        switch self {
        case .used: "已用 %"
        case .remaining: "剩余 %"
        }
    }

    public var suffix: String {
        switch self {
        case .used: "已用"
        case .remaining: "剩余"
        }
    }
}

// MARK: - CodexBar Multi-AI Quota Models

public struct QuotaWindowDTO: Codable, Identifiable, Hashable, Sendable {
    public let kind: String
    public let label: String?
    public let usedPct: Double
    public let remainingPct: Double?
    public let windowMinutes: Double?
    public let resetsAt: String?
    public let resetLabel: String?
    public let pacePct: Double?
    public let paceDeltaPct: Double?
    public let paceStatus: String?

    public var id: String { "\(kind)-\(label ?? "")" }

    public var displayTitle: String {
        if let label, !label.isEmpty { return label }
        switch kind {
        case "session_5h": return "Session (5h)"
        case "weekly": return "Weekly (7d)"
        case "monthly": return "Monthly"
        case "daily": return "Daily (24h)"
        case "pro_24h": return "Gemini Pro (24h)"
        case "flash_24h": return "Gemini Flash (24h)"
        case "flash_lite_24h": return "Flash Lite (24h)"
        case "opus_7d": return "Opus (7d)"
        case "sonnet_7d": return "Sonnet (7d)"
        case "premium": return "Premium"
        default: return kind
        }
    }

    public var effectiveRemainingPct: Double {
        if let remainingPct { return max(0, min(100, remainingPct)) }
        return max(0, min(100, 100 - usedPct))
    }

    public func displayedPercent(mode: QuotaDisplayMode) -> Double {
        switch mode {
        case .used: max(0, min(100, usedPct))
        case .remaining: effectiveRemainingPct
        }
    }

    enum CodingKeys: String, CodingKey {
        case kind, label
        case usedPct = "used_pct"
        case remainingPct = "remaining_pct"
        case windowMinutes = "window_minutes"
        case resetsAt = "resets_at"
        case resetLabel = "reset_label"
        case pacePct = "pace_pct"
        case paceDeltaPct = "pace_delta_pct"
        case paceStatus = "pace_status"
    }
}

public struct ModelQuotaDTO: Codable, Identifiable, Hashable, Sendable {
    public let modelId: String
    public let tier: String?
    public let usedPct: Double
    public let remainingPct: Double?
    public let resetsAt: String?

    public var id: String { modelId }

    enum CodingKeys: String, CodingKey {
        case modelId = "model_id"
        case tier
        case usedPct = "used_pct"
        case remainingPct = "remaining_pct"
        case resetsAt = "resets_at"
    }
}

public struct QuotaBalanceDTO: Codable, Hashable, Sendable {
    public let amount: Double?
    public let currency: String?
    public let granted: Double?
    public let toppedUp: Double?
    public let unlimited: Bool?

    enum CodingKeys: String, CodingKey {
        case amount, currency, granted, unlimited
        case toppedUp = "topped_up"
    }

    public var formattedAmount: String {
        if unlimited == true { return "Unlimited" }
        guard let amount else { return "—" }
        let symbol: String
        switch (currency ?? "USD").uppercased() {
        case "CNY", "RMB": symbol = "¥"
        case "EUR": symbol = "€"
        case "USD": symbol = "$"
        default: symbol = "\(currency ?? "") "
        }
        return String(format: "%@%.2f", symbol, amount)
    }
}

public struct AgentInstallDTO: Codable, Hashable, Sendable {
    public let cliPath: String?
    public let version: String?
    public let configDirPresent: Bool?

    enum CodingKeys: String, CodingKey {
        case cliPath = "cli_path"
        case version
        case configDirPresent = "config_dir_present"
    }
}

public struct AgentQuotaDTO: Codable, Identifiable, Hashable, Sendable {
    public let agentId: String
    public let name: String
    public let shortMark: String?
    public let accentHex: String?
    public let providerGroup: String?
    public let enabled: Bool?
    public let detected: Bool
    public let install: AgentInstallDTO?
    public let authRoute: String
    public let accountLabel: String?
    public let planType: String?
    public let status: String
    public let exhausted: Bool
    public let rateLimited: Bool
    public let active: Bool
    public let primaryUsedPct: Double?
    public let windows: [QuotaWindowDTO]
    public let modelQuotas: [ModelQuotaDTO]?
    public let balance: QuotaBalanceDTO?
    public let credits: QuotaBalanceDTO?
    public let burnRatePctPerHour: Double?
    public let paceStatus: String?
    public let resetsAt: String?
    public let source: String
    public let sourceMode: String
    public let checkedAt: String?
    public let error: String?
    public let stale: Bool?

    public var id: String { agentId }

    public var mark: String {
        if let shortMark, !shortMark.isEmpty { return shortMark }
        switch agentId {
        case "claude_code": return "CC"
        case "codex": return "CX"
        case "antigravity": return "AG"
        case "deepseek_harness": return "DS"
        case "gemini": return "GM"
        case "copilot": return "CP"
        case "cursor": return "CR"
        case "openrouter": return "OR"
        case "kimi": return "KM"
        default: return String(agentId.prefix(2)).uppercased()
        }
    }

    public var resolvedBalance: QuotaBalanceDTO? {
        balance ?? credits
    }

    public var statusDisplayText: String {
        switch status {
        case "ok": return "在线"
        case "warning": return "偏高"
        case "critical": return "告急"
        case "exhausted": return "耗尽"
        case "unavailable": return "未配置"
        default:
            switch authRoute {
            case "relay": return "中转"
            case "api": return "API"
            case "account": return "账号"
            default: return detected ? "就绪" : "未安装"
            }
        }
    }

    enum CodingKeys: String, CodingKey {
        case agentId = "agent_id"
        case name
        case shortMark = "short_mark"
        case accentHex = "accent_hex"
        case providerGroup = "provider_group"
        case enabled, detected, install
        case authRoute = "auth_route"
        case accountLabel = "account_label"
        case planType = "plan_type"
        case status, exhausted
        case rateLimited = "rate_limited"
        case active
        case primaryUsedPct = "primary_used_pct"
        case windows
        case modelQuotas = "model_quotas"
        case balance, credits
        case burnRatePctPerHour = "burn_rate_pct_per_hour"
        case paceStatus = "pace_status"
        case resetsAt = "resets_at"
        case source
        case sourceMode = "source_mode"
        case checkedAt = "checked_at"
        case error, stale
    }
}

public struct QuotaThresholdsDTO: Codable, Hashable, Sendable {
    public let warnPct: Double
    public let criticalPct: Double
    public let autoPauseThreshold: Double

    enum CodingKeys: String, CodingKey {
        case warnPct = "warn_pct"
        case criticalPct = "critical_pct"
        case autoPauseThreshold = "auto_pause_threshold"
    }
}

public struct QuotaSummaryDTO: Codable, Hashable, Sendable {
    public let totalProviders: Int?
    public let enabledProviders: Int?
    public let activeProviders: Int?
    public let healthyCount: Int?
    public let warningCount: Int?
    public let criticalCount: Int?
    public let exhaustedCount: Int?

    enum CodingKeys: String, CodingKey {
        case totalProviders = "total_providers"
        case enabledProviders = "enabled_providers"
        case activeProviders = "active_providers"
        case healthyCount = "healthy_count"
        case warningCount = "warning_count"
        case criticalCount = "critical_count"
        case exhaustedCount = "exhausted_count"
    }
}

public struct AgentsSnapshotDTO: Codable, Sendable {
    public let items: [AgentQuotaDTO]
    public let paused: Bool
    public let pauseReason: String?
    public let thresholds: QuotaThresholdsDTO?
    public let refreshSeconds: Int?
    public let sourceMode: String?
    public let updatedAt: String?
    public let lastError: String?
    public let stale: Bool?
    public let displayMode: String?
    public let codexbarCliAvailable: Bool?
    public let summary: QuotaSummaryDTO?

    enum CodingKeys: String, CodingKey {
        case items, paused, thresholds, stale, summary
        case pauseReason = "pause_reason"
        case refreshSeconds = "refresh_seconds"
        case sourceMode = "source_mode"
        case updatedAt = "updated_at"
        case lastError = "last_error"
        case displayMode = "display_mode"
        case codexbarCliAvailable = "codexbar_cli_available"
    }
}

// MARK: - Papers & 14-Section Deep Reading

public struct PaperDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let title: String
    public let authors: [String]?
    public let venue: String
    public let venueYear: Int
    public let distinction: String
    public let abstract: String?
    public let arxivUrl: String?
    public let topics: [String]?
    public let hasReading: Bool?
    public let readingStatus: String?
    public let firstSeenAt: String?

    enum CodingKeys: String, CodingKey {
        case id, title, authors, venue, distinction, abstract, topics
        case venueYear = "venue_year"
        case arxivUrl = "arxiv_url"
        case hasReading = "has_reading"
        case readingStatus = "reading_status"
        case firstSeenAt = "first_seen_at"
    }

    public var venueBadge: String {
        "\(venue) \(venueYear) · \(distinction.uppercased())"
    }
}

public struct PapersListDTO: Codable, Sendable {
    public let items: [PaperDTO]
    public let total: Int?
    public let sourceMode: String?

    enum CodingKeys: String, CodingKey {
        case items, total
        case sourceMode = "source_mode"
    }
}

public struct ReadingSectionDTO: Codable, Identifiable, Hashable, Sendable {
    public let index: Int
    public let title: String
    public let body: String

    public var id: Int { index }
}

public struct PaperReadingDTO: Codable, Sendable {
    public let paperId: String?
    public let status: String
    public let sections: [ReadingSectionDTO]?
    public let error: String?
    public let updatedAt: String?

    enum CodingKeys: String, CodingKey {
        case status, sections, error
        case paperId = "paper_id"
        case updatedAt = "updated_at"
    }
}

// MARK: - Ideas

public struct IdeaDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: Int
    public let title: String
    public let body: String
    public let status: String
    public let tags: [String]?
    public let paperId: String?
    public let originalExcerpt: String?
    public let originType: String?
    public let revision: Int
    public let pinned: Bool?
    public let updatedAt: String?

    enum CodingKeys: String, CodingKey {
        case id, title, body, status, tags, revision, pinned
        case paperId = "paper_id"
        case originalExcerpt = "original_excerpt"
        case originType = "origin_type"
        case updatedAt = "updated_at"
    }
}

public struct IdeasListDTO: Codable, Sendable {
    public let items: [IdeaDTO]
    public let total: Int?
}

public struct IdeaVersionDTO: Codable, Identifiable, Hashable, Sendable {
    public let revision: Int
    public let title: String
    public let body: String
    public let status: String
    public let createdAt: String?

    public var id: Int { revision }

    enum CodingKeys: String, CodingKey {
        case revision, title, body, status
        case createdAt = "created_at"
    }
}

public struct IdeaVersionsDTO: Codable, Sendable {
    public let items: [IdeaVersionDTO]
}

// MARK: - Telemetry & Training Runs

public struct GPUDeviceDTO: Codable, Identifiable, Hashable, Sendable {
    public let index: Int
    public let name: String
    public let utilPct: Double?
    public let memUsedMb: Double?
    public let memTotalMb: Double?
    public let tempC: Double?
    public let powerW: Double?
    public let powerLimitW: Double?

    public var id: Int { index }

    enum CodingKeys: String, CodingKey {
        case index, name
        case utilPct = "util_pct"
        case memUsedMb = "mem_used_mb"
        case memTotalMb = "mem_total_mb"
        case tempC = "temp_c"
        case powerW = "power_w"
        case powerLimitW = "power_limit_w"
    }
}

public struct GPUNodeDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let name: String
    public let kind: String
    public let status: String?
    public let gpus: [GPUDeviceDTO]?
    public let lastSeenAt: String?

    enum CodingKeys: String, CodingKey {
        case id, name, kind, status, gpus
        case lastSeenAt = "last_seen_at"
    }
}

public struct GPUNodesListDTO: Codable, Sendable {
    public let items: [GPUNodeDTO]
}

public struct GPUOverviewDTO: Codable, Hashable, Sendable {
    public let nodesOnline: Int
    public let gpusTotal: Int
    public let gpusBusy: Int
    public let avgUtilPct: Double
    public let hottestC: Double
    public let isDemo: Bool?

    enum CodingKeys: String, CodingKey {
        case nodesOnline = "nodes_online"
        case gpusTotal = "gpus_total"
        case gpusBusy = "gpus_busy"
        case avgUtilPct = "avg_util_pct"
        case hottestC = "hottest_c"
        case isDemo = "is_demo"
    }
}

public struct MetricStatDTO: Codable, Hashable, Sendable {
    public let step: Int?
    public let value: Double?
}

public struct TrainingRunDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let name: String
    public let project: String?
    public let status: String
    public let summary: [String: MetricStatDTO]?
    public let updatedAt: String?

    enum CodingKeys: String, CodingKey {
        case id, name, project, status, summary
        case updatedAt = "updated_at"
    }
}

public struct TrainingRunsListDTO: Codable, Sendable {
    public let items: [TrainingRunDTO]
}

// MARK: - Deadlines & News

public struct FlexibleID: Codable, Hashable, Sendable {
    public let rawValue: String

    public init(_ rawValue: String) {
        self.rawValue = rawValue
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if let str = try? container.decode(String.self) {
            self.rawValue = str
        } else if let num = try? container.decode(Int.self) {
            self.rawValue = String(num)
        } else {
            self.rawValue = UUID().uuidString
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(rawValue)
    }
}

public struct DeadlineDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: FlexibleID?
    public let confTitle: String
    public let confFullName: String?
    public let year: Int
    public let place: String?
    public let deadlineUtc: String?
    public let timezone: String?
    public let secondsLeft: Int?
    public let urgency: String
    public let link: String?

    public var idValue: String { id?.rawValue ?? "\(confTitle)-\(year)-\(deadlineUtc ?? "")" }

    enum CodingKeys: String, CodingKey {
        case id, year, place, urgency, link
        case confTitle = "conf_title"
        case confFullName = "conf_full_name"
        case deadlineUtc = "deadline_utc"
        case timezone = "original_timezone"
        case secondsLeft = "seconds_left"
    }
}

public struct DeadlinesListDTO: Codable, Sendable {
    public let items: [DeadlineDTO]
}

public struct NewsItemDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: FlexibleID
    public let source: String
    public let title: String
    public let summary: String?
    public let url: String?
    public let publishedAt: String?

    enum CodingKeys: String, CodingKey {
        case id, source, title, summary, url
        case publishedAt = "published_at"
    }
}

public struct NewsListDTO: Codable, Sendable {
    public let items: [NewsItemDTO]
}

// MARK: - Overview & Search

public struct OverviewDTO: Codable, Sendable {
    public let agents: [AgentQuotaDTO]
    public let gpu: GPUOverviewDTO
    public let runs: [TrainingRunDTO]
    public let deadlines: [DeadlineDTO]
    public let papers: [PaperDTO]
    public let ideas: [IdeaDTO]
    public let news: [NewsItemDTO]
}

public struct SearchItemDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let title: String
    public let subtitle: String?
    public let route: String
}

public struct SearchGroupDTO: Codable, Identifiable, Sendable {
    public let type: String
    public let items: [SearchItemDTO]
    public var id: String { type }
}

public struct SearchResponseDTO: Codable, Sendable {
    public let q: String
    public let groups: [SearchGroupDTO]
}

// MARK: - Channels, Assistant & Collab

public struct ChannelDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let agentId: String
    public let kind: String
    public let label: String
    public let protocolName: String
    public let baseUrl: String?
    public let model: String?
    public let hasApiKey: Bool?
    public let apiKeyMasked: String?
    public let enabled: Bool
    public let isDefault: Bool

    enum CodingKeys: String, CodingKey {
        case id, kind, label, model, enabled
        case agentId = "agent_id"
        case protocolName = "protocol"
        case baseUrl = "base_url"
        case hasApiKey = "has_api_key"
        case apiKeyMasked = "api_key_masked"
        case isDefault = "is_default"
    }
}

public struct ChannelsListDTO: Codable, Sendable {
    public let items: [ChannelDTO]
}

public struct AssistantSessionDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let title: String
    public let paperId: String?
    public let channelId: String?

    enum CodingKeys: String, CodingKey {
        case id, title
        case paperId = "paper_id"
        case channelId = "channel_id"
    }
}

public struct AssistantMessageDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let role: String
    public let content: String
    public let status: String
    public let agentId: String?
    public let model: String?
    public let error: String?

    enum CodingKeys: String, CodingKey {
        case id, role, content, status, model, error
        case agentId = "agent_id"
    }
}

public struct SessionDetailDTO: Codable, Sendable {
    public let session: AssistantSessionDTO
    public let messages: [AssistantMessageDTO]
}

public struct SessionsListDTO: Codable, Sendable {
    public let items: [AssistantSessionDTO]
}

public struct SendMessageAckDTO: Codable, Sendable {
    public let assistantMessage: AssistantMessageDTO
    public let pollUrl: String

    enum CodingKeys: String, CodingKey {
        case assistantMessage = "assistant_message"
        case pollUrl = "poll_url"
    }
}

public struct PollMessageDTO: Codable, Sendable {
    public let message: AssistantMessageDTO
    public let nextSeq: Int?

    enum CodingKeys: String, CodingKey {
        case message
        case nextSeq = "next_seq"
    }
}

public struct CollabTurnDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String?
    public let role: String
    public let agentId: String?
    public let status: String
    public let output: String?
    public let error: String?
    public let stage: Int?

    public var idValue: String { id ?? "\(role)-\(stage ?? 0)" }

    enum CodingKeys: String, CodingKey {
        case id, role, status, output, error, stage
        case agentId = "agent_id"
    }
}

public struct CollabRunDTO: Codable, Identifiable, Hashable, Sendable {
    public let id: String
    public let goal: String
    public let mode: String
    public let status: String
    public let pauseReason: String?
    public let synthesis: String?
    public let turns: [CollabTurnDTO]?

    enum CodingKeys: String, CodingKey {
        case id, goal, mode, status, synthesis, turns
        case pauseReason = "pause_reason"
    }
}

public struct CollabRunsListDTO: Codable, Sendable {
    public let items: [CollabRunDTO]
}

// MARK: - Formatting Helpers

public enum Formatters {
    public static func countdown(seconds: Int?) -> String {
        guard let seconds else { return "TBD" }
        if seconds <= 0 { return "已截止" }
        let days = seconds / 86_400
        let hours = (seconds % 86_400) / 3_600
        let mins = (seconds % 3_600) / 60
        if days > 0 { return "\(days)d \(hours)h" }
        if hours > 0 { return "\(hours)h \(mins)m" }
        return "\(max(1, mins))m"
    }

    public static func relativeReset(iso: String?, fallbackLabel: String? = nil) -> String {
        if let fallbackLabel, !fallbackLabel.isEmpty { return fallbackLabel }
        guard let iso else { return "" }
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        let date = parser.date(from: iso) ?? ISO8601DateFormatter().date(from: iso)
        guard let date else { return "" }
        let delta = Int(date.timeIntervalSinceNow)
        if delta <= 0 { return "即将重置" }
        let days = delta / 86_400
        let hours = (delta % 86_400) / 3_600
        let mins = (delta % 3_600) / 60
        if days > 0 { return "\(days)d \(hours)h 后重置" }
        if hours > 0 { return "\(hours)h \(mins)m 后重置" }
        return "\(max(1, mins))m 后重置"
    }
}
