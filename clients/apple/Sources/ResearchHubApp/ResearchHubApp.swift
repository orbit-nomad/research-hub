import SwiftUI

@main
public struct ResearchHubNativeApp: App {
    @State private var store = ResearchHubStore()

    public init() {}

    public var body: some Scene {
        WindowGroup("Research Hub", id: "main") {
            NavigationShellView(store: store)
                #if os(macOS)
                .frame(minWidth: 900, minHeight: 620)
                #endif
        }
        #if os(macOS)
        .windowStyle(.hiddenTitleBar)
        .defaultSize(width: 1340, height: 860)
        .commands {
            CommandGroup(after: .toolbar) {
                Button("全局命令面板 (Spotlight)") {
                    store.isSpotlightPresented = true
                }
                .keyboardShortcut("k", modifiers: .command)

                Button("切换分屏 AI 科研助手") {
                    withAnimation(AppleLiquidGlass.fluidSpring) {
                        store.isInspectorPresented.toggle()
                    }
                }
                .keyboardShortcut("i", modifiers: [.command, .option])

                Button("刷新多 AI 额度") {
                    Task { await store.refreshAgents(force: true) }
                }
                .keyboardShortcut("r", modifiers: [.command, .shift])
            }
        }
        #endif

        #if os(macOS)
        // CodexBar-style macOS Menu Bar Multi-AI Quota HUD
        MenuBarExtra {
            MenuBarQuotaView(store: store)
        } label: {
            HStack(spacing: 4) {
                Image(systemName: "sparkles")
                if let peak = store.menuBarPeakPercent {
                    Text("\(peak)%")
                        .monospacedDigit()
                }
            }
        }
        .menuBarExtraStyle(.window)

        Settings {
            SettingsAndWidgetView(store: store)
                .frame(width: 580, height: 540)
        }
        #endif
    }
}
