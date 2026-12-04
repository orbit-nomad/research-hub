import SwiftUI

/// Top-Venue Paper Radar + 14-Section (§0–§13) Deep Reader with floating
/// Apple Liquid Glass outline capsules.
public struct PapersView: View {
    @Bindable var store: ResearchHubStore
    @Namespace private var glassNS
    @State private var selectedVenue: String = "ALL"
    @State private var searchQuery: String = ""

    private let venues = ["ALL", "CVPR", "ICCV", "ICLR", "ICML", "NeurIPS", "AAAI", "ACL", "ACM MM"]

    public init(store: ResearchHubStore) {
        self.store = store
    }

    private var filteredPapers: [PaperDTO] {
        store.papers.filter { paper in
            let venueMatch = selectedVenue == "ALL" || paper.venue.caseInsensitiveCompare(selectedVenue) == .orderedSame
            let queryMatch = searchQuery.isEmpty
                || paper.title.localizedCaseInsensitiveContains(searchQuery)
                || (paper.abstract ?? "").localizedCaseInsensitiveContains(searchQuery)
            return venueMatch && queryMatch
        }
    }

    public var body: some View {
        Group {
            if let activePaper = store.selectedPaper {
                PaperDeepReaderView(
                    store: store,
                    paper: activePaper,
                    onBack: {
                        withAnimation(AppleLiquidGlass.fluidSpring) {
                            store.selectedPaper = nil
                        }
                    }
                )
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 16) {
                        LiquidGlassGroup(spacing: 8) {
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 8) {
                                    ForEach(venues, id: \.self) { venue in
                                        let active = selectedVenue == venue
                                        Button {
                                            withAnimation(AppleLiquidGlass.morphSpring) {
                                                selectedVenue = venue
                                            }
                                        } label: {
                                            Text(venue == "ALL" ? "全部顶会" : venue)
                                                .font(.caption.weight(.medium))
                                                .padding(.horizontal, 12)
                                                .padding(.vertical, 6)
                                        }
                                        .buttonStyle(.plain)
                                        .liquidGlassCapsule(tint: active ? .indigo : nil, interactive: true)
                                        .liquidGlassMorphID("venue-\(venue)", in: glassNS)
                                    }
                                }
                                .padding(.vertical, 2)
                            }
                        }

                        LazyVStack(spacing: 12) {
                            ForEach(filteredPapers) { paper in
                                PaperRowCard(
                                    paper: paper,
                                    onOpenReader: {
                                        Task { await store.loadPaperReading(for: paper) }
                                    },
                                    onAskAssistant: {
                                        store.openAssistant(tab: .chat, paper: paper)
                                    },
                                    onSaveZotero: {
                                        Task {
                                            do {
                                                try await store.client.savePaperToZotero(paperId: paper.id)
                                                store.showToast("已加入 Zotero 归档队列")
                                            } catch {
                                                store.showToast("Zotero 保存失败：\(error.localizedDescription)")
                                            }
                                        }
                                    }
                                )
                            }
                        }
                    }
                    .padding(20)
                }
                .searchable(text: $searchQuery, prompt: "筛选论文标题或摘要…")
            }
        }
        .navigationTitle(store.selectedPaper == nil ? "顶会论文雷达" : "14 节深度精读")
        .task {
            if store.papers.isEmpty {
                await store.loadDestinationData(.papers)
            }
        }
    }
}

private struct PaperRowCard: View {
    let paper: PaperDTO
    let onOpenReader: () -> Void
    let onAskAssistant: () -> Void
    let onSaveZotero: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Text(paper.venueBadge)
                    .font(.caption.weight(.semibold))
                    .padding(.horizontal, 8)
                    .padding(.vertical, 3)
                    .background(Color.indigo.opacity(0.18), in: Capsule())
                    .foregroundStyle(.indigo)
                Text(paper.id)
                    .font(.caption.monospaced())
                    .foregroundStyle(.secondary)
                Spacer()
                if paper.hasReading == true || paper.readingStatus == "ready" {
                    Label("精读就绪", systemImage: "checkmark.seal.fill")
                        .font(.caption.weight(.medium))
                        .foregroundStyle(.green)
                }
            }

            Text(paper.title)
                .font(.headline)
                .fixedSize(horizontal: false, vertical: true)

            if let authors = paper.authors, !authors.isEmpty {
                Text(authors.prefix(6).joined(separator: ", "))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }

            if let abstract = paper.abstract, !abstract.isEmpty {
                Text(abstract)
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    .lineLimit(3)
            }

            LiquidGlassGroup(spacing: 8) {
                HStack(spacing: 8) {
                    Button("打开 14 节精读", action: onOpenReader)
                        .liquidGlassButton(prominent: true)
                    Button("AI 助手精读", action: onAskAssistant)
                        .liquidGlassButton()
                    Button("存入 Zotero", action: onSaveZotero)
                        .liquidGlassButton()
                }
            }
        }
        .padding(16)
        .liquidGlassCard(cornerRadius: 20, tint: .indigo)
    }
}

public struct PaperDeepReaderView: View {
    @Bindable var store: ResearchHubStore
    public let paper: PaperDTO
    public let onBack: () -> Void

    @State private var activeSectionIndex: Int = 0
    @Namespace private var tocNS

    public var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    // Floating Liquid Glass Action & Outline Bar
                    LiquidGlassGroup(spacing: 8) {
                        HStack(spacing: 8) {
                            Button(action: onBack) {
                                Label("返回雷达", systemImage: "chevron.left")
                            }
                            .liquidGlassButton()

                            Spacer()

                            Button {
                                store.openAssistant(tab: .chat, paper: paper)
                            } label: {
                                Label("带上下文问助手", systemImage: "sparkles")
                            }
                            .liquidGlassButton(prominent: true)

                            Button {
                                Task {
                                    do {
                                        try await store.client.savePaperToZotero(paperId: paper.id)
                                        store.showToast("已存入 Zotero")
                                    } catch {
                                        store.showToast("存入失败：\(error.localizedDescription)")
                                    }
                                }
                            } label: {
                                Label("Zotero", systemImage: "archivebox")
                            }
                            .liquidGlassButton()
                        }
                    }

                    // Paper Hero Card
                    VStack(alignment: .leading, spacing: 10) {
                        Text(paper.venueBadge)
                            .font(.caption.weight(.semibold))
                            .padding(.horizontal, 9)
                            .padding(.vertical, 4)
                            .background(Color.indigo.opacity(0.20), in: Capsule())
                            .foregroundStyle(.indigo)
                        Text(paper.title)
                            .font(.title2.weight(.bold))
                        if let authors = paper.authors, !authors.isEmpty {
                            Text(authors.joined(separator: ", "))
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        if let abstract = paper.abstract, !abstract.isEmpty {
                            Text(abstract)
                                .font(.body)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .padding(18)
                    .liquidGlassCard(cornerRadius: 22, tint: .indigo)

                    // Floating Section Outline Capsules (§0–§13)
                    if let sections = store.currentReading?.sections, !sections.isEmpty {
                        LiquidGlassGroup(spacing: 6) {
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(spacing: 6) {
                                    ForEach(sections) { sec in
                                        let isCurrent = activeSectionIndex == sec.index
                                        Button {
                                            withAnimation(AppleLiquidGlass.morphSpring) {
                                                activeSectionIndex = sec.index
                                                proxy.scrollTo("sec-\(sec.index)", anchor: .top)
                                            }
                                        } label: {
                                            Text("§\(sec.index) \(sec.title)")
                                                .font(.caption.weight(.medium))
                                                .padding(.horizontal, 10)
                                                .padding(.vertical, 6)
                                        }
                                        .buttonStyle(.plain)
                                        .liquidGlassCapsule(tint: isCurrent ? .blue : nil, interactive: true)
                                        .liquidGlassMorphID("sec-pill-\(sec.index)", in: tocNS)
                                    }
                                }
                                .padding(.vertical, 2)
                            }
                        }

                        ForEach(sections) { sec in
                            VStack(alignment: .leading, spacing: 8) {
                                Text("§\(sec.index)  \(sec.title)")
                                    .font(.headline)
                                Text(sec.body)
                                    .font(.body)
                                    .lineSpacing(5)
                                    .textSelection(.enabled)
                            }
                            .padding(18)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .liquidGlassCard(cornerRadius: 18, tint: sec.index == 13 ? .orange : nil)
                            .id("sec-\(sec.index)")
                        }
                    } else {
                        VStack(alignment: .leading, spacing: 10) {
                            Text("该论文尚未生成 14 节深度精读")
                                .font(.headline)
                            Button("立即生成 14 节深度精读") {
                                Task {
                                    do {
                                        try await store.client.triggerPaperReading(paperId: paper.id, force: false)
                                        store.showToast("已提交精读生成任务")
                                    } catch {
                                        store.showToast("触发失败：\(error.localizedDescription)")
                                    }
                                }
                            }
                            .liquidGlassButton(prominent: true)
                        }
                        .padding(18)
                        .liquidGlassCard(cornerRadius: 20, tint: .blue)
                    }
                }
                .padding(20)
                .frame(maxWidth: 920)
                .frame(maxWidth: .infinity)
            }
        }
    }
}
