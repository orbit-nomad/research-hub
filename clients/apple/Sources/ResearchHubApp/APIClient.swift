import Foundation

public enum APIError: LocalizedError, Sendable {
    case invalidURL(String)
    case httpStatus(Int, String)
    case decodingFailed(String)

    public var errorDescription: String? {
        switch self {
        case let .invalidURL(raw): return "无效的服务器地址：\(raw)"
        case let .httpStatus(code, message): return "HTTP \(code)：\(message)"
        case let .decodingFailed(detail): return "数据解析失败：\(detail)"
        }
    }
}

public struct ResearchHubAPIClient: Sendable {
    public let baseURL: URL
    public let accessToken: String

    public init(baseURL: URL, accessToken: String = "") {
        self.baseURL = baseURL
        self.accessToken = accessToken
    }

    private func makeRequest(
        path: String,
        method: String = "GET",
        query: [URLQueryItem] = [],
        body: Data? = nil,
        timeout: TimeInterval = 15
    ) throws -> URLRequest {
        var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false)
        let basePath = (components?.path ?? "").trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        let cleaned = path.hasPrefix("/") ? String(path.dropFirst()) : path
        components?.path = "/" + (basePath.isEmpty ? cleaned : "\(basePath)/\(cleaned)")
        if !query.isEmpty {
            components?.queryItems = query
        }
        guard let url = components?.url else {
            throw APIError.invalidURL(path)
        }
        var request = URLRequest(url: url, timeoutInterval: timeout)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if body != nil {
            request.setValue("application/json; charset=utf-8", forHTTPHeaderField: "Content-Type")
            request.httpBody = body
        }
        if !accessToken.isEmpty {
            request.setValue("Bearer \(accessToken)", forHTTPHeaderField: "Authorization")
        }
        return request
    }

    private func decode<T: Decodable>(_ type: T.Type, from data: Data) throws -> T {
        do {
            return try JSONDecoder().decode(T.self, from: data)
        } catch {
            throw APIError.decodingFailed(error.localizedDescription)
        }
    }

    private func perform<T: Decodable>(
        _ type: T.Type,
        path: String,
        method: String = "GET",
        query: [URLQueryItem] = [],
        body: Data? = nil,
        timeout: TimeInterval = 15
    ) async throws -> T {
        let request = try makeRequest(path: path, method: method, query: query, body: body, timeout: timeout)
        let (data, response) = try await URLSession.shared.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw APIError.httpStatus(0, "无响应")
        }
        guard (200 ..< 300).contains(http.statusCode) else {
            let msg = Self.extractErrorMessage(from: data) ?? HTTPURLResponse.localizedString(forStatusCode: http.statusCode)
            throw APIError.httpStatus(http.statusCode, msg)
        }
        return try decode(T.self, from: data)
    }

    private static func extractErrorMessage(from data: Data) -> String? {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let err = obj["error"] as? [String: Any],
              let message = err["message"] as? String
        else {
            return nil
        }
        return message
    }

    // MARK: - Endpoints

    public func fetchOverview() async throws -> OverviewDTO {
        try await perform(OverviewDTO.self, path: "/api/overview")
    }

    public func fetchAgents(forceRefresh: Bool = false) async throws -> AgentsSnapshotDTO {
        if forceRefresh {
            return try await perform(
                AgentsSnapshotDTO.self,
                path: "/api/agents/refresh",
                method: "POST",
                body: Data("{}".utf8),
                timeout: 20
            )
        }
        return try await perform(AgentsSnapshotDTO.self, path: "/api/agents")
    }

    public func refreshAgent(agentId: String) async throws -> AgentsSnapshotDTO {
        let payload = try JSONSerialization.data(withJSONObject: ["agent_id": agentId])
        return try await perform(
            AgentsSnapshotDTO.self,
            path: "/api/agents/refresh",
            method: "POST",
            body: payload,
            timeout: 20
        )
    }

    public func fetchPapers(venue: String? = nil, distinction: String? = nil, query: String? = nil) async throws -> PapersListDTO {
        var items: [URLQueryItem] = [URLQueryItem(name: "limit", value: "80")]
        if let venue, !venue.isEmpty { items.append(URLQueryItem(name: "venue", value: venue)) }
        if let distinction, !distinction.isEmpty { items.append(URLQueryItem(name: "distinction", value: distinction)) }
        if let query, !query.isEmpty { items.append(URLQueryItem(name: "q", value: query)) }
        return try await perform(PapersListDTO.self, path: "/api/papers", query: items)
    }

    public func fetchPaperReading(paperId: String) async throws -> PaperReadingDTO {
        let encoded = paperId.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? paperId
        return try await perform(PaperReadingDTO.self, path: "/api/papers/\(encoded)/reading")
    }

    public func triggerPaperReading(paperId: String, force: Bool = false) async throws {
        let encoded = paperId.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? paperId
        let body = try JSONSerialization.data(withJSONObject: ["force": force])
        let request = try makeRequest(path: "/api/papers/\(encoded)/reading", method: "POST", body: body)
        let (_, response) = try await URLSession.shared.data(for: request)
        if let http = response as? HTTPURLResponse, !(200 ..< 300).contains(http.statusCode) {
            throw APIError.httpStatus(http.statusCode, "触发精读失败")
        }
    }

    public func savePaperToZotero(paperId: String) async throws {
        let encoded = paperId.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) ?? paperId
        let request = try makeRequest(path: "/api/zotero/papers/\(encoded)", method: "POST", body: Data("{}".utf8))
        let (data, response) = try await URLSession.shared.data(for: request)
        if let http = response as? HTTPURLResponse, !(200 ..< 300).contains(http.statusCode) {
            throw APIError.httpStatus(http.statusCode, Self.extractErrorMessage(from: data) ?? "存入 Zotero 失败")
        }
    }

    public func fetchIdeas(query: String? = nil) async throws -> IdeasListDTO {
        var items = [URLQueryItem(name: "limit", value: "100")]
        if let query, !query.isEmpty { items.append(URLQueryItem(name: "q", value: query)) }
        return try await perform(IdeasListDTO.self, path: "/api/ideas", query: items)
    }

    public func createIdea(title: String, body: String, status: String = "seed") async throws -> IdeaDTO {
        let payload = try JSONSerialization.data(withJSONObject: ["title": title, "body": body, "status": status])
        return try await perform(IdeaDTO.self, path: "/api/ideas", method: "POST", body: payload)
    }

    public func updateIdea(id: Int, baseRevision: Int, title: String, body: String, status: String) async throws -> IdeaDTO {
        let payload = try JSONSerialization.data(withJSONObject: [
            "base_revision": baseRevision,
            "title": title,
            "body": body,
            "status": status,
        ])
        return try await perform(IdeaDTO.self, path: "/api/ideas/\(id)", method: "PATCH", body: payload)
    }

    public func fetchIdeaVersions(id: Int) async throws -> IdeaVersionsDTO {
        try await perform(IdeaVersionsDTO.self, path: "/api/ideas/\(id)/versions")
    }

    public func fetchGPUNodes() async throws -> GPUNodesListDTO {
        try await perform(GPUNodesListDTO.self, path: "/api/telemetry/nodes")
    }

    public func fetchTrainingRuns() async throws -> TrainingRunsListDTO {
        try await perform(TrainingRunsListDTO.self, path: "/api/telemetry/runs")
    }

    public func fetchDeadlines() async throws -> DeadlinesListDTO {
        try await perform(DeadlinesListDTO.self, path: "/api/deadlines", query: [URLQueryItem(name: "limit", value: "100")])
    }

    public func fetchNews(source: String? = nil) async throws -> NewsListDTO {
        var items = [URLQueryItem(name: "limit", value: "80")]
        if let source, !source.isEmpty { items.append(URLQueryItem(name: "source", value: source)) }
        return try await perform(NewsListDTO.self, path: "/api/news", query: items)
    }

    public func search(query: String) async throws -> SearchResponseDTO {
        try await perform(SearchResponseDTO.self, path: "/api/search", query: [URLQueryItem(name: "q", value: query)])
    }

    public func fetchChannels() async throws -> ChannelsListDTO {
        try await perform(ChannelsListDTO.self, path: "/api/channels")
    }

    public func fetchSessions() async throws -> SessionsListDTO {
        try await perform(SessionsListDTO.self, path: "/api/assistant/sessions", query: [URLQueryItem(name: "limit", value: "10")])
    }

    public func fetchSessionDetail(id: String) async throws -> SessionDetailDTO {
        try await perform(SessionDetailDTO.self, path: "/api/assistant/sessions/\(id)")
    }

    public func createSession(title: String, paperId: String? = nil, channelId: String? = nil) async throws -> SessionDetailDTO {
        var payload: [String: Any] = ["title": title]
        if let paperId { payload["paper_id"] = paperId }
        if let channelId, !channelId.isEmpty { payload["channel_id"] = channelId }
        let body = try JSONSerialization.data(withJSONObject: payload)
        return try await perform(SessionDetailDTO.self, path: "/api/assistant/sessions", method: "POST", body: body)
    }

    public func sendAssistantMessage(
        sessionId: String,
        content: String,
        channelId: String?,
        includePaperContext: Bool
    ) async throws -> SendMessageAckDTO {
        var payload: [String: Any] = [
            "content": content,
            "include_paper_context": includePaperContext,
        ]
        if let channelId, !channelId.isEmpty { payload["channel_id"] = channelId }
        let body = try JSONSerialization.data(withJSONObject: payload)
        return try await perform(
            SendMessageAckDTO.self,
            path: "/api/assistant/sessions/\(sessionId)/messages",
            method: "POST",
            body: body
        )
    }

    public func pollAssistantMessage(messageId: String) async throws -> PollMessageDTO {
        try await perform(PollMessageDTO.self, path: "/api/assistant/messages/\(messageId)")
    }

    public func fetchCollabRuns() async throws -> CollabRunsListDTO {
        try await perform(CollabRunsListDTO.self, path: "/api/collab/runs")
    }

    public func updateQuotaSettings(displayMode: QuotaDisplayMode? = nil, agentEnabled: (String, Bool)? = nil) async throws {
        var patch: [String: Any] = [:]
        if let displayMode {
            patch["quota"] = ["display_mode": displayMode.rawValue]
        }
        if let (agentId, enabled) = agentEnabled {
            patch["agents"] = [agentId: ["enabled": enabled]]
        }
        let body = try JSONSerialization.data(withJSONObject: patch)
        let request = try makeRequest(path: "/api/settings", method: "PUT", body: body)
        let (_, response) = try await URLSession.shared.data(for: request)
        if let http = response as? HTTPURLResponse, !(200 ..< 300).contains(http.statusCode) {
            throw APIError.httpStatus(http.statusCode, "更新设置失败")
        }
    }

    public func fetchWidgetScript(serverURL: String, size: String = "large") async throws -> String {
        let request = try makeRequest(
            path: "/api/widget/script",
            query: [
                URLQueryItem(name: "server", value: serverURL),
                URLQueryItem(name: "size", value: size),
            ]
        )
        let (data, response) = try await URLSession.shared.data(for: request)
        if let http = response as? HTTPURLResponse, !(200 ..< 300).contains(http.statusCode) {
            throw APIError.httpStatus(http.statusCode, "获取小组件脚本失败")
        }
        return String(decoding: data, as: UTF8.self)
    }
}
