import AppKit
import ServiceManagement
import SwiftUI

@MainActor
struct HubConnectionView: View {
    @ObservedObject var store: HubStore
    @State private var address = ""
    @State private var user = "hub"
    @State private var password = ""
    @State private var saving = false
    @State private var feedback: String?
    @State private var loginStatus = SMAppService.mainApp.status
    @State private var loginFeedback: String?

    var body: some View {
        Form {
            Section("通用") {
                Toggle("登录 Mac 时启动", isOn: Binding(
                    get: { loginStatus == .enabled || loginStatus == .requiresApproval },
                    set: setLaunchAtLogin
                ))
                if loginStatus == .requiresApproval {
                    Button("打开系统的登录项设置") { SMAppService.openSystemSettingsLoginItems() }
                }
                if let loginFeedback { Text(loginFeedback).font(.caption).foregroundStyle(.secondary) }
            }
            Section("远程连接") {
                TextField("https://hub.example.com", text: $address)
                TextField("用户名", text: $user)
                SecureField("工作台密码", text: $password)
                Button("复制 iPhone 工作台链接") {
                    if let url = store.connection?.url {
                        var parts = URLComponents(url: url, resolvingAgainstBaseURL: false)
                        parts?.fragment = "overview"
                        if let text = parts?.url?.absoluteString {
                            NSPasteboard.general.clearContents()
                            NSPasteboard.general.setString(text, forType: .string)
                            feedback = "已复制"
                        }
                    }
                }
                .disabled(store.connection == nil)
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
            loginStatus = SMAppService.mainApp.status
            address = store.serverAddress
            user = store.user
            password = store.password
        }
    }

    private func setLaunchAtLogin(_ enabled: Bool) {
        Task {
            do {
                if enabled { try SMAppService.mainApp.register() }
                else { try await SMAppService.mainApp.unregister() }
                loginFeedback = nil
            } catch {
                loginFeedback = error.localizedDescription
            }
            loginStatus = SMAppService.mainApp.status
        }
    }
}
