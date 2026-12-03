// Variables used by Scriptable.
// These must be at the very top of the file. Do not edit.
// icon-color: deep-gray; icon-glyph: magic;

/**
 * Research Hub · iPhone Native Home Screen & Lock Screen Widget (Scriptable)
 * Supports: Large (Full Research Hub Overview Bento), Medium, Small & Lock Screen
 * Aesthetic: Colorless Apple Liquid Glass (Auto Light / Dark Dynamic Palette)
 *
 * Quick Setup in Scriptable:
 * 1. Add this script in the free "Scriptable" iOS App and name it "Research Hub".
 * 2. Long-press iPhone Home Screen -> "+" -> Scriptable -> Choose Small / Medium / Large.
 * 3. Edit Widget:
 *    - Script: Research Hub
 *    - When Interacting: Open URL
 *    - Parameter (optional): https://your-hub.example.com  OR  https://your-hub.example.com|your_password
 */

const DEFAULT_HUB_URL = "__RESEARCH_HUB_ORIGIN__";
const DEFAULT_USER = "hub";
const DEFAULT_PASSWORD = "";

const PALETTE = {
  bgTop: Color.dynamic(new Color("#F5F5F8"), new Color("#1D1D21")),
  bgBottom: Color.dynamic(new Color("#E6E7EC"), new Color("#111114")),
  cardBg: Color.dynamic(new Color("#FFFFFF", 0.76), new Color("#FFFFFF", 0.075)),
  cardBorder: Color.dynamic(new Color("#FFFFFF", 0.92), new Color("#FFFFFF", 0.14)),
  pillBg: Color.dynamic(new Color("#000000", 0.055), new Color("#FFFFFF", 0.09)),
  trackBg: Color.dynamic(new Color("#000000", 0.08), new Color("#FFFFFF", 0.12)),
  ink: Color.dynamic(new Color("#141416"), new Color("#F5F5F7")),
  secondary: Color.dynamic(new Color("#4A4A50"), new Color("#B0B0B6")),
  tertiary: Color.dynamic(new Color("#6E6E75"), new Color("#86868C")),
  green: Color.dynamic(new Color("#187A32"), new Color("#30D158")),
  amber: Color.dynamic(new Color("#A85200"), new Color("#FF9F0A")),
  red: Color.dynamic(new Color("#C41628"), new Color("#FF453A")),
  accent: Color.dynamic(new Color("#0062CC"), new Color("#409CFF")),
};

function resolveConfig() {
  let rawOrigin = DEFAULT_HUB_URL;
  if (!rawOrigin || rawOrigin.includes("__RESEARCH_HUB_ORIGIN__")) {
    rawOrigin = "http://127.0.0.1:3000";
  }
  let url = rawOrigin;
  let user = DEFAULT_USER;
  let password = DEFAULT_PASSWORD;

  const param = (args.widgetParameter || "").trim();
  if (param) {
    const parts = param.split("|").map((s) => s.trim());
    if (parts[0]) url = parts[0];
    if (parts.length === 2) {
      password = parts[1];
    } else if (parts.length >= 3) {
      user = parts[1] || DEFAULT_USER;
      password = parts.slice(2).join("|");
    }
  }
  url = url.replace(/\/+#.*$/, "").replace(/\/+$/, "");
  return { url, user, password };
}

function cachePath() {
  const fm = FileManager.local();
  return fm.joinPath(fm.documentsDirectory(), "research-hub-widget-cache.json");
}

async function fetchHubData(cfg) {
  const fm = FileManager.local();
  const path = cachePath();
  try {
    const req = new Request(cfg.url + "/api/widget");
    req.timeoutInterval = 10;
    req.headers = { Accept: "application/json" };
    if (cfg.password) {
      const token = Data.fromString(cfg.user + ":" + cfg.password).toBase64String();
      req.headers.Authorization = "Basic " + token;
    }
    const json = await req.loadJSON();
    if (json && typeof json === "object" && Array.isArray(json.deadlines)) {
      fm.writeString(path, JSON.stringify({ saved_at: new Date().toISOString(), data: json }));
      return { data: json, offline: false };
    }
  } catch (_) {}

  if (fm.fileExists(path)) {
    try {
      const cached = JSON.parse(fm.readString(path));
      if (cached && cached.data) return { data: cached.data, offline: true };
    } catch (_) {}
  }
  return { data: null, offline: true };
}

function shortClock(isoStr) {
  const d = isoStr ? new Date(isoStr) : new Date();
  if (Number.isNaN(d.getTime())) return "--:--";
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  return hh + ":" + mm;
}

function countdownText(isoStr) {
  if (!isoStr) return "";
  const ms = Date.parse(isoStr) - Date.now();
  if (!Number.isFinite(ms) || ms <= 0) return "即将重置";
  const mins = Math.ceil(ms / 60000);
  if (mins < 60) return mins + "m";
  const hrs = Math.floor(mins / 60);
  if (hrs < 48) return hrs + "h";
  return Math.ceil(hrs / 24) + "d";
}

function drawProgressBar(percent, widthPt = 200, heightPt = 5) {
  const scale = 2;
  const w = Math.round(widthPt * scale);
  const h = Math.round(heightPt * scale);
  const r = h / 2;
  const ctx = new DrawContext();
  ctx.size = new Size(w, h);
  ctx.opaque = false;
  ctx.respectScreenScale = false;

  const track = new Path();
  track.addRoundedRect(new Rect(0, 0, w, h), r, r);
  ctx.addPath(track);
  ctx.setFillColor(Device.isUsingDarkAppearance() ? new Color("#FFFFFF", 0.13) : new Color("#000000", 0.085));
  ctx.fillPath();

  const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
  if (clamped > 0) {
    const fillW = Math.max(h, Math.round((w * clamped) / 100));
    const fill = new Path();
    fill.addRoundedRect(new Rect(0, 0, fillW, h), r, r);
    ctx.addPath(fill);
    const tone =
      clamped >= 95
        ? new Color("#FF453A")
        : clamped >= 75
          ? new Color("#FF9F0A")
          : new Color("#30D158");
    ctx.setFillColor(tone);
    ctx.fillPath();
  }
  return ctx.getImage();
}

function addSymbol(stack, name, size, tint) {
  const sym = SFSymbol.named(name) || SFSymbol.named("circle.fill");
  sym.applyFont(Font.semiboldSystemFont(size));
  const img = stack.addImage(sym.image);
  img.imageSize = new Size(size + 2, size + 2);
  img.tintColor = tint;
  return img;
}

function addCard(parent, url, padding = [9, 10, 9, 10], radius = 13) {
  const card = parent.addStack();
  card.layoutVertically();
  card.backgroundColor = PALETTE.cardBg;
  card.cornerRadius = radius;
  card.borderWidth = 0.6;
  card.borderColor = PALETTE.cardBorder;
  card.setPadding(padding[0], padding[1], padding[2], padding[3]);
  if (url) card.url = url;
  return card;
}

function addCardHeader(card, symbol, tint, title, metaText = "") {
  const row = card.addStack();
  row.layoutHorizontally();
  row.centerAlignContent();
  addSymbol(row, symbol, 10, tint);
  row.addSpacer(4);
  const t = row.addText(title);
  t.font = Font.semiboldSystemFont(11);
  t.textColor = PALETTE.ink;
  t.lineLimit = 1;
  row.addSpacer();
  if (metaText) {
    const m = row.addText(metaText);
    m.font = Font.mediumMonospacedSystemFont(9.5);
    m.textColor = PALETTE.tertiary;
    m.lineLimit = 1;
  }
}

function applyGlassShell(widget, baseUrl) {
  const grad = new LinearGradient();
  grad.colors = [PALETTE.bgTop, PALETTE.bgBottom];
  grad.locations = [0, 1];
  grad.startPoint = new Point(0, 0);
  grad.endPoint = new Point(0.85, 1);
  widget.backgroundGradient = grad;
  widget.url = baseUrl + "/#overview";
  widget.refreshAfterDate = new Date(Date.now() + 10 * 60 * 1000);
}

function renderTopHeader(widget, data, offline, compact = false) {
  const bar = widget.addStack();
  bar.layoutHorizontally();
  bar.centerAlignContent();

  addSymbol(bar, "sparkles", compact ? 11 : 12, PALETTE.ink);
  bar.addSpacer(5);
  const brand = bar.addText("Research Hub");
  brand.font = Font.semiboldSystemFont(compact ? 11.5 : 13);
  brand.textColor = PALETTE.ink;
  brand.lineLimit = 1;

  bar.addSpacer();

  const dot = bar.addText("●");
  dot.font = Font.systemFont(7);
  dot.textColor = offline ? PALETTE.amber : PALETTE.green;
  bar.addSpacer(3);

  const syncLabel = bar.addText(offline ? "缓存" : shortClock(data?.updated_at));
  syncLabel.font = Font.mediumMonospacedSystemFont(9.5);
  syncLabel.textColor = PALETTE.tertiary;
}

function buildLockScreenWidget(cfg, payload) {
  const w = new ListWidget();
  w.url = cfg.url + "/#overview";
  const d = payload.data;
  const h = w.addStack();
  h.centerAlignContent();
  addSymbol(h, "sparkles", 10, Color.white());
  h.addSpacer(4);
  const title = h.addText("Research Hub");
  title.font = Font.semiboldSystemFont(12);
  w.addSpacer(2);

  if (!d) {
    const t = w.addText("轻点连接科研工作台");
    t.font = Font.systemFont(11);
    return w;
  }
  const agent = (d.agents || [])[0];
  const agentStr =
    agent && agent.used_percent != null
      ? `${agent.name} ${Math.round(agent.used_percent)}%`
      : `${d.experiments?.running || 0} 实验运行`;
  const l1 = w.addText(`${agentStr} · ${d.gpus?.online_hosts || 0} GPU 在线`);
  l1.font = Font.mediumMonospacedSystemFont(10.5);
  l1.lineLimit = 1;

  const next = (d.deadlines || [])[0];
  const l2 = w.addText(next ? `截稿 ${next.title} · 剩${next.days_left}天` : `入选论文 ${(d.papers || []).length} 篇`);
  l2.font = Font.systemFont(10.5);
  l2.textOpacity = 0.82;
  l2.lineLimit = 1;
  return w;
}

function buildSmallWidget(cfg, payload) {
  const w = new ListWidget();
  w.setPadding(12, 12, 12, 12);
  applyGlassShell(w, cfg.url);
  const d = payload.data;

  renderTopHeader(w, d, payload.offline, true);
  w.addSpacer(7);

  if (!d) {
    const empty = w.addText("请在小组件参数填入工作台地址，或启动本地服务。");
    empty.font = Font.systemFont(11);
    empty.textColor = PALETTE.secondary;
    return w;
  }

  // Top AI Agent glance
  const agentCard = addCard(w, cfg.url + "/#overview", [7, 8, 7, 8], 10);
  const agent = (d.agents || [])[0];
  const row = agentCard.addStack();
  row.centerAlignContent();
  const aName = row.addText(agent ? agent.name : "AI Agent");
  aName.font = Font.semiboldSystemFont(10.5);
  aName.textColor = PALETTE.ink;
  aName.lineLimit = 1;
  row.addSpacer();
  const aVal = row.addText(agent && agent.used_percent != null ? Math.round(agent.used_percent) + "%" : "待观测");
  aVal.font = Font.mediumMonospacedSystemFont(10);
  aVal.textColor = agent && agent.used_percent >= 75 ? PALETTE.amber : PALETTE.secondary;
  if (agent && agent.used_percent != null) {
    agentCard.addSpacer(4);
    const barImg = agentCard.addImage(drawProgressBar(agent.used_percent, 118, 4));
    barImg.imageSize = new Size(118, 4);
  }

  w.addSpacer(6);

  // Experiments & GPU pill
  const statRow = w.addStack();
  statRow.centerAlignContent();
  addSymbol(statRow, "waveform.path.ecg", 9.5, PALETTE.green);
  statRow.addSpacer(4);
  const expText = statRow.addText(`${d.experiments?.running || 0} 运行 · ${d.gpus?.total_gpus || 0} GPU`);
  expText.font = Font.mediumMonospacedSystemFont(10);
  expText.textColor = PALETTE.secondary;
  expText.lineLimit = 1;

  w.addSpacer(4);

  // Nearest Deadline
  const next = (d.deadlines || [])[0];
  const ddlRow = w.addStack();
  ddlRow.centerAlignContent();
  addSymbol(ddlRow, "calendar", 9.5, PALETTE.amber);
  ddlRow.addSpacer(4);
  const ddlText = ddlRow.addText(next ? `${next.title} · ${next.days_left}天` : "暂无近期截稿");
  ddlText.font = Font.mediumSystemFont(10);
  ddlText.textColor = PALETTE.ink;
  ddlText.lineLimit = 1;

  return w;
}

function buildMediumWidget(cfg, payload) {
  const w = new ListWidget();
  w.setPadding(12, 13, 12, 13);
  applyGlassShell(w, cfg.url);
  const d = payload.data;

  renderTopHeader(w, d, payload.offline, false);
  w.addSpacer(7);

  if (!d) {
    const empty = w.addText("无法连接 Research Hub。请确认服务运行，或在 Widget Parameter 中填入地址。");
    empty.font = Font.systemFont(11.5);
    empty.textColor = PALETTE.secondary;
    return w;
  }

  const grid = w.addStack();
  grid.layoutHorizontally();

  // Left: AI Agent Quota Card
  const left = addCard(grid, cfg.url + "/#overview", [8, 9, 8, 9], 12);
  left.size = new Size(146, 0);
  addCardHeader(left, "sparkles", PALETTE.green, "Agent 额度", `${(d.agents || []).length}`);
  left.addSpacer(5);
  const agents = (d.agents || []).slice(0, 2);
  if (!agents.length) {
    const t = left.addText("暂无已连接 Agent");
    t.font = Font.systemFont(10);
    t.textColor = PALETTE.tertiary;
  } else {
    agents.forEach((ag, idx) => {
      if (idx > 0) left.addSpacer(5);
      const r = left.addStack();
      r.centerAlignContent();
      const n = r.addText(ag.name);
      n.font = Font.mediumSystemFont(10);
      n.textColor = PALETTE.ink;
      n.lineLimit = 1;
      r.addSpacer();
      const p = r.addText(ag.used_percent != null ? Math.round(ag.used_percent) + "%" : "待测");
      p.font = Font.mediumMonospacedSystemFont(9.5);
      p.textColor = ag.used_percent >= 75 ? PALETTE.amber : PALETTE.secondary;
      left.addSpacer(2.5);
      const img = left.addImage(drawProgressBar(ag.used_percent ?? 0, 126, 4));
      img.imageSize = new Size(126, 4);
    });
  }

  grid.addSpacer(8);

  // Right: Experiments + Deadlines + Paper glance
  const right = addCard(grid, cfg.url + "/#deadlines", [8, 9, 8, 9], 12);
  addCardHeader(
    right,
    "square.grid.2x2",
    PALETTE.accent,
    "科研动态",
    `${d.experiments?.running || 0} 运行`
  );
  right.addSpacer(5);

  const next = (d.deadlines || [])[0];
  const r1 = right.addStack();
  r1.centerAlignContent();
  addSymbol(r1, "calendar", 9.5, PALETTE.amber);
  r1.addSpacer(4);
  const dt = r1.addText(next ? `${next.title} · 剩 ${next.days_left} 天` : "暂无待截稿顶会");
  dt.font = Font.mediumSystemFont(10);
  dt.textColor = PALETTE.ink;
  dt.lineLimit = 1;

  right.addSpacer(4);
  const paper = (d.papers || [])[0];
  const r2 = right.addStack();
  r2.centerAlignContent();
  addSymbol(r2, "doc.text", 9.5, PALETTE.secondary);
  r2.addSpacer(4);
  const pt = r2.addText(paper ? `${paper.venue} · ${paper.title}` : "等待论文同步");
  pt.font = Font.systemFont(9.8);
  pt.textColor = PALETTE.secondary;
  pt.lineLimit = 2;

  return w;
}

/**
 * Large Widget (329x345pt) — Mirrors the Full Research Hub Overview Bento Grid:
 * 1. Header Bar
 * 2. Full-Width AI Agent Live Quota HUD Strip
 * 3. 2-Column Bento Row: [Experiments & GPU]  |  [CCF-A Deadlines]
 * 4. Full-Width Paper Radar Card (Top 2 CCF-A Spotlight/Oral Papers)
 * 5. Bottom Strip: Latest Tech News + Idea Bank Count
 */
function buildLargeOverviewWidget(cfg, payload) {
  const w = new ListWidget();
  w.setPadding(13, 13, 12, 13);
  applyGlassShell(w, cfg.url);
  const d = payload.data;

  renderTopHeader(w, d, payload.offline, false);
  w.addSpacer(8);

  if (!d) {
    const card = addCard(w, cfg.url, [14, 14, 14, 14], 14);
    const title = card.addText("尚未连接 Research Hub 服务");
    title.font = Font.semiboldSystemFont(13);
    title.textColor = PALETTE.ink;
    card.addSpacer(5);
    const body = card.addText(
      "长按桌面小组件 → 编辑小组件 → 在 Parameter 填入工作台 HTTPS 地址（如设置阅读密码，格式为 https://hub.example.com|密码）。"
    );
    body.font = Font.systemFont(11.5);
    body.textColor = PALETTE.secondary;
    return w;
  }

  // 1. AI Agent Live Quota HUD Strip
  const quotaCard = addCard(w, cfg.url + "/#overview", [8, 10, 8, 10], 13);
  const agents = (d.agents || []).slice(0, 2);
  addCardHeader(quotaCard, "sparkles", PALETTE.green, "AI Agent 实时额度", `${(d.agents || []).length} 已连接`);
  quotaCard.addSpacer(6);

  if (!agents.length) {
    const emptyAg = quotaCard.addText("前往工作台配置 CLI 登录或 API 账户");
    emptyAg.font = Font.systemFont(10.5);
    emptyAg.textColor = PALETTE.tertiary;
  } else {
    const agRow = quotaCard.addStack();
    agRow.layoutHorizontally();
    agents.forEach((ag, idx) => {
      if (idx > 0) agRow.addSpacer(10);
      const col = agRow.addStack();
      col.layoutVertically();
      const top = col.addStack();
      top.centerAlignContent();
      const name = top.addText(ag.name);
      name.font = Font.semiboldSystemFont(10.5);
      name.textColor = PALETTE.ink;
      name.lineLimit = 1;
      top.addSpacer();
      const pctStr = ag.used_percent != null ? `${Math.round(ag.used_percent)}%` : "待观测";
      const pct = top.addText(pctStr);
      pct.font = Font.mediumMonospacedSystemFont(10);
      pct.textColor =
        ag.used_percent >= 95 ? PALETTE.red : ag.used_percent >= 75 ? PALETTE.amber : PALETTE.secondary;

      col.addSpacer(3);
      const barW = agents.length > 1 ? 134 : 280;
      const bar = col.addImage(drawProgressBar(ag.used_percent ?? 0, barW, 4.5));
      bar.imageSize = new Size(barW, 4.5);

      const reset = countdownText(ag.reset_at);
      col.addSpacer(2.5);
      const sub = col.addText(
        ag.used_percent != null
          ? `${ag.window_label || "主窗口"}${reset ? " · " + reset + " 后重置" : ""}`
          : "已就绪 · 对话或检测后读取"
      );
      sub.font = Font.systemFont(9);
      sub.textColor = PALETTE.tertiary;
      sub.lineLimit = 1;
    });
  }

  w.addSpacer(7);

  // 2. Middle 2-Column Bento Row: [Experiments & GPU] | [CCF-A Deadlines]
  const midRow = w.addStack();
  midRow.layoutHorizontally();

  // Left: Experiments & GPU
  const expCard = addCard(midRow, cfg.url + "/#experiments", [8, 10, 8, 10], 13);
  expCard.size = new Size(147, 88);
  const runCount = d.experiments?.running || 0;
  const doneCount = d.experiments?.succeeded || 0;
  const gpuOnline = d.gpus?.online_hosts || 0;
  const gpuTotal = d.gpus?.total_gpus || 0;
  addCardHeader(expCard, "waveform.path.ecg", PALETTE.green, "实验 & GPU", `${runCount} 运行`);
  expCard.addSpacer(5);

  const kpi = expCard.addText(`${runCount} 运行 · ${doneCount} 完成 · ${gpuTotal} 卡`);
  kpi.font = Font.mediumMonospacedSystemFont(9.8);
  kpi.textColor = PALETTE.secondary;
  kpi.lineLimit = 1;
  expCard.addSpacer(4);

  const topRun = (d.experiments?.top || [])[0];
  const topGpu = (d.gpus?.top || [])[0];
  if (topRun) {
    const rn = expCard.addText(topRun.name);
    rn.font = Font.mediumSystemFont(10);
    rn.textColor = PALETTE.ink;
    rn.lineLimit = 1;
    if (topRun.progress != null) {
      expCard.addSpacer(3);
      const rb = expCard.addImage(drawProgressBar(topRun.progress, 125, 4));
      rb.imageSize = new Size(125, 4);
    }
  } else if (topGpu) {
    const gn = expCard.addText(`${topGpu.host} · ${topGpu.name}`);
    gn.font = Font.mediumSystemFont(9.8);
    gn.textColor = PALETTE.ink;
    gn.lineLimit = 1;
    expCard.addSpacer(2);
    const gm = expCard.addText(
      `利用率 ${topGpu.utilization ?? 0}%${topGpu.temp_c != null ? " · " + topGpu.temp_c + "°C" : ""}`
    );
    gm.font = Font.mediumMonospacedSystemFont(9);
    gm.textColor = PALETTE.tertiary;
  } else {
    const idle = expCard.addText(gpuOnline > 0 ? "GPU 节点空闲待命" : "等待实验与 GPU 接入");
    idle.font = Font.systemFont(9.8);
    idle.textColor = PALETTE.tertiary;
    idle.lineLimit = 2;
  }

  midRow.addSpacer(8);

  // Right: CCF-A Deadlines
  const ddlCard = addCard(midRow, cfg.url + "/#deadlines", [8, 10, 8, 10], 13);
  ddlCard.size = new Size(147, 88);
  const ddls = (d.deadlines || []).slice(0, 3);
  addCardHeader(ddlCard, "calendar", PALETTE.amber, "会议截稿", "CCF A");
  ddlCard.addSpacer(5);

  if (!ddls.length) {
    const noDdl = ddlCard.addText("暂无待截稿会议");
    noDdl.font = Font.systemFont(10);
    noDdl.textColor = PALETTE.tertiary;
  } else {
    ddls.forEach((item, idx) => {
      if (idx > 0) ddlCard.addSpacer(3.5);
      const r = ddlCard.addStack();
      r.centerAlignContent();
      const t = r.addText(item.title);
      t.font = Font.mediumSystemFont(10);
      t.textColor = PALETTE.ink;
      t.lineLimit = 1;
      r.addSpacer();
      const leftDays = item.days_left;
      const badge = r.addText(leftDays <= 0 ? "今日" : `${leftDays}天`);
      badge.font = Font.mediumMonospacedSystemFont(9.5);
      badge.textColor = leftDays <= 3 ? PALETTE.red : leftDays <= 14 ? PALETTE.amber : PALETTE.secondary;
    });
  }

  w.addSpacer(7);

  // 3. Full-Width Paper Radar Card
  const paperCard = addCard(w, cfg.url + "/#papers", [8, 10, 8, 10], 13);
  const papers = (d.papers || []).slice(0, 2);
  addCardHeader(
    paperCard,
    "doc.text.magnifyingglass",
    PALETTE.ink,
    "论文雷达",
    `${d.papers_total || papers.length} 篇 · CCF A`
  );
  paperCard.addSpacer(5);

  if (!papers.length) {
    const noP = paperCard.addText("等待每日顶会精选论文同步");
    noP.font = Font.systemFont(10);
    noP.textColor = PALETTE.tertiary;
  } else {
    papers.forEach((p, idx) => {
      if (idx > 0) paperCard.addSpacer(4.5);
      const pr = paperCard.addStack();
      pr.centerAlignContent();

      const pill = pr.addStack();
      pill.backgroundColor = PALETTE.pillBg;
      pill.cornerRadius = 4;
      pill.setPadding(1, 5, 1, 5);
      const vt = pill.addText(p.venue || "CCF A");
      vt.font = Font.semiboldSystemFont(8.5);
      vt.textColor = PALETTE.secondary;
      vt.lineLimit = 1;

      pr.addSpacer(5);
      const pt = pr.addText(p.title);
      pt.font = Font.mediumSystemFont(10);
      pt.textColor = PALETTE.ink;
      pt.lineLimit = 1;
    });
  }

  w.addSpacer(6);

  // 4. Bottom Compact Strip: Latest Tech News + Idea Bank
  const footCard = addCard(w, cfg.url + "/#news", [6, 10, 6, 10], 11);
  const footRow = footCard.addStack();
  footRow.centerAlignContent();
  addSymbol(footRow, "newspaper", 9.5, PALETTE.accent);
  footRow.addSpacer(5);
  const topNews = (d.news || [])[0];
  const nt = footRow.addText(topNews ? topNews.title : "科技快讯已就绪");
  nt.font = Font.systemFont(9.8);
  nt.textColor = PALETTE.secondary;
  nt.lineLimit = 1;

  footRow.addSpacer(6);
  const ideaPill = footRow.addStack();
  ideaPill.url = cfg.url + "/#ideas";
  ideaPill.backgroundColor = PALETTE.pillBg;
  ideaPill.cornerRadius = 6;
  ideaPill.setPadding(1.5, 6, 1.5, 6);
  ideaPill.centerAlignContent();
  addSymbol(ideaPill, "lightbulb", 8.5, PALETTE.amber);
  ideaPill.addSpacer(3);
  const ic = ideaPill.addText(`${d.ideas_count || 0}`);
  ic.font = Font.mediumMonospacedSystemFont(9);
  ic.textColor = PALETTE.ink;

  return w;
}

async function main() {
  const cfg = resolveConfig();
  const payload = await fetchHubData(cfg);
  const family = config.widgetFamily || "large";

  let widget;
  if (family === "accessoryRectangular" || family === "accessoryInline" || family === "accessoryCircular") {
    widget = buildLockScreenWidget(cfg, payload);
  } else if (family === "small") {
    widget = buildSmallWidget(cfg, payload);
  } else if (family === "medium") {
    widget = buildMediumWidget(cfg, payload);
  } else {
    widget = buildLargeOverviewWidget(cfg, payload);
  }

  if (config.runsInWidget) {
    Script.setWidget(widget);
  } else {
    const alert = new Alert();
    alert.title = "Research Hub 小组件预览";
    alert.message = "选择要在 Scriptable 内预览的 iPhone 小组件尺寸：";
    alert.addAction("大号总览（推荐 · 完整科研工作台）");
    alert.addAction("中号双栏（Agent 额度 + 截稿/论文）");
    alert.addAction("小号速览（额度 + 实验 + 最近截稿）");
    alert.addCancelAction("取消");
    const choice = await alert.presentSheet();
    if (choice === 0) await buildLargeOverviewWidget(cfg, payload).presentLarge();
    else if (choice === 1) await buildMediumWidget(cfg, payload).presentMedium();
    else if (choice === 2) await buildSmallWidget(cfg, payload).presentSmall();
  }
  Script.complete();
}

await main();
