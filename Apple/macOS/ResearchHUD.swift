import AppKit
import SwiftUI

private final class StatusPanel: NSPanel {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { false }
}

private final class HoverSurface: NSHostingView<AnyView> {
    var entered: (() -> Void)?
    var exited: (() -> Void)?
    private var tracking: NSTrackingArea?

    override func updateTrackingAreas() {
        super.updateTrackingAreas()
        if let tracking { removeTrackingArea(tracking) }
        let area = NSTrackingArea(rect: .zero,
                                  options: [.mouseEnteredAndExited, .activeAlways, .inVisibleRect],
                                  owner: self, userInfo: nil)
        addTrackingArea(area)
        tracking = area
    }

    override func mouseEntered(with event: NSEvent) { entered?() }
    override func mouseExited(with event: NSEvent) { exited?() }
}

@MainActor
final class ResearchHUD {
    let panel: NSPanel
    private let surface = HoverSurface(rootView: AnyView(EmptyView()))
    private let store: HubStore
    private let onOpen: () -> Void
    private let onSettings: () -> Void
    private var expanded = false
    private var transition: Task<Void, Never>?

    init(store: HubStore, open: @escaping () -> Void, settings: @escaping () -> Void) {
        self.store = store
        onOpen = open
        onSettings = settings
        panel = StatusPanel(contentRect: .zero, styleMask: [.borderless, .nonactivatingPanel],
                            backing: .buffered, defer: false)
        panel.level = .statusBar
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        panel.backgroundColor = .clear
        panel.isOpaque = false
        panel.hasShadow = true
        panel.isReleasedWhenClosed = false
        panel.hidesOnDeactivate = false
        panel.becomesKeyOnlyIfNeeded = true
        panel.acceptsMouseMovedEvents = true
        panel.isExcludedFromWindowsMenu = true
        panel.contentView = surface
        surface.entered = { [weak self] in self?.schedule(expand: true) }
        surface.exited = { [weak self] in self?.schedule(expand: false) }
        updateView()
    }

    var display: NSScreen? {
        let id = UserDefaults.standard.string(forKey: "hudScreen")
        return NSScreen.screens.first { $0.hubIdentifier == id } ?? NSScreen.screens.first
    }

    func show() {
        reposition()
        panel.orderFrontRegardless()
    }

    func hide() {
        transition?.cancel()
        panel.orderOut(nil)
        setExpanded(false, animate: false)
    }

    func collapse() {
        transition?.cancel()
        setExpanded(false, animate: false)
    }

    func reposition() {
        panel.setFrame(frame(), display: true)
    }

    private func schedule(expand: Bool) {
        transition?.cancel()
        guard panel.isVisible, expand != expanded else { return }
        transition = Task { [weak self] in
            try? await Task.sleep(nanoseconds: expand ? 140_000_000 : 360_000_000)
            guard !Task.isCancelled, let self,
                  self.panel.frame.contains(NSEvent.mouseLocation) == expand else { return }
            self.setExpanded(expand, animate: true)
        }
    }

    private func frame() -> NSRect {
        guard let screen = display else { return .zero }
        let safe = screen.visibleFrame.insetBy(dx: 7, dy: 0)
        // Avoid both the menu bar (including on external displays) and the camera housing.
        let top = min(safe.maxY, screen.frame.maxY - screen.safeAreaInsets.top) - 2
        let height = min(expanded ? 350 : 29, safe.height - 8)
        let width = min(expanded ? 692 : 174, safe.width)
        let x = min(max(screen.frame.midX - width / 2, safe.minX), safe.maxX - width)
        return NSRect(x: x, y: top - height, width: width, height: height).integral
    }

    private func setExpanded(_ value: Bool, animate: Bool) {
        guard value != expanded else { return }
        expanded = value
        updateView()
        let target = frame()
        if animate && !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            NSAnimationContext.runAnimationGroup {
                $0.duration = 0.16
                panel.animator().setFrame(target, display: true)
            }
        } else {
            panel.setFrame(target, display: true)
        }
    }

    private func updateView() {
        let radius: CGFloat = expanded ? 22 : 14
        let view = Group {
            if expanded {
                HubOverview(store: store, onOpen: onOpen, onSettings: onSettings)
            } else {
                CompactStatus(store: store) { [weak self] in self?.setExpanded(true, animate: true) }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .modifier(HUDGlass(radius: radius))
        surface.rootView = AnyView(view)
    }
}

private struct HUDGlass: ViewModifier {
    let radius: CGFloat
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @ViewBuilder func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        if reduceTransparency {
            content.background(Color(nsColor: .windowBackgroundColor), in: shape).clipShape(shape)
        } else {
            #if compiler(>=6.2)
            if #available(macOS 26.0, *) {
                content.glassEffect(.regular, in: shape)
            } else {
                content.background(.ultraThinMaterial, in: shape).clipShape(shape)
                    .overlay(shape.strokeBorder(.white.opacity(0.2), lineWidth: 0.7))
            }
            #else
            content.background(.ultraThinMaterial, in: shape).clipShape(shape)
                .overlay(shape.strokeBorder(.white.opacity(0.2), lineWidth: 0.7))
            #endif
        }
    }
}

private struct CompactStatus: View {
    @ObservedObject var store: HubStore
    let expand: () -> Void
    var body: some View {
        let count = store.dashboard?.experiments.filter { $0.status == "running" }.count
        let status = store.lastError != nil ? "离线" : count.map { "\($0) 运行" } ?? "待连接"
        Button(action: expand) {
            HStack(spacing: 8) {
                Image(systemName: "rectangle.3.group").font(.caption.weight(.medium))
                Text("研究台").font(.caption.weight(.semibold))
                Spacer(minLength: 2)
                Circle().fill(store.lastError != nil ? .orange : count == nil ? .gray : .green)
                    .frame(width: 5, height: 5)
                Text(status).font(.caption2.monospacedDigit()).foregroundStyle(.secondary)
            }.padding(.horizontal, 12)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel("展开研究工作台，\(status)")
    }
}
