import SwiftUI

@MainActor
struct HubConnectionView: View {
    @ObservedObject var store: HubStore
    @State private var address = ""
    @State private var user = "hub"
    @State private var password = ""
    @State private var saving = false
    @State private var feedback: String?

    var body: some View {
        Form {
            Section("服务器") {
                TextField("https://hub.example.com", text: $address)
                TextField("用户名", text: $user)
                SecureField("工作台密码", text: $password)
            }
            Button(saving ? "正在验证…" : "验证并连接") {
                saving = true
                Task {
                    defer { saving = false }
                    do {
                        try await store.connect(address: address, user: user, password: password)
                        feedback = "已连接"
                    } catch {
                        feedback = error.localizedDescription
                    }
                }
            }
            .disabled(saving || address.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            if let feedback { Text(feedback).font(.caption).foregroundStyle(.secondary) }
        }
        .navigationTitle("连接设置")
        .onAppear {
            address = store.serverAddress
            user = store.user
            password = store.password
        }
    }
}
