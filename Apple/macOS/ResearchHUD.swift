import AppKit
import QuartzCore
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
            // Responsive 120ms enter, forgiving 320ms exit with hysteresis margin to prevent accidental collapse.
            try? await Task.sleep(nanoseconds: expand ? 120_000_000 : 320_000_000)
            guard !Task.isCancelled, let self else { return }
            let hitRect = expand ? self.panel.frame : self.panel.frame.insetBy(dx: -10, dy: -10)
            guard hitRect.contains(NSEvent.mouseLocation) == expand else { return }
            self.setExpanded(expand, animate: true)
        }
    }

    private func frame() -> NSRect {
        guard let screen = display else { return .zero }
        let safe = screen.visibleFrame.insetBy(dx: 8, dy: 0)
        // Respect both menu bar and notch camera housing across built-in and external displays.
        let top = min(safe.maxY, screen.frame.maxY - screen.safeAreaInsets.top) - 3
        let height = min(expanded ? 364 : 30, safe.height - 8)
        let width = min(expanded ? 700 : 212, safe.width)
        let x = min(max(screen.frame.midX - width / 2, safe.minX), safe.maxX - width)
        return NSRect(x: x, y: top - height, width: width, height: height).integral
    }

    private func setExpanded(_ value: Bool, animate: Bool) {
        guard value != expanded else { return }
        expanded = value
        updateView()
        let target = frame()
        if animate && !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion {
            NSAnimationContext.runAnimationGroup { ctx in
                ctx.duration = 0.24
                ctx.timingFunction = CAMediaTimingFunction(controlPoints: 0.22, 1.0, 0.36, 1.0)
                ctx.allowsImplicitAnimation = true
                panel.animator().setFrame(target, display: true)
            }
        } else {
            panel.setFrame(target, display: true)
        }
    }

    private func updateView() {
        let radius: CGFloat = expanded ? 20 : 15
        let view = Group {
            if expanded {
                HubOverview(store: store, onOpen: onOpen, onSettings: onSettings)
                    .transition(.opacity.combined(with: .scale(scale: 0.97, anchor: .top)))
            } else {
                CompactStatus(store: store) { [weak self] in self?.setExpanded(true, animate: true) }
                    .transition(.opacity)
            }
        }
        .animation(
            NSWorkspace.shared.accessibilityDisplayShouldReduceMotion
                ? nil
                : .spring(response: 0.32, dampingFraction: 0.86),
            value: expanded
        )
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .modifier(HUDGlass(radius: radius))
        surface.rootView = AnyView(view)
    }
}

private struct HUDGlass: ViewModifier {
    let radius: CGFloat
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency
    @Environment(\.colorScheme) private var scheme

    @ViewBuilder func body(content: Content) -> some View {
        let shape = RoundedRectangle(cornerRadius: radius, style: .continuous)
        if reduceTransparency {
            content
                .background(Color(nsColor: .windowBackgroundColor), in: shape)
                .clipShape(shape)
                .overlay(shape.strokeBorder(Color.primary.opacity(0.14), lineWidth: 0.75))
        } else {
            #if compiler(>=6.2)
            if #available(macOS 26.0, *) {
                content.glassEffect(.regular, in: shape)
            } else {
                content
                    .background(NativeGlassBackdrop(material: scheme == .dark ? .hudWindow : .popover, cornerRadius: radius))
                    .clipShape(shape)
                    .overlay(
                        shape.strokeBorder(
                            LinearGradient(
                                colors: [
                                    Color.white.opacity(scheme == .dark ? 0.30 : 0.85),
                                    Color.primary.opacity(scheme == .dark ? 0.12 : 0.10)
                                ],
                                startPoint: .top,
                                endPoint: .bottom
                            ),
                            lineWidth: 0.75
                        )
                    )
            }
            #else
            content
                .background(NativeGlassBackdrop(material: scheme == .dark ? .hudWindow : .popover, cornerRadius: radius))
                .clipShape(shape)
                .overlay(
                    shape.strokeBorder(
                        LinearGradient(
                            colors: [
                                Color.white.opacity(scheme == .dark ? 0.30 : 0.85),
                                Color.primary.opacity(scheme == .dark ? 0.12 : 0.10)
                            ],
                            startPoint: .top,
                            endPoint: .bottom
                        ),
                        lineWidth: 0.75
                    )
                )
            #endif
        }
    }
}

private struct CompactStatus: View {
    @ObservedObject var store: HubStore
    let expand: () -> Void
    @State private var hovering = false

    var body: some View {
        let running = store.dashboard?.experiments.filter { $0.status == "running" }.count
        let gpuCount = store.dashboard?.gpus.filter(\.online).reduce(0) { $0 + $1.gpus.count } ?? 0
        let status: String = {
            if store.lastError != nil { return "离线" }
            guard let running else { return "待连接" }
            if running > 0 { return "\(running) 运行 · \(gpuCount) GPU" }
            return gpuCount > 0 ? "\(gpuCount) GPU 在线" : "就绪"
        }()
        let dotColor: Color = {
            if store.lastError != nil { return .orange }
            guard let running else { return .secondary }
            return running > 0 ? .green : .accentColor
        }()

        Button(action: expand) {
            HStack(spacing: 7) {
                Image(systemName: "waveform.path.ecg")
                    .font(.system(size: 11, weight: .semibold))
                    .foregroundStyle(dotColor)
                Text("Research Hub")
                    .font(.system(size: 11.5, weight: .semibold))
                    .foregroundStyle(.primary)
                    .lineLimit(1)
                Spacer(minLength: 4)
                Circle()
                    .fill(dotColor)
                    .frame(width: 5.5, height: 5.5)
                Text(status)
                    .font(.system(size: 11, weight: .medium).monospacedDigit())
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            .padding(.horizontal, 12)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color.primary.opacity(hovering ? 0.06 : 0))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .onHover { hovering = $0 }
        .accessibilityLabel("展开科研工作台，\(status)")
    }
}
