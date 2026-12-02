import SwiftUI

struct QuotaList: View {
    var services: [HubQuota]

    private let labels = ["primary": "主要窗口", "secondary": "次要窗口", "five_hour": "5 小时窗口",
                          "seven_day": "每周窗口", "seven_day_opus": "Opus 每周窗口",
                          "seven_day_sonnet": "Sonnet 每周窗口", "requests": "请求数", "tokens": "Token 数"]

    var body: some View {
        ForEach(services) { service in
            Section(service.label) {
                if !service.configured {
                    Text("等待连接")
                } else if service.windows.isEmpty {
                    Text("服务尚未报告余量")
                }
                if service.status == "stale" { Text("上次观测，等待更新").foregroundStyle(.secondary) }
                ForEach(service.windows) { window in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(labels[window.name] ?? window.name).font(.caption)
                        if let percent = window.usedPercent {
                            ProgressView(value: min(100, max(0, percent)), total: 100)
                                .tint(percent >= 90 ? .red : percent >= 70 ? .orange : .green)
                            Text("已用 \(Int(percent))%").font(.caption2)
                        }
                        if let remaining = window.remaining { Text("剩余 \(Int(remaining))").font(.caption2) }
                        if let reset = window.resetAt, let date = ISO8601DateFormatter().date(from: reset) {
                            Text("重置 \(date.formatted(date: .omitted, time: .shortened))").font(.caption2)
                        }
                    }
                }
            }
        }
    }
}
