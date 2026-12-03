// Research Hub — native macOS client
//
// AppKit + NSVisualEffectView (native Liquid Glass vibrancy) hosting the
// existing Research Hub web app in a transparent WKWebView.
//
//   RH_URL=https://rh.example.com bash clients/macos/build_and_run.sh
//   bash clients/macos/build_and_run.sh --build-only
//
// The default target is http://127.0.0.1:8765/?native=macos.

import AppKit
import WebKit

private enum AppConfig {
    static let defaultURL = "http://127.0.0.1:8765/?native=macos"
}

@main
final class ResearchHubApplication {
    private static var delegate: AppDelegate?

    static func main() {
        let application = NSApplication.shared
        let delegate = AppDelegate()
        Self.delegate = delegate
        application.delegate = delegate
        application.setActivationPolicy(.regular)
        application.run()
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    private var window: NSWindow?
    private var webView: WKWebView?
    private var baseURL = URL(string: AppConfig.defaultURL)!
    private var lastExternalOpen: (url: URL, at: Date)?

    // MARK: - Lifecycle

    func applicationDidFinishLaunching(_ notification: Notification) {
        baseURL = Self.resolveURL()
        buildMainMenu()
        buildWindow()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }

    func applicationWillTerminate(_ notification: Notification) {
        webView?.stopLoading()
    }

    // MARK: - URL configuration

    private static func resolveURL() -> URL {
        var raw = ProcessInfo.processInfo.environment["RH_URL"] ?? AppConfig.defaultURL
        let arguments = Array(CommandLine.arguments.dropFirst())
        var index = 0
        while index < arguments.count {
            let argument = arguments[index]
            if argument == "--url", index + 1 < arguments.count {
                raw = arguments[index + 1]
                index += 2
                continue
            }
            if argument.hasPrefix("--url=") {
                raw = String(argument.dropFirst("--url=".count))
            } else if !argument.hasPrefix("-") {
                raw = argument
            }
            index += 1
        }
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if let url = URL(string: trimmed),
           let scheme = url.scheme?.lowercased(),
           scheme == "http" || scheme == "https",
           url.host != nil {
            return url
        }
        return URL(string: AppConfig.defaultURL)!
    }

    // MARK: - Window

    private func buildWindow() {
        let window = NSWindow(
            contentRect: NSRect(x: 0, y: 0, width: 1320, height: 860),
            styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView],
            backing: .buffered,
            defer: false
        )
        window.title = "Research Hub"
        window.titleVisibility = .hidden
        window.titlebarAppearsTransparent = true
        window.titlebarSeparatorStyle = .none
        window.styleMask.insert(.fullSizeContentView)
        window.isMovableByWindowBackground = true
        window.backgroundColor = .clear
        window.isOpaque = false
        window.hasShadow = true
        window.minSize = NSSize(width: 760, height: 520)
        window.collectionBehavior.insert(.fullScreenPrimary)
        window.setFrameAutosaveName("ResearchHubMainWindow")
        if !window.setFrameUsingName("ResearchHubMainWindow") {
            window.center()
        }

        // Layer 1: desktop-blurring vibrancy behind the window.
        let rootEffect = NSVisualEffectView()
        rootEffect.material = .underWindowBackground
        rootEffect.blendingMode = .behindWindow
        rootEffect.state = .followsWindowActiveState
        rootEffect.wantsLayer = true
        window.contentView = rootEffect

        // Layer 2: an in-window sidebar-weight glass wash so the transparent
        // web canvas inherits native macOS vibrancy instead of a flat colour.
        let contentEffect = NSVisualEffectView()
        contentEffect.material = .sidebar
        contentEffect.blendingMode = .withinWindow
        contentEffect.state = .followsWindowActiveState
        contentEffect.alphaValue = 0.92
        contentEffect.translatesAutoresizingMaskIntoConstraints = false
        rootEffect.addSubview(contentEffect)

        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .default()
        configuration.defaultWebpagePreferences.allowsContentJavaScript = true
        configuration.preferences.setValue(true, forKey: "developerExtrasEnabled")

        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.navigationDelegate = self
        webView.uiDelegate = self
        webView.allowsBackForwardNavigationGestures = true
        webView.translatesAutoresizingMaskIntoConstraints = false
        webView.setValue(false, forKey: "drawsBackground")
        if #available(macOS 12.0, *) {
            webView.underPageBackgroundColor = .clear
        }
        rootEffect.addSubview(webView)

        NSLayoutConstraint.activate([
            contentEffect.leadingAnchor.constraint(equalTo: rootEffect.leadingAnchor),
            contentEffect.trailingAnchor.constraint(equalTo: rootEffect.trailingAnchor),
            contentEffect.topAnchor.constraint(equalTo: rootEffect.topAnchor),
            contentEffect.bottomAnchor.constraint(equalTo: rootEffect.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: rootEffect.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: rootEffect.trailingAnchor),
            webView.topAnchor.constraint(equalTo: rootEffect.topAnchor),
            webView.bottomAnchor.constraint(equalTo: rootEffect.bottomAnchor),
        ])

        self.window = window
        self.webView = webView
        webView.load(URLRequest(url: baseURL))

        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    // MARK: - Menu

    private func buildMainMenu() {
        let appName = (Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String) ?? "Research Hub"
        let mainMenu = NSMenu()

        let appItem = NSMenuItem()
        mainMenu.addItem(appItem)
        let appMenu = NSMenu()
        appItem.submenu = appMenu
        appMenu.addItem(
            withTitle: "关于 \(appName)",
            action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)),
            keyEquivalent: ""
        )
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(
            withTitle: "隐藏 \(appName)",
            action: #selector(NSApplication.hide(_:)),
            keyEquivalent: "h"
        )
        appMenu.addItem(
            withTitle: "显示全部",
            action: #selector(NSApplication.unhideAllApplications(_:)),
            keyEquivalent: ""
        )
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(
            withTitle: "退出 \(appName)",
            action: #selector(NSApplication.terminate(_:)),
            keyEquivalent: "q"
        )

        let editItem = NSMenuItem()
        mainMenu.addItem(editItem)
        let editMenu = NSMenu(title: "编辑")
        editItem.submenu = editMenu
        editMenu.addItem(withTitle: "撤销", action: Selector(("undo:")), keyEquivalent: "z")
        editMenu.addItem(withTitle: "重做", action: Selector(("redo:")), keyEquivalent: "Z")
        editMenu.addItem(NSMenuItem.separator())
        editMenu.addItem(withTitle: "剪切", action: #selector(NSText.cut(_:)), keyEquivalent: "x")
        editMenu.addItem(withTitle: "拷贝", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        editMenu.addItem(withTitle: "粘贴", action: #selector(NSText.paste(_:)), keyEquivalent: "v")
        editMenu.addItem(withTitle: "全选", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")

        let viewItem = NSMenuItem()
        mainMenu.addItem(viewItem)
        let viewMenu = NSMenu(title: "显示")
        viewItem.submenu = viewMenu

        let reload = NSMenuItem(title: "重新载入", action: #selector(reloadPage), keyEquivalent: "r")
        reload.target = self
        viewMenu.addItem(reload)

        let home = NSMenuItem(title: "回到首页", action: #selector(openHome), keyEquivalent: "h")
        home.keyEquivalentModifierMask = [.command, .shift]
        home.target = self
        viewMenu.addItem(home)

        let spotlight = NSMenuItem(title: "聚焦搜索", action: #selector(openSpotlight), keyEquivalent: "k")
        spotlight.target = self
        viewMenu.addItem(spotlight)

        viewMenu.addItem(NSMenuItem.separator())

        let browser = NSMenuItem(title: "在浏览器中打开", action: #selector(openInBrowser), keyEquivalent: "o")
        browser.keyEquivalentModifierMask = [.command, .shift]
        browser.target = self
        viewMenu.addItem(browser)

        let windowItem = NSMenuItem()
        mainMenu.addItem(windowItem)
        let windowMenu = NSMenu(title: "窗口")
        windowItem.submenu = windowMenu
        windowMenu.addItem(
            withTitle: "最小化",
            action: #selector(NSWindow.performMiniaturize(_:)),
            keyEquivalent: "m"
        )
        windowMenu.addItem(
            withTitle: "缩放",
            action: #selector(NSWindow.performZoom(_:)),
            keyEquivalent: ""
        )
        NSApp.windowsMenu = windowMenu

        NSApp.mainMenu = mainMenu
    }

    // MARK: - Menu actions

    @objc private func reloadPage() {
        webView?.reload()
    }

    @objc private func openHome() {
        webView?.load(URLRequest(url: baseURL))
    }

    @objc private func openSpotlight() {
        // Forward Cmd+K into the web app's Spotlight listener. Dispatching on
        // document lets the event bubble to a window-level listener too.
        let script = """
        (function () {
          var event = new KeyboardEvent('keydown', {
            key: 'k',
            code: 'KeyK',
            keyCode: 75,
            which: 75,
            metaKey: true,
            ctrlKey: false,
            altKey: false,
            shiftKey: false,
            bubbles: true,
            cancelable: true
          });
          document.dispatchEvent(event);
        })();
        """
        webView?.evaluateJavaScript(script) { _, error in
            if let error = error {
                NSLog("ResearchHub: failed to forward Cmd+K: %@", error.localizedDescription)
            }
        }
    }

    @objc private func openInBrowser() {
        let url = webView?.url ?? baseURL
        NSWorkspace.shared.open(url)
    }

    // MARK: - Origin helpers

    private func effectivePort(_ url: URL) -> Int {
        if let port = url.port { return port }
        return url.scheme?.lowercased() == "https" ? 443 : 80
    }

    private func isLoopback(_ host: String?) -> Bool {
        guard let host = host?.lowercased() else { return false }
        return host == "127.0.0.1" || host == "localhost" || host == "::1"
    }

    private func isInternal(_ url: URL) -> Bool {
        guard let scheme = url.scheme?.lowercased(), scheme == "http" || scheme == "https" else {
            return false
        }
        guard let host = url.host?.lowercased(), let baseHost = baseURL.host?.lowercased() else {
            return false
        }
        let samePort = effectivePort(url) == effectivePort(baseURL)
        if host == baseHost && samePort { return true }
        if isLoopback(host) && isLoopback(baseHost) && samePort { return true }
        return false
    }

    private func openExternally(_ url: URL) {
        // `decidePolicyFor` and `createWebViewWith` can both fire for a
        // target=_blank link; coalesce them so the browser opens only once.
        if let last = lastExternalOpen,
           last.url == url,
           Date().timeIntervalSince(last.at) < 0.5 {
            return
        }
        lastExternalOpen = (url, Date())
        NSWorkspace.shared.open(url)
    }

    // MARK: - WKNavigationDelegate

    func webView(
        _ webView: WKWebView,
        decidePolicyFor navigationAction: WKNavigationAction,
        decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
    ) {
        guard let url = navigationAction.request.url else {
            decisionHandler(.allow)
            return
        }
        let scheme = url.scheme?.lowercased() ?? ""
        if scheme == "http" || scheme == "https" {
            if isInternal(url) {
                decisionHandler(.allow)
            } else {
                openExternally(url)
                decisionHandler(.cancel)
            }
            return
        }
        if scheme == "about" || scheme == "data" || scheme == "blob" {
            decisionHandler(.allow)
            return
        }
        openExternally(url)
        decisionHandler(.cancel)
    }

    // MARK: - WKUIDelegate

    func webView(
        _ webView: WKWebView,
        createWebViewWith configuration: WKWebViewConfiguration,
        for navigationAction: WKNavigationAction,
        windowFeatures: WKWindowFeatures
    ) -> WKWebView? {
        guard let url = navigationAction.request.url else { return nil }
        if isInternal(url) {
            webView.load(URLRequest(url: url))
        } else {
            openExternally(url)
        }
        return nil
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptAlertPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping () -> Void
    ) {
        let alert = NSAlert()
        alert.messageText = "Research Hub"
        alert.informativeText = message
        alert.addButton(withTitle: "好")
        guard let window = window else {
            completionHandler()
            return
        }
        alert.beginSheetModal(for: window) { _ in
            completionHandler()
        }
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptConfirmPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (Bool) -> Void
    ) {
        let alert = NSAlert()
        alert.messageText = "Research Hub"
        alert.informativeText = message
        alert.addButton(withTitle: "确定")
        alert.addButton(withTitle: "取消")
        guard let window = window else {
            completionHandler(false)
            return
        }
        alert.beginSheetModal(for: window) { response in
            completionHandler(response == .alertFirstButtonReturn)
        }
    }
}
