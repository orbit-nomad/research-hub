import AppKit
import SwiftUI

@MainActor
final class WorkspaceController: NSObject, NSWindowDelegate {
    private let store: HubStore
    private let settings = UserDefaults.standard
    private var window: NSWindow?
    var isPinned: Bool { settings.bool(forKey: "workspacePinned") }

    init(store: HubStore) { self.store = store }

    func present() {
        let window = readyWindow()
        fitToScreens()
        NSApp.activate(ignoringOtherApps: true)
        window.makeKeyAndOrderFront(nil)
    }

    func restorePinned() {
        guard store.connection != nil else { return }
        let window = readyWindow()
        fitToScreens()
        window.orderFrontRegardless()
    }

    func setPinned(_ pinned: Bool) {
        settings.set(pinned, forKey: "workspacePinned")
        let window = readyWindow()
        applyPin(to: window)
        present()
    }

    func fitToScreens() {
        guard let window, let screen = window.screen ?? NSScreen.main else { return }
        let visible = screen.visibleFrame
        let width = min(window.frame.width, visible.width)
        let height = min(window.frame.height, visible.height)
        let x = min(max(window.frame.minX, visible.minX), visible.maxX - width)
        let y = min(max(window.frame.minY, visible.minY), visible.maxY - height)
        window.setFrame(CGRect(x: x, y: y, width: width, height: height), display: true)
    }

    func windowWillClose(_ notification: Notification) {
        settings.set(false, forKey: "workspacePinned")
        if let window { applyPin(to: window) }
    }

    private func readyWindow() -> NSWindow {
        if let window { return window }
        let content = WorkspaceView(store: store, pinned: isPinned, pinChanged: { [weak self] in self?.setPinned($0) })
        let controller = NSHostingController(rootView: content)
        controller.view.wantsLayer = true
        controller.view.layer?.backgroundColor = NSColor.clear.cgColor
        let panel = NSWindow(contentViewController: controller)
        panel.title = "Research Hub"
        panel.styleMask = [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView]
        panel.titleVisibility = .hidden
        panel.titlebarAppearsTransparent = true
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.hasShadow = true
        panel.isMovableByWindowBackground = true
        panel.isReleasedWhenClosed = false
        panel.minSize = CGSize(width: 560, height: 420)
        let available = (NSScreen.main?.visibleFrame.size ?? CGSize(width: 1250, height: 875))
        panel.setContentSize(CGSize(width: min(available.width * 0.92, 1440),
                                    height: min(available.height * 0.91, 950)))
        panel.center()
        panel.setFrameAutosaveName("ResearchHubWorkspace")
        panel.delegate = self
        applyPin(to: panel)
        window = panel
        return panel
    }

    private func applyPin(to window: NSWindow) {
        window.level = isPinned ? .floating : .normal
        window.collectionBehavior = isPinned ? [.canJoinAllSpaces, .fullScreenAuxiliary] : [.managed]
    }
}

@MainActor
private struct WorkspaceView: View {
    @ObservedObject var store: HubStore
    @AppStorage("workspacePinned") var pinned = false
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    let pinChanged: (Bool) -> Void

    init(store: HubStore, pinned: Bool, pinChanged: @escaping (Bool) -> Void) {
        self.store = store
        self.pinChanged = pinChanged
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 10) {
                HStack(spacing: 6) {
                    Circle()
                        .fill(store.lastError != nil ? Color.orange : store.dashboard != nil ? Color.green : Color.secondary)
                        .frame(width: 6.5, height: 6.5)
                    Text("Research Hub")
                        .font(.system(size: 13, weight: .semibold))
                }
                Spacer()
                Button {
                    Task { await store.refresh() }
                } label: {
                    Image(systemName: "arrow.clockwise")
                        .font(.system(size: 12, weight: .medium))
                }
                .buttonStyle(.borderless)
                .disabled(store.isLoading)
                .help("刷新摘要数据")

                Button {
                    pinChanged(!pinned)
                } label: {
                    Label(pinned ? "已置顶" : "置顶", systemImage: pinned ? "pin.fill" : "pin")
                        .font(.system(size: 11.5, weight: .medium))
                }
                .buttonStyle(.bordered)
                .tint(pinned ? .accentColor : nil)
                .controlSize(.small)
                .help(pinned ? "取消窗口置顶与跨桌面显示" : "将工作台置顶并跨桌面显示")
            }
            .padding(.leading, 76)
            .padding(.trailing, 14)
            .frame(height: 38)

            Rectangle()
                .fill(Color.primary.opacity(scheme == .dark ? 0.12 : 0.08))
                .frame(height: 0.5)

            if let connection = store.connection {
                HubWebView(connection: connection)
            } else {
                HubConnectionView(store: store)
            }
        }
        .background {
            if reduceTransparency {
                Color(nsColor: .windowBackgroundColor)
            } else {
                #if compiler(>=6.2)
                if #available(macOS 26.0, *) {
                    Color.clear.glassEffect(.regular)
                } else {
                    NativeGlassBackdrop(material: scheme == .dark ? .hudWindow : .popover)
                }
                #else
                NativeGlassBackdrop(material: scheme == .dark ? .hudWindow : .popover)
                #endif
            }
        }
    }
}

struct NativeGlassBackdrop: NSViewRepresentable {
    let material: NSVisualEffectView.Material
    var cornerRadius: CGFloat = 0

    func makeNSView(context: Context) -> NSVisualEffectView {
        let view = NSVisualEffectView()
        view.material = material
        view.blendingMode = .behindWindow
        view.state = .active
        view.isEmphasized = false
        if cornerRadius > 0 {
            view.wantsLayer = true
            view.layer?.cornerRadius = cornerRadius
            view.layer?.cornerCurve = .continuous
            view.layer?.masksToBounds = true
        }
        return view
    }

    func updateNSView(_ nsView: NSVisualEffectView, context: Context) {
        nsView.material = material
        nsView.blendingMode = .behindWindow
        nsView.state = .active
        if cornerRadius > 0 {
            nsView.wantsLayer = true
            nsView.layer?.cornerRadius = cornerRadius
            nsView.layer?.cornerCurve = .continuous
            nsView.layer?.masksToBounds = true
        }
    }
}
