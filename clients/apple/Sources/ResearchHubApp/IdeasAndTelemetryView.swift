import SwiftUI

// MARK: - Idea Bank (Immutable §13 Excerpt + Editable Note + Revision History)

public struct IdeasView: View {
    @Bindable var store: ResearchHubStore
    @State private var selectedIdea: IdeaDTO?
    @State private var editTitle: String = ""
    @State private var editBody: String = ""
    @State private var editStatus: String = "seed"
    @State private var versions: [IdeaVersionDTO] = []
    @State private var showingNewSheet = false
    @State private var newTitle = ""
    @State private var newBody = ""

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    Text("Idea Bank · 研究灵感库")
                        .font(.title2.weight(.semibold))
                    Spacer()
                    Button {
                        showingNewSheet = true
                    } label: {
                        Label("新建灵感", systemImage: "plus")
                    }
                    .liquidGlassButton(prominent: true)
                }

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 320, maximum: 560), spacing: 14)],
                    spacing: 14
                ) {
                    VStack(spacing: 10) {
                        ForEach(store.ideas) { idea in
                            let selected = selectedIdea?.id == idea.id
                            Button {
                                selectIdea(idea)
                            } label: {
                                VStack(alignment: .leading, spacing: 5) {
                                    HStack {
                                        Text(idea.title)
                                            .font(.subheadline.weight(.semibold))
                                            .lineLimit(1)
                                        Spacer()
                                        Text(idea.status)
                                            .font(.caption2.weight(.medium))
                                            .padding(.horizontal, 7)
                                            .padding(.vertical, 2)
                                            .background(Color.orange.opacity(0.16), in: Capsule())
                                            .foregroundStyle(.orange)
                                    }
                                    Text(idea.body)
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                        .lineLimit(2)
                                }
                                .padding(12)
                                .frame(maxWidth: .infinity, alignment: .leading)
                            }
                            .buttonStyle(.plain)
                            .liquidGlassCard(cornerRadius: 16, tint: selected ? .orange : nil, interactive: true)
                        }
                    }

                    if let idea = selectedIdea {
                        VStack(alignment: .leading, spacing: 12) {
                            if let excerpt = idea.originalExcerpt, !excerpt.isEmpty {
                                VStack(alignment: .leading, spacing: 6) {
                                    Label("原始 §13 摘录（数据库不可变）", systemImage: "lock.fill")
                                        .font(.caption.weight(.semibold))
                                        .foregroundStyle(.blue)
                                    Text(excerpt)
                                        .font(.caption)
                                        .textSelection(.enabled)
                                }
                                .padding(12)
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .liquidGlassCard(cornerRadius: 14, tint: .blue)
                            }

                            TextField("标题", text: $editTitle)
                                .textFieldStyle(.roundedBorder)

                            Picker("状态", selection: $editStatus) {
                                Text("Seed").tag("seed")
                                Text("Validating").tag("validating")
                                Text("Experimenting").tag("experimenting")
                                Text("Archived").tag("archived")
                            }
                            .pickerStyle(.segmented)

                            TextEditor(text: $editBody)
                                .frame(minHeight: 160)
                                .scrollContentBackground(.hidden)
                                .padding(8)
                                .background(.primary.opacity(0.05), in: RoundedRectangle(cornerRadius: 12, style: .continuous))

                            HStack {
                                Text("版本 v\(idea.revision)")
                                    .font(.caption.monospacedDigit())
                                    .foregroundStyle(.secondary)
                                Spacer()
                                Button("保存修改") {
                                    Task { await saveSelectedIdea() }
                                }
                                .liquidGlassButton(prominent: true)
                            }

                            if !versions.isEmpty {
                                Divider().opacity(0.25)
                                Text("历史版本 (\(versions.count))")
                                    .font(.caption.weight(.semibold))
                                    .foregroundStyle(.secondary)
                                ForEach(versions.prefix(5)) { ver in
                                    HStack {
                                        Text("v\(ver.revision)")
                                            .font(.caption.monospacedDigit().weight(.semibold))
                                        Text(ver.title)
                                            .font(.caption)
                                            .lineLimit(1)
                                        Spacer()
                                        Text(ver.status)
                                            .font(.caption2)
                                            .foregroundStyle(.secondary)
                                    }
                                }
                            }
                        }
                        .padding(16)
                        .liquidGlassCard(cornerRadius: 20, tint: .orange)
                    }
                }
            }
            .padding(20)
        }
        .navigationTitle("Idea Bank")
        .sheet(isPresented: $showingNewSheet) {
            VStack(alignment: .leading, spacing: 14) {
                Text("新建研究灵感")
                    .font(.headline)
                TextField("灵感标题", text: $newTitle)
                    .textFieldStyle(.roundedBorder)
                TextEditor(text: $newBody)
                    .frame(minHeight: 140)
                    .padding(6)
                    .background(.primary.opacity(0.05), in: RoundedRectangle(cornerRadius: 10))
                HStack {
                    Spacer()
                    Button("取消") { showingNewSheet = false }
                        .liquidGlassButton()
                    Button("创建") {
                        Task {
                            guard !newTitle.trimmingCharacters(in: .whitespaces).isEmpty else { return }
                            if let created = try? await store.client.createIdea(title: newTitle, body: newBody) {
                                store.ideas.insert(created, at: 0)
                                selectIdea(created)
                                newTitle = ""
                                newBody = ""
                                showingNewSheet = false
                                store.showToast("已创建灵感")
                            }
                        }
                    }
                    .liquidGlassButton(prominent: true)
                }
            }
            .padding(20)
            .frame(minWidth: 380, minHeight: 280)
        }
        .task {
            await store.loadDestinationData(.ideas)
            if selectedIdea == nil, let first = store.ideas.first {
                selectIdea(first)
            }
        }
    }

    private func selectIdea(_ idea: IdeaDTO) {
        selectedIdea = idea
        editTitle = idea.title
        editBody = idea.body
        editStatus = idea.status
        Task {
            versions = (try? await store.client.fetchIdeaVersions(id: idea.id).items) ?? []
        }
    }

    private func saveSelectedIdea() async {
        guard let idea = selectedIdea else { return }
        do {
            let updated = try await store.client.updateIdea(
                id: idea.id,
                baseRevision: idea.revision,
                title: editTitle,
                body: editBody,
                status: editStatus
            )
            if let idx = store.ideas.firstIndex(where: { $0.id == updated.id }) {
                store.ideas[idx] = updated
            }
            selectIdea(updated)
            store.showToast("已保存至版本 v\(updated.revision)")
        } catch {
            store.showToast("保存失败：\(error.localizedDescription)")
        }
    }
}

// MARK: - Multi-Node GPU & Training Telemetry

public struct TelemetryView: View {
    @Bindable var store: ResearchHubStore

    public init(store: ResearchHubStore) {
        self.store = store
    }

    public var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    Text("集群 GPU 与训练实验")
                        .font(.title2.weight(.semibold))
                    Spacer()
                    Button {
                        Task { await store.loadDestinationData(.telemetry) }
                    } label: {
                        Label("刷新遥测", systemImage: "arrow.clockwise")
                    }
                    .liquidGlassButton()
                }

                LazyVGrid(
                    columns: [GridItem(.adaptive(minimum: 320, maximum: 540), spacing: 14)],
                    spacing: 14
                ) {
                    ForEach(store.gpuNodes) { node in
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                Label(node.name, systemImage: "server.rack")
                                    .font(.headline)
                                Spacer()
                                Text(node.kind.uppercased())
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 7)
                                    .padding(.vertical, 3)
                                    .background(Color.green.opacity(0.16), in: Capsule())
                                    .foregroundStyle(.green)
                            }

                            ForEach(node.gpus ?? []) { gpu in
                                VStack(alignment: .leading, spacing: 5) {
                                    HStack {
                                        Text("GPU \(gpu.index) · \(gpu.name)")
                                            .font(.caption.weight(.medium))
                                            .lineLimit(1)
                                        Spacer()
                                        Text("\(Int((gpu.utilPct ?? 0).rounded()))% · \(Int((gpu.tempC ?? 0).rounded()))°C")
                                            .font(.caption.monospacedDigit())
                                            .foregroundStyle(.secondary)
                                    }
                                    CodexBarUsageBar(
                                        percent: gpu.utilPct ?? 0,
                                        tint: (gpu.tempC ?? 0) >= 82 ? .orange : .green,
                                        warningMarkerPercents: [80],
                                        height: 6
                                    )
                                    if let used = gpu.memUsedMb, let total = gpu.memTotalMb, total > 0 {
                                        Text(String(format: "VRAM %.1f / %.1f GB", used / 1024, total / 1024))
                                            .font(.caption2.monospacedDigit())
                                            .foregroundStyle(.secondary)
                                    }
                                }
                                .padding(9)
                                .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 11, style: .continuous))
                            }
                        }
                        .padding(16)
                        .liquidGlassCard(cornerRadius: 20, tint: .green)
                    }
                }

                VStack(alignment: .leading, spacing: 10) {
                    Label("训练任务列表", systemImage: "chart.xyaxis.line")
                        .font(.headline)
                    ForEach(store.trainingRuns) { run in
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(run.name)
                                    .font(.subheadline.weight(.semibold))
                                if let proj = run.project {
                                    Text(proj)
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                            }
                            Spacer()
                            if let loss = run.summary?["train/loss"] {
                                Text("step \(loss.step ?? 0) · loss \(String(format: "%.4f", loss.value ?? 0))")
                                    .font(.caption.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                            Text(run.status)
                                .font(.caption2.weight(.semibold))
                                .padding(.horizontal, 8)
                                .padding(.vertical, 3)
                                .background((run.status == "running" ? Color.green : Color.secondary).opacity(0.16), in: Capsule())
                        }
                        .padding(12)
                        .liquidGlassCard(cornerRadius: 14)
                    }
                }
            }
            .padding(20)
        }
        .navigationTitle("实验 & GPU")
        .task {
            await store.loadDestinationData(.telemetry)
        }
    }
}
