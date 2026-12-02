import Foundation
import Security
import SwiftUI

enum HubConnectionError: LocalizedError {
    case address
    case origin
    case response(Int)

    var errorDescription: String? {
        switch self {
        case .address: return "请输入 HTTPS 工作台地址。"
        case .origin: return "服务器跳转到了其他地址，请直接配置最终的 HTTPS 地址。"
        case .response(401), .response(403): return "连接未获授权。请检查工作台用户名和密码。"
        case .response(let code): return "工作台返回 HTTP \(code)。"
        }
    }
}

struct HubConnection: Equatable {
    let url: URL
    let user: String
    let password: String

    init(address: String, user: String, password: String) throws {
        guard var parts = URLComponents(string: address.trimmingCharacters(in: .whitespacesAndNewlines)),
              parts.scheme == "https", parts.host != nil, parts.user == nil, parts.password == nil,
              !user.contains(":") else { throw HubConnectionError.address }
        parts.query = nil
        parts.fragment = nil
        guard let url = parts.url else { throw HubConnectionError.address }
        self.url = url
        self.user = user
        self.password = password
    }

    func sameOrigin(as target: URL) -> Bool {
        target.scheme == url.scheme && target.host?.lowercased() == url.host?.lowercased()
            && (target.port ?? 443) == (url.port ?? 443)
    }

    func endpoint(_ path: String) -> URL {
        path.split(separator: "/").reduce(url) { $0.appendingPathComponent(String($1)) }
    }

    func request(_ url: URL) -> URLRequest {
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        if !password.isEmpty {
            request.setValue("Basic " + Data("\(user):\(password)".utf8).base64EncodedString(),
                             forHTTPHeaderField: "Authorization")
        }
        return request
    }
}

private final class HubSessionDelegate: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

@MainActor
final class HubStore: ObservableObject {
    @Published private(set) var dashboard: HubDashboard?
    @Published private(set) var quota: [HubQuota] = []
    @Published private(set) var lastError: String?
    @Published private(set) var quotaError: String?
    @Published private(set) var isLoading = false
    @Published private(set) var serverAddress = UserDefaults.standard.string(forKey: "hubAddress") ?? ""
    @Published private(set) var user = UserDefaults.standard.string(forKey: "hubUser") ?? "hub"
    private(set) var password = HubKeychain.read()
    private var connectionVersion = UUID()
    private var refreshingVersion: UUID?
    private let session = URLSession(configuration: .ephemeral, delegate: HubSessionDelegate(), delegateQueue: nil)

    var connection: HubConnection? {
        try? HubConnection(address: serverAddress, user: user, password: password)
    }

    func connect(address: String, user: String, password: String) async throws {
        let candidate = try HubConnection(address: address, user: user, password: password)
        let version = UUID()
        connectionVersion = version
        refreshingVersion = version
        isLoading = true
        defer {
            if connectionVersion == version { isLoading = false; refreshingVersion = nil }
        }
        let result: HubDashboard = try await fetch(candidate, "api/dashboard")
        try Task.checkCancellation()
        guard connectionVersion == version else { return }
        try HubKeychain.write(password)
        self.password = password
        self.user = user
        serverAddress = candidate.url.absoluteString
        UserDefaults.standard.set(serverAddress, forKey: "hubAddress")
        UserDefaults.standard.set(user, forKey: "hubUser")
        dashboard = result
        lastError = nil
        quota = []
        await fetchQuota(candidate, version: version)
    }

    func refresh() async {
        guard let connection, refreshingVersion == nil else { return }
        let version = connectionVersion
        refreshingVersion = version
        isLoading = true
        defer {
            if connectionVersion == version { isLoading = false; refreshingVersion = nil }
        }
        do {
            let result: HubDashboard = try await fetch(connection, "api/dashboard")
            guard !Task.isCancelled, connectionVersion == version else { return }
            dashboard = result
            lastError = nil
        } catch {
            if !Task.isCancelled && connectionVersion == version { lastError = error.localizedDescription }
        }
        if !Task.isCancelled && connectionVersion == version { await fetchQuota(connection, version: version) }
    }

    private func fetchQuota(_ connection: HubConnection, version: UUID) async {
        do {
            let result: HubQuotaResponse = try await fetch(connection, "api/ai/quota")
            guard !Task.isCancelled && connectionVersion == version else { return }
            quota = result.providers
            quotaError = nil
        } catch {
            if !Task.isCancelled && connectionVersion == version { quotaError = error.localizedDescription }
        }
    }

    private func fetch<T: Decodable>(_ connection: HubConnection, _ path: String) async throws -> T {
        let (data, response) = try await session.data(for: connection.request(connection.endpoint(path)))
        guard let http = response as? HTTPURLResponse else { throw HubConnectionError.response(0) }
        guard !(300..<400).contains(http.statusCode) else { throw HubConnectionError.origin }
        guard http.statusCode == 200 else { throw HubConnectionError.response(http.statusCode) }
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(T.self, from: data)
    }
}

private enum HubKeychain {
    static let query: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: Bundle.main.bundleIdentifier ?? "ResearchHub",
        kSecAttrAccount as String: "workbench-password"]

    static func read() -> String {
        var request = query
        request[kSecReturnData as String] = true
        request[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        guard SecItemCopyMatching(request as CFDictionary, &result) == errSecSuccess, let bytes = result as? Data else {
            return ""
        }
        return String(decoding: bytes, as: UTF8.self)
    }

    static func write(_ password: String) throws {
        let changes = [kSecValueData as String: Data(password.utf8)]
        var code = SecItemUpdate(query as CFDictionary, changes as CFDictionary)
        if code == errSecItemNotFound {
            let item = query.merging(changes) { _, new in new }
            code = SecItemAdd(item as CFDictionary, nil)
        }
        guard code == errSecSuccess else { throw NSError(domain: NSOSStatusErrorDomain, code: Int(code)) }
    }
}
