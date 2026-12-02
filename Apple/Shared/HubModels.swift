import Foundation

struct HubDashboard: Decodable {
    var papers: [HubPaper]
    var experiments: [HubExperiment]
    var gpus: [HubHost]
    var news: [HubArticle]
    var deadlines: [HubDeadline]
    var ideas: [HubIdea]
    var updatedAt: String
    var preferences: HubAppearance?
}

struct HubAppearance: Decodable {
    let theme: String?
    let opacity: Double?
    let blur: Bool?
}

struct HubPaper: Decodable, Identifiable {
    let id, title, venue, award, url, summary, date: String
    let authors, evidenceUrl, pdfUrl, summaryStatus: String?
}

struct HubExperiment: Decodable, Identifiable {
    let id, name, host, status: String
    let progress: Double?
    let logs: [String]
}

struct HubHost: Decodable, Identifiable {
    let id, name: String
    let online: Bool
    let gpus: [HubGPU]
}

struct HubGPU: Decodable, Identifiable {
    let index: Int
    var id: Int { index }
    let name: String
    let utilization, memoryUsedMb, memoryTotalMb, temperatureC: Double?
}

struct HubDeadline: Decodable, Identifiable {
    let id, conference, title, deadline, url: String
    let round, timezone: String?
}

struct HubArticle: Decodable, Identifiable {
    let id, source, title, url: String
    let publishedAt, excerpt: String?
}

struct HubIdea: Decodable, Identifiable {
    let id, title, body: String
}

struct HubQuota: Decodable, Identifiable {
    let id, label, status: String
    let configured: Bool
    let windows: [HubQuotaWindow]
}

struct HubQuotaWindow: Decodable, Identifiable {
    let name: String
    var id: String { name }
    let usedPercent, remaining: Double?
    let resetAt: String?
}

struct HubQuotaResponse: Decodable {
    let providers: [HubQuota]
}
