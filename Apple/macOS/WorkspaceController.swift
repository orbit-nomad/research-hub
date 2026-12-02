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
        let panel = NSWindow(contentViewController: NSHostingController(rootView: content))
        panel.title = "Research Hub"
        panel.styleMask = [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView]
        panel.titleVisibility = .hidden
        panel.titlebarAppearsTransparent = true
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
    let pinChanged: (Bool) -> Void

    init(store: HubStore, pinned: Bool, pinChanged: @escaping (Bool) -> Void) {
        self.store = store
        self.pinChanged = pinChanged
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                Text("科研工作台").font(.headline)
                Spacer()
                Button { pinChanged(!pinned) } label: {
                    Label(pinned ? "已固定" : "固定到桌面", systemImage: pinned ? "pin.fill" : "pin")
                }
                .buttonStyle(.bordered)
            }
            .padding(.leading, 74).padding(.trailing, 14).frame(height: 42)
            if let connection = store.connection { HubWebView(connection: connection) }
            else { HubConnectionView(store: store) }
        }
        .background(.regularMaterial)
    }
}
