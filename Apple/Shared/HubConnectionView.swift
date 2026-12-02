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
                if let loginFeedback {
                    Text(loginFeedback)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            Section("远程工作台连接") {
                TextField("服务地址", text: $address, prompt: Text("https://hub.example.com"))
                TextField("用户名", text: $user)
                SecureField("工作台密码", text: $password)
                HStack {
                    Button(saving ? "正在验证…" : "验证并连接") {
                        saving = true
                        Task {
                            defer { saving = false }
                            do {
                                try await store.connect(address: address, user: user, password: password)
                                feedback = "已连接并同步工作台。"
                            } catch {
                                feedback = error.localizedDescription
                            }
                        }
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(saving || address.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)

                    Spacer()

                    Button("复制 iPhone 入口") {
                        if let url = store.connection?.url {
                            var parts = URLComponents(url: url, resolvingAgainstBaseURL: false)
                            parts?.fragment = "overview"
                            if let text = parts?.url?.absoluteString {
                                NSPasteboard.general.clearContents()
                                NSPasteboard.general.setString(text, forType: .string)
                                feedback = "已复制 iPhone HTTPS 入口链接。"
                            }
                        }
                    }
                    .disabled(store.connection == nil)
                }
                if let feedback {
                    Text(feedback)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }
        }
        .formStyle(.grouped)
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
