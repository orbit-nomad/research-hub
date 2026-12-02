#if !os(watchOS)
import SwiftUI
import WebKit

@MainActor
struct HubWebView: View {
    let connection: HubConnection

    var body: some View {
        HubWebRepresentable(connection: connection)
            .id(connection.url.absoluteString + connection.user + String(connection.password.hashValue))
    }
}

@MainActor
private final class HubWebDelegate: NSObject, WKNavigationDelegate, WKUIDelegate {
    let connection: HubConnection
    init(connection: HubConnection) { self.connection = connection }

    func makeWebView() -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = self
        view.uiDelegate = self
        var parts = URLComponents(url: connection.url, resolvingAgainstBaseURL: false)
        parts?.queryItems = [URLQueryItem(name: "embedded", value: "1")]
        if let url = parts?.url { view.load(connection.request(url)) }
        return view
    }

    func webView(_ webView: WKWebView, didReceive challenge: URLAuthenticationChallenge,
                 completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        let space = challenge.protectionSpace
        guard space.authenticationMethod == NSURLAuthenticationMethodHTTPBasic else {
            completionHandler(.performDefaultHandling, nil)
            return
        }
        guard space.protocol == connection.url.scheme, space.host.lowercased() == connection.url.host?.lowercased(),
              space.port == (connection.url.port ?? 443), challenge.previousFailureCount == 0,
              !connection.password.isEmpty else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(user: connection.user, password: connection.password, persistence: .forSession))
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, ["https", "http"].contains(url.scheme ?? "") else {
            decisionHandler(.cancel)
            return
        }
        if connection.sameOrigin(as: url) {
            if action.targetFrame == nil { webView.load(action.request) }
            decisionHandler(action.targetFrame == nil ? .cancel : .allow)
        } else {
            if action.navigationType == .linkActivated {
                #if os(macOS)
                NSWorkspace.shared.open(url)
                #else
                UIApplication.shared.open(url)
                #endif
            }
            decisionHandler(.cancel)
        }
    }
}

#if os(macOS)
import AppKit

private struct HubWebRepresentable: NSViewRepresentable {
    let connection: HubConnection
    func makeCoordinator() -> HubWebDelegate { HubWebDelegate(connection: connection) }
    func makeNSView(context: Context) -> WKWebView { context.coordinator.makeWebView() }
    func updateNSView(_ view: WKWebView, context: Context) {}
}
#else
import UIKit

private struct HubWebRepresentable: UIViewRepresentable {
    let connection: HubConnection
    func makeCoordinator() -> HubWebDelegate { HubWebDelegate(connection: connection) }
    func makeUIView(context: Context) -> WKWebView { context.coordinator.makeWebView() }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
#endif
#endif
