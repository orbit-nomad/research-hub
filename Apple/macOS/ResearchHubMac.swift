import AppKit
import Combine
import SwiftUI

@main
@MainActor
enum ResearchHubMac {
    static func main() {
        let app = NSApplication.shared
        let delegate = HubAppDelegate()
        app.delegate = delegate
        app.setActivationPolicy(.accessory)
        withExtendedLifetime(delegate) { app.run() }
    }
}

@MainActor
final class HubAppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    private let store = HubStore()
    private let defaults = UserDefaults.standard
    private var statusItem: NSStatusItem!
    private var hud: ResearchHUD!
    private var workspace: WorkspaceController!
    private var preferences: NSWindow?
    private var themeSubscription: AnyCancellable?
    private var refreshTask: Task<Void, Never>?

    func applicationDidFinishLaunching(_ notification: Notification) {
        themeSubscription = store.$dashboard.map { $0?.preferences?.theme }.removeDuplicates().sink { theme in
            switch theme {
            case "light": NSApp.appearance = NSAppearance(named: .aqua)
            case "dark": NSApp.appearance = NSAppearance(named: .darkAqua)
            default: NSApp.appearance = nil
            }
        }
        workspace = WorkspaceController(store: store)
        hud = ResearchHUD(store: store,
                          open: { [weak self] in self?.showWorkspace() },
                          settings: { [weak self] in self?.showSettings() })
        buildMainMenu()
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        statusItem.button?.image = NSImage(systemSymbolName: "rectangle.3.group",
                                            accessibilityDescription: "Research Hub 工作台")
        statusItem.button?.toolTip = "Research Hub"
        let menu = NSMenu()
        menu.delegate = self
        statusItem.menu = menu
        if !defaults.bool(forKey: "hudHidden") { hud.show() }
        if workspace.isPinned { workspace.restorePinned() }
        NotificationCenter.default.addObserver(self, selector: #selector(screensChanged),
            name: NSApplication.didChangeScreenParametersNotification, object: nil)
        NSWorkspace.shared.notificationCenter.addObserver(self, selector: #selector(screensChanged),
            name: NSWorkspace.activeSpaceDidChangeNotification, object: nil)
        refreshTask = Task { [weak self] in
            while !Task.isCancelled {
                guard let self else { return }
                if !self.store.serverAddress.isEmpty { await self.store.refresh() }
                try? await Task.sleep(nanoseconds: 20_000_000_000)
            }
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        refreshTask?.cancel()
        NotificationCenter.default.removeObserver(self)
        NSWorkspace.shared.notificationCenter.removeObserver(self)
    }

    private func item(_ title: String, _ action: Selector, _ key: String = "") -> NSMenuItem {
        let i = NSMenuItem(title: title, action: action, keyEquivalent: key)
        i.target = self
        return i
    }

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        menu.addItem(item("打开完整工作台", #selector(showWorkspace)))
        let pin = item("固定工作台到桌面", #selector(togglePin))
        pin.state = workspace.isPinned ? .on : .off
        menu.addItem(pin)
        let hudItem = item("在屏幕顶部显示状态条", #selector(toggleHUD))
        hudItem.state = hud.panel.isVisible ? .on : .off
        menu.addItem(hudItem)
        let screens = NSMenu()
        for screen in NSScreen.screens {
            let choice = item(screen.localizedName, #selector(placeHUD(_:)))
            choice.representedObject = screen.hubIdentifier
            choice.state = screen.hubIdentifier == hud.display?.hubIdentifier ? .on : .off
            screens.addItem(choice)
        }
        let onScreen = NSMenuItem(title: "状态条所在显示器", action: nil, keyEquivalent: "")
        onScreen.submenu = screens
        menu.addItem(onScreen)
        menu.addItem(.separator())
        menu.addItem(item("连接设置…", #selector(showSettings), ","))
        menu.addItem(item("退出 Research Hub", #selector(quit), "q"))
    }

    private func buildMainMenu() {
        let main = NSMenu()
        let app = NSMenuItem()
        let appMenu = NSMenu()
        app.submenu = appMenu
        appMenu.addItem(item("连接设置…", #selector(showSettings), ","))
        appMenu.addItem(item("退出 Research Hub", #selector(quit), "q"))
        main.addItem(app)
        let edit = NSMenuItem()
        edit.title = "编辑"
        let editMenu = NSMenu(title: "编辑")
        for (title, action, key) in [("撤销", "undo:", "z"), ("剪切", "cut:", "x"),
                                     ("复制", "copy:", "c"), ("粘贴", "paste:", "v"),
                                     ("全选", "selectAll:", "a")] {
            editMenu.addItem(withTitle: title, action: NSSelectorFromString(action), keyEquivalent: key)
        }
        edit.submenu = editMenu
        main.addItem(edit)
        NSApp.mainMenu = main
    }

    @objc private func placeHUD(_ sender: NSMenuItem) {
        if let id = sender.representedObject as? String {
            defaults.set(id, forKey: "hudScreen")
            defaults.set(false, forKey: "hudHidden")
            hud.show()
        }
    }

    @objc private func screensChanged() {
        if hud.panel.isVisible { hud.reposition() }
        workspace.fitToScreens()
    }

    @objc private func toggleHUD() {
        let hide = hud.panel.isVisible
        defaults.set(hide, forKey: "hudHidden")
        if hide { hud.hide() } else { hud.show() }
    }

    @objc private func togglePin() {
        guard !store.serverAddress.isEmpty else { showSettings(); return }
        workspace.setPinned(!workspace.isPinned)
    }

    @objc private func showWorkspace() {
        hud.collapse()
        guard !store.serverAddress.isEmpty else { showSettings(); return }
        workspace.present()
    }

    @objc private func showSettings() {
        hud.collapse()
        if preferences == nil {
            let view = HubConnectionView(store: store)
                .padding(8)
                .frame(minWidth: 430, minHeight: 250)
            let window = NSWindow(contentViewController: NSHostingController(rootView: view))
            window.title = "Research Hub · 连接设置"
            window.styleMask = [.titled, .closable, .resizable]
            window.setContentSize(NSSize(width: 510, height: 330))
            window.isReleasedWhenClosed = false
            window.center()
            preferences = window
        }
        NSApp.activate(ignoringOtherApps: true)
        preferences?.makeKeyAndOrderFront(nil)
    }

    @objc private func quit() { NSApp.terminate(nil) }
}

extension NSScreen {
    var hubIdentifier: String {
        guard let screenID = deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber else {
            return localizedName
        }
        let uuid = CGDisplayCreateUUIDFromDisplayID(screenID.uint32Value)?.takeRetainedValue()
        return uuid.map { CFUUIDCreateString(nil, $0) as String } ?? screenID.stringValue
    }
}
