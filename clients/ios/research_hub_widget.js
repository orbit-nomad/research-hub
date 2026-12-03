// Research Hub — iOS Scriptable widget
// -----------------------------------------------------------------------------
// The Research Hub server injects the two placeholders below when it serves
// `/api/widget/script` (Settings -> Widget Studio -> Copy Scriptable Script).
// Keep them as the first executable constants so server-side replacement is a
// simple, safe JavaScript string-literal substitution.
//
//   BASE  : public Research Hub origin, e.g. "https://rh.example.com"
//   TOKEN : optional bearer token (empty when the server does not require auth)
//
// Families: large / medium / small / accessoryRectangular (Lock Screen).
// Everything structural is achromatic; colour is reserved for live telemetry
// (ok / warn / crit) exactly as specified by DESIGN.md.
// -----------------------------------------------------------------------------

const BASE = "__RESEARCH_HUB_URL__";
const TOKEN = "__RESEARCH_HUB_TOKEN__";

const CACHE_FILE = "research_hub_widget_cache.json";
const REFRESH_MINUTES = 15;
const FETCH_TIMEOUT = 6;

// ---------------------------------------------------------------------------
// Achromatic palette + semantic telemetry colours
// ---------------------------------------------------------------------------

function dynamic(light, dark) {
  return Color.dynamic(new Color(light), new Color(dark));
}

function dynamicAlpha(lightHex, lightAlpha, darkHex, darkAlpha) {
  return Color.dynamic(new Color(lightHex, lightAlpha), new Color(darkHex, darkAlpha));
}

const C = {
  ink: dynamic("#101012", "#f5f5f7"),
  ink2: dynamicAlpha("000000", 0.56, "ffffff", 0.62),
  ink3: dynamicAlpha("000000", 0.38, "ffffff", 0.40),
  hairline: dynamicAlpha("000000", 0.08, "ffffff", 0.12),
  card: dynamicAlpha("ffffff", 0.58, "ffffff", 0.055),
  cardStrong: dynamicAlpha("ffffff", 0.78, "1c1c20", 0.46),
  track: dynamicAlpha("000000", 0.10, "ffffff", 0.14),
  canvasA: dynamic("#fbfbfd", "#1d1d21"),
  canvasB: dynamic("#e9ebef", "#0a0a0b"),
  clear: new Color("#000000", 0),
  ok: dynamic("#248a3d", "#30d158"),
  warn: dynamic("#b25000", "#ffd60a"),
  crit: dynamic("#d70015", "#ff453a"),
};

function statusColor(status, exhausted) {
  if (exhausted || status === "exh") return C.crit;
  if (status === "crit") return C.crit;
  if (status === "warn") return C.warn;
  if (status === "unk") return C.ink3;
  return C.ok;
}

function urgencyColor(urgency) {
  const u = String(urgency || "").toLowerCase();
  if (u === "crit" || u === "critical" || u === "past") return u === "past" ? C.ink3 : C.crit;
  if (u === "warn" || u === "warning") return C.warn;
  return C.ok;
}

// ---------------------------------------------------------------------------
// Typography / primitive helpers
// ---------------------------------------------------------------------------

function font(size, weight) {
  switch (weight) {
    case "bold": return Font.boldSystemFont(size);
    case "semibold": return Font.semiboldSystemFont(size);
    case "medium": return Font.mediumSystemFont(size);
    case "light": return Font.lightSystemFont(size);
    default: return Font.systemFont(size);
  }
}

function mono(size, weight) {
  try {
    if (Font.monospacedDigitSystemFont) {
      return Font.monospacedDigitSystemFont(size, weight || "medium");
    }
    if (Font.monospacedSystemFont) {
      return Font.monospacedSystemFont(size, weight || "medium");
    }
  } catch (e) {
    // fall through
  }
  return font(size, weight);
}

function addText(parent, value, size, color, weight, opts) {
  opts = opts || {};
  const text = parent.addText(String(value == null ? "" : value));
  text.font = weight === "mono" ? mono(size, opts.monoWeight || "medium") : font(size, weight);
  text.textColor = color || C.ink;
  text.lineLimit = opts.lines || 1;
  if (text.minimumScaleFactor !== undefined) {
    text.minimumScaleFactor = opts.scale === false ? 1 : 0.62;
  }
  return text;
}

function hstack(parent, spacing) {
  const stack = parent.addStack();
  stack.layoutHorizontally();
  stack.spacing = spacing == null ? 4 : spacing;
  if (stack.centerAlignContent) stack.centerAlignContent();
  return stack;
}

function vstack(parent, spacing) {
  const stack = parent.addStack();
  stack.layoutVertically();
  stack.spacing = spacing == null ? 3 : spacing;
  return stack;
}

function spacer(parent) {
  if (parent.addSpacer) parent.addSpacer();
}

function truncate(value, limit) {
  const text = String(value == null ? "" : value).replace(/\s+/g, " ").trim();
  if (text.length <= limit) return text;
  return text.slice(0, Math.max(1, limit - 1)) + "\u2026";
}

function num(value, fallback) {
  const n = Number(value);
  if (!isFinite(n)) return fallback === undefined ? 0 : fallback;
  return n;
}

function array(value) {
  return Array.isArray(value) ? value : [];
}

// ---------------------------------------------------------------------------
// Deep links + data formatting
// ---------------------------------------------------------------------------

function baseUrl() {
  const value = String(BASE || "").trim();
  if (!value || value.indexOf("__RESEARCH_HUB_URL__") !== -1) return "";
  return value.replace(/\/+$/, "");
}

function isConfigured() {
  return baseUrl().length > 0;
}

function deepLink(fragment) {
  const base = baseUrl();
  if (!base) return "";
  let path = String(fragment || "#/overview");
  if (path.charAt(0) !== "#") path = "#" + path;
  return base + "/" + path;
}

function paperLink(id) {
  return deepLink("#/papers/" + encodeURIComponent(String(id || "")));
}

function ideaLink(id) {
  return deepLink("#/ideas/" + encodeURIComponent(String(id || "")));
}

const AGENT_NAMES = { cc: "CC", cx: "CX", ag: "AG", ds: "DS" };

function agentName(key) {
  return AGENT_NAMES[String(key || "").toLowerCase()] || truncate(String(key || "?").toUpperCase(), 2);
}

function formatPercent(agent, compact) {
  if (!agent) return "\u2014";
  if (num(agent.x, 0) === 1) return "EXH";
  const p = num(agent.p, -1);
  if (p < 0) {
    const balance = agent.b ? String(agent.b) : "";
    return balance ? truncate(balance, compact ? 5 : 10) : "\u2014";
  }
  return Math.round(p) + "%";
}

function countdown(seconds, detailed) {
  if (seconds === null || seconds === undefined) return "\u5f85\u5b9a";
  const s = Number(seconds);
  if (!isFinite(s)) return "\u5f85\u5b9a";
  if (s <= 0) return "\u5df2\u622a\u6b62";
  const days = Math.floor(s / 86400);
  const hours = Math.floor((s % 86400) / 3600);
  const mins = Math.floor((s % 3600) / 60);
  if (days > 0) {
    if (!detailed) return days + "d";
    return days + "d " + (hours > 0 ? hours + "h" : "0h");
  }
  if (hours > 0) return hours + "h " + (mins > 0 ? mins + "m" : "0m");
  return Math.max(1, mins) + "m";
}

function resetLabel(seconds) {
  const s = num(seconds, 0);
  if (s <= 0) return "";
  return countdown(s, false);
}

function modeLabel(mode) {
  const m = String(mode || "").toLowerCase();
  if (m === "live") return "LIVE";
  if (m === "cached") return "CACHED";
  if (m === "seed") return "SEED";
  return "SYNC";
}

function gpuSummary(gpu) {
  const g = gpu || {};
  const total = num(g.g, 0);
  if (!total) return "\u65e0 GPU \u8282\u70b9";
  const nodes = num(g.n, 0);
  const busy = num(g.b, 0);
  const util = Math.round(num(g.u, 0));
  const hot = Math.round(num(g.h, 0));
  return (nodes > 0 ? nodes + "N \u00b7 " : "") + busy + "/" + total + " \u00b7 " + util + "% \u00b7 " + hot + "\u00b0C";
}

// ---------------------------------------------------------------------------
// Glass primitives
// ---------------------------------------------------------------------------

function paintCanvas(widget, family) {
  if (String(family).indexOf("accessory") === 0) {
    widget.backgroundColor = C.clear;
    return;
  }
  const gradient = new LinearGradient();
  gradient.colors = [C.canvasA, C.canvasB];
  gradient.locations = [0, 1];
  if (typeof Point !== "undefined") {
    gradient.startPoint = new Point(0, 0);
    gradient.endPoint = new Point(1, 1);
  }
  widget.backgroundGradient = gradient;
  widget.cornerRadius = family === "large" ? 26 : family === "medium" ? 24 : 22;
}

function glassCard(parent, opts) {
  opts = opts || {};
  const card = parent.addStack();
  card.layoutVertically();
  card.spacing = opts.spacing == null ? 2 : opts.spacing;
  const pad = opts.padding == null ? 6 : opts.padding;
  card.setPadding(pad, pad + 1, pad, pad + 1);
  card.backgroundColor = C.card;
  card.cornerRadius = opts.radius == null ? 12 : opts.radius;
  card.borderWidth = 1;
  card.borderColor = C.hairline;
  return card;
}

function addMeter(parent, percent, width, height, color) {
  const track = parent.addStack();
  track.size = new Size(width, height);
  track.cornerRadius = height / 2;
  track.backgroundColor = C.track;
  track.layoutHorizontally();
  const p = num(percent, -1);
  if (p >= 0) {
    const fill = track.addStack();
    const clamped = Math.max(0, Math.min(100, p));
    fill.size = new Size(Math.max(2, Math.round(width * clamped / 100)), height);
    fill.cornerRadius = height / 2;
    fill.backgroundColor = color;
  }
  return track;
}

function addBrandMark(row) {
  const dot = row.addStack();
  dot.size = new Size(5, 5);
  dot.cornerRadius = 2.5;
  dot.backgroundColor = C.ink;
}

function addOfflineBadge(row) {
  const badge = row.addStack();
  badge.layoutHorizontally();
  badge.spacing = 3;
  if (badge.centerAlignContent) badge.centerAlignContent();
  const dot = badge.addStack();
  dot.size = new Size(4, 4);
  dot.cornerRadius = 2;
  dot.backgroundColor = C.ink2;
  addText(badge, "\u79bb\u7ebf", 8, C.ink2, "medium");
}

function buildHeader(widget, payload, offline, compact) {
  const row = hstack(widget, 5);
  if (!compact) addBrandMark(row);
  addText(row, compact ? "RH" : "RESEARCH HUB", compact ? 10 : 10.5, C.ink, "bold");
  if (!compact) {
    addText(row, "\u00b7", 10, C.ink3, "regular");
    addText(row, "DAILY RESEARCH", 7.5, C.ink3, "mono");
  }
  spacer(row);
  if (offline) {
    addOfflineBadge(row);
  } else {
    addText(row, modeLabel(payload && payload.m), 7.5, C.ink3, "mono");
  }
  row.url = deepLink("#/overview");
  return row;
}

// ---------------------------------------------------------------------------
// Agent quota
// ---------------------------------------------------------------------------

function quotaRow(parent, agent, opts) {
  opts = opts || {};
  const row = hstack(parent, opts.compact ? 4 : 6);
  row.url = deepLink("#/assistant?panel=quota");

  const nameWidth = opts.compact ? 18 : 22;
  const nameStack = row.addStack();
  nameStack.size = new Size(nameWidth, opts.compact ? 10 : 12);
  nameStack.layoutHorizontally();
  addText(nameStack, agentName(agent.k), opts.compact ? 8 : 9, C.ink2, "semibold");

  const color = statusColor(agent.s, num(agent.x, 0) === 1);
  const p = num(agent.p, -1);
  const meterWidth = opts.barWidth == null ? 100 : opts.barWidth;
  addMeter(row, p, meterWidth, opts.compact ? 4 : 5, color);

  const pctStack = row.addStack();
  pctStack.size = new Size(opts.compact ? 30 : 34, opts.compact ? 10 : 12);
  pctStack.layoutHorizontally();
  spacer(pctStack);
  addText(pctStack, formatPercent(agent), opts.compact ? 8 : 9, color, "mono",
    { monoWeight: "semibold" });

  if (opts.reset) {
    spacer(row);
    const reset = resetLabel(agent.r);
    const resetStack = row.addStack();
    resetStack.size = new Size(34, 12);
    resetStack.layoutHorizontally();
    spacer(resetStack);
    addText(resetStack, reset || "\u00b7", 7.5, C.ink3, "mono");
  }
  return row;
}

function agentGrid(widget, payload, cellWidth) {
  const agents = array(payload && payload.ag).slice(0, 4);
  const columns = [];
  const grid = vstack(widget, 5);
  if (!agents.length) {
    addText(grid, "\u989d\u5ea6\u6570\u636e\u4e0d\u53ef\u7528", 9, C.ink3, "regular");
    return grid;
  }
  for (let i = 0; i < Math.ceil(agents.length / 2); i += 1) {
    const row = hstack(grid, 6);
    const pair = agents.slice(i * 2, i * 2 + 2);
    pair.forEach(function (agent) {
      const cell = row.addStack();
      cell.layoutVertically();
      cell.spacing = 2;
      cell.size = new Size(cellWidth, 24);
      cell.url = deepLink("#/assistant?panel=quota");
      const top = hstack(cell, 3);
      addText(top, agentName(agent.k), 8.5, C.ink2, "semibold");
      spacer(top);
      addText(top, formatPercent(agent), 8.5,
        statusColor(agent.s, num(agent.x, 0) === 1), "mono", { monoWeight: "semibold" });
      addMeter(cell, num(agent.p, -1), cellWidth, 4,
        statusColor(agent.s, num(agent.x, 0) === 1));
    });
    if (pair.length === 1) spacer(row);
  }
  return grid;
}

// ---------------------------------------------------------------------------
// Shared section rows
// ---------------------------------------------------------------------------

function deadlineRow(parent, deadline, compact) {
  const row = hstack(parent, 4);
  row.url = deepLink("#/deadlines");
  addText(row, String(deadline.c || "CCF") + " " + String(deadline.y || ""), compact ? 9 : 9.5,
    C.ink, "semibold");
  spacer(row);
  addText(row, countdown(deadline.d, !compact), compact ? 9 : 9.5,
    urgencyColor(deadline.u), "mono", { monoWeight: "semibold" });
  return row;
}

function paperRow(parent, paper, compact) {
  const row = hstack(parent, 4);
  row.url = paperLink(paper.i);
  const badge = String(paper.v || "arXiv") + (paper.x ? " \u00b7 " + String(paper.x) : "");
  addText(row, badge, compact ? 7 : 7.5, C.ink3, "mono");
  addText(row, truncate(paper.t || paper.i, compact ? 32 : 48), compact ? 8.5 : 9,
    C.ink, "medium");
  return row;
}

function runRow(parent, run) {
  const row = hstack(parent, 4);
  row.url = deepLink("#/telemetry");
  addText(row, truncate(run.n || "run", 15), 8.5, C.ink, "medium");
  const status = String(run.s || "run");
  addText(row, status.toUpperCase(), 7, C.ink3, "mono");
  spacer(row);
  const bits = [];
  if (num(run.st, -1) >= 0) bits.push("step " + Math.round(num(run.st, 0)));
  if (num(run.l, -1) >= 0) bits.push("loss " + num(run.l, 0).toFixed(3));
  if (bits.length) addText(row, bits.join(" \u00b7 "), 7.5, C.ink2, "mono");
  const trend = num(run.tr, 0);
  if (trend === 1) addText(row, "\u2191", 8, C.crit, "mono");
  else if (trend === -1) addText(row, "\u2193", 8, C.ok, "mono");
  return row;
}

// ---------------------------------------------------------------------------
// Large Bento
// ---------------------------------------------------------------------------

function buildLarge(widget, payload, offline) {
  widget.setPadding(12, 12, 12, 12);
  widget.spacing = 5;
  buildHeader(widget, payload, offline, false);

  // Row 1 — four live agent quota bars.
  const agentsCard = glassCard(widget);
  const agentHead = hstack(agentsCard, 4);
  agentHead.url = deepLink("#/assistant?panel=quota");
  addText(agentHead, "AGENT QUOTA", 8.5, C.ink2, "semibold");
  spacer(agentHead);
  addText(agentHead, array(payload.ag).length + " AGENTS", 7.5, C.ink3, "mono");
  const agents = array(payload.ag).slice(0, 4);
  if (!agents.length) {
    addText(agentsCard, "\u989d\u5ea6\u6570\u636e\u4e0d\u53ef\u7528", 9, C.ink3, "regular");
  } else {
    agents.forEach(function (agent) {
      quotaRow(agentsCard, agent, { barWidth: 144, reset: true, compact: false });
    });
  }

  // Row 2 — GPU health + active training runs strip.
  const gpuCard = glassCard(widget);
  gpuCard.url = deepLink("#/telemetry");
  const gpuHead = hstack(gpuCard, 4);
  addText(gpuHead, "GPU / ACTIVE RUNS", 8.5, C.ink2, "semibold");
  spacer(gpuHead);
  addText(gpuHead, gpuSummary(payload.gpu), 9, C.ink, "mono");
  addMeter(gpuCard, num(payload.gpu && payload.gpu.u, 0), 252, 4,
    num(payload.gpu && payload.gpu.d, 0) === 1 ? C.ink3 : C.ok);
  const runs = array(payload.run).slice(0, 2);
  if (runs.length) {
    runs.forEach(function (run) { runRow(gpuCard, run); });
  } else {
    addText(gpuCard, "\u65e0\u6d3b\u8dc3\u8bad\u7ec3", 8, C.ink3, "regular");
  }

  // Row 3 — CCF A deadlines.
  const deadlineCard = glassCard(widget);
  const deadlineHead = hstack(deadlineCard, 4);
  deadlineHead.url = deepLink("#/deadlines");
  addText(deadlineHead, "CCF-A DEADLINES", 8.5, C.ink2, "semibold");
  spacer(deadlineHead);
  addText(deadlineHead, "FULL PAPER", 7, C.ink3, "mono");
  const deadlines = array(payload.ddl).slice(0, 2);
  if (deadlines.length) {
    deadlines.forEach(function (deadline) { deadlineRow(deadlineCard, deadline, false); });
  } else {
    addText(deadlineCard, "\u6682\u65e0\u622a\u7a3f\u4fe1\u606f", 8.5, C.ink3, "regular");
  }

  // Row 4 — today's top papers.
  const paperCard = glassCard(widget);
  const paperHead = hstack(paperCard, 4);
  paperHead.url = deepLink("#/papers");
  addText(paperHead, "TODAY'S TOP PAPERS", 8.5, C.ink2, "semibold");
  spacer(paperHead);
  addText(paperHead, "RADAR", 7, C.ink3, "mono");
  const papers = array(payload.pap).slice(0, 2);
  if (papers.length) {
    papers.forEach(function (paper) { paperRow(paperCard, paper, false); });
  } else {
    addText(paperCard, "\u4eca\u65e5\u6682\u65e0\u8bba\u6587", 8.5, C.ink3, "regular");
  }

  // Row 5 — tech news + idea bank excerpts.
  const footer = glassCard(widget);
  const news = array(payload.nw)[0];
  const idea = array(payload.idea)[0];
  if (news) {
    const row = hstack(footer, 4);
    row.url = deepLink("#/news");
    addText(row, "TECH NEWS", 7, C.ink3, "semibold");
    addText(row, truncate(news.t || "", 54), 8.5, C.ink2, "regular");
  }
  if (idea) {
    const row = hstack(footer, 4);
    row.url = ideaLink(idea.i);
    addText(row, "IDEA BANK", 7, C.ink3, "semibold");
    addText(row, truncate(idea.t || "", 54), 8.5, C.ink2, "regular");
  }
  if (!news && !idea) {
    addText(footer, "\u5feb\u8baf\u4e0e\u7075\u611f\u6682\u65e0", 8.5, C.ink3, "regular");
  }
  return widget;
}

// ---------------------------------------------------------------------------
// Medium
// ---------------------------------------------------------------------------

function buildMedium(widget, payload, offline) {
  widget.setPadding(8, 10, 8, 10);
  widget.spacing = 2;
  buildHeader(widget, payload, offline, false);

  const agentsCard = glassCard(widget, { spacing: 1, padding: 3, radius: 12 });
  const agents = array(payload.ag).slice(0, 4);
  if (!agents.length) {
    addText(agentsCard, "\u989d\u5ea6\u6570\u636e\u4e0d\u53ef\u7528", 9, C.ink3, "regular");
  } else {
    agents.forEach(function (agent) {
      quotaRow(agentsCard, agent, { barWidth: 204, compact: true });
    });
  }

  const infoCard = glassCard(widget, { spacing: 2, padding: 3, radius: 11 });
  const gpuRow = hstack(infoCard, 4);
  gpuRow.url = deepLink("#/telemetry");
  addText(gpuRow, "GPU", 8, C.ink2, "semibold");
  addText(gpuRow, gpuSummary(payload.gpu), 8.5, C.ink, "mono");
  spacer(gpuRow);
  addText(gpuRow, num(payload.gpu && payload.gpu.u, 0) + "%", 8, C.ink2, "mono");
  const deadlines = array(payload.ddl).slice(0, 2);
  if (deadlines.length) {
    deadlines.forEach(function (deadline) { deadlineRow(infoCard, deadline, true); });
  } else {
    addText(infoCard, "CCF-A \u00b7 \u6682\u65e0\u622a\u7a3f", 8, C.ink3, "regular");
  }

  const paper = array(payload.pap)[0];
  if (paper) {
    const paperCard = glassCard(widget, { padding: 3, radius: 11 });
    paperRow(paperCard, paper, true);
  }
  return widget;
}

// ---------------------------------------------------------------------------
// Small
// ---------------------------------------------------------------------------

function buildSmall(widget, payload, offline) {
  widget.setPadding(10, 10, 10, 10);
  widget.spacing = 4;
  buildHeader(widget, payload, offline, true);

  agentGrid(widget, payload, 61);

  const gpuRow = hstack(widget, 4);
  gpuRow.url = deepLink("#/telemetry");
  addText(gpuRow, "GPU", 8, C.ink3, "semibold");
  addText(gpuRow, gpuSummary(payload.gpu), 8.5, C.ink2, "mono");
  spacer(gpuRow);
  addText(gpuRow, "UTIL", 7, C.ink3, "mono");

  const deadlineCard = glassCard(widget, { spacing: 0, padding: 5, radius: 11 });
  const deadline = array(payload.ddl)[0];
  if (deadline) {
    const row = hstack(deadlineCard, 3);
    row.url = deepLink("#/deadlines");
    addText(row, String(deadline.c || "CCF") + " " + String(deadline.y || ""), 9.5,
      C.ink, "semibold");
    spacer(row);
    addText(row, countdown(deadline.d, false), 9.5, urgencyColor(deadline.u), "mono",
      { monoWeight: "semibold" });
  } else {
    addText(deadlineCard, "\u6682\u65e0 CCF-A \u622a\u7a3f", 8.5, C.ink3, "regular");
  }
  return widget;
}

// ---------------------------------------------------------------------------
// Lock Screen (accessoryRectangular)
// ---------------------------------------------------------------------------

function buildLock(widget, payload, offline) {
  widget.setPadding(0, 0, 0, 0);
  widget.spacing = 2;
  widget.backgroundColor = C.clear;

  const head = hstack(widget, 3);
  addText(head, "RH", 8, C.ink, "bold");
  addText(head, "\u00b7 4 AGENTS", 7, C.ink3, "mono");
  spacer(head);
  if (offline) addText(head, "\u79bb\u7ebf", 7, C.ink2, "medium");

  const agents = array(payload.ag).slice(0, 4);
  const agentRow = hstack(widget, 4);
  agentRow.url = deepLink("#/assistant?panel=quota");
  if (!agents.length) {
    addText(agentRow, "\u989d\u5ea6\u4e0d\u53ef\u7528", 8, C.ink3, "regular");
  } else {
    agents.forEach(function (agent) {
      const color = statusColor(agent.s, num(agent.x, 0) === 1);
      addText(agentRow, agentName(agent.k), 8, C.ink2, "semibold");
      addText(agentRow, formatPercent(agent, true), 8.5, color, "mono", { monoWeight: "semibold" });
    });
  }

  const deadline = array(payload.ddl)[0];
  const deadlineRowStack = hstack(widget, 3);
  deadlineRowStack.url = deepLink("#/deadlines");
  if (deadline) {
    addText(deadlineRowStack, String(deadline.c || "CCF") + " " + String(deadline.y || ""), 9.5,
      C.ink, "semibold");
    spacer(deadlineRowStack);
    addText(deadlineRowStack, countdown(deadline.d, false), 9.5,
      urgencyColor(deadline.u), "mono", { monoWeight: "semibold" });
  } else {
    addText(deadlineRowStack, "CCF-A \u00b7 \u5f85\u5b9a", 8.5, C.ink3, "regular");
  }
  return widget;
}

// ---------------------------------------------------------------------------
// Notice / error state
// ---------------------------------------------------------------------------

function buildNotice(widget, family, title, detail) {
  paintCanvas(widget, family);
  if (String(family).indexOf("accessory") === 0) {
    widget.setPadding(0, 0, 0, 0);
    widget.spacing = 2;
    addText(widget, "RH \u00b7 " + title, 9, C.ink, "semibold");
    addText(widget, truncate(detail, 26), 8, C.ink2, "regular");
    return widget;
  }
  widget.setPadding(14, 14, 14, 14);
  widget.spacing = 6;
  const header = hstack(widget, 4);
  addBrandMark(header);
  addText(header, "RESEARCH HUB", 10.5, C.ink, "bold");
  spacer(header);
  addOfflineBadge(header);
  const body = glassCard(widget);
  addText(body, title, 13, C.ink, "semibold");
  addText(body, detail, 9.5, C.ink2, "regular", { lines: 3, scale: false });
  addText(body, "\u5728 Settings \u2192 Widget Studio \u91cd\u65b0\u5bfc\u51fa\u811a\u672c", 8,
    C.ink3, "regular", { lines: 2 });
  const overview = deepLink("#/overview");
  if (overview) widget.url = overview;
  return widget;
}

// ---------------------------------------------------------------------------
// Cache + network
// ---------------------------------------------------------------------------

function cachePath() {
  const fm = FileManager.local();
  return fm.joinPath(fm.documentsDirectory(), CACHE_FILE);
}

function loadCache() {
  try {
    const fm = FileManager.local();
    const path = cachePath();
    if (!fm.fileExists(path)) return null;
    const parsed = JSON.parse(fm.readString(path));
    if (!parsed || typeof parsed !== "object") return null;
    if (parsed.base && parsed.base !== baseUrl()) return null;
    if (parsed.payload && typeof parsed.payload === "object") {
      return { payload: parsed.payload, etag: parsed.etag || "", savedAt: parsed.saved_at || "" };
    }
    // Tolerate a raw payload written by an older build.
    if (parsed.t || parsed.ag) return { payload: parsed, etag: "", savedAt: "" };
  } catch (e) {
    // A corrupt cache must never break the widget.
  }
  return null;
}

function saveCache(payload, etag) {
  try {
    const fm = FileManager.local();
    fm.writeString(cachePath(), JSON.stringify({
      base: baseUrl(),
      etag: etag || "",
      saved_at: new Date().toISOString(),
      payload: payload,
    }));
  } catch (e) {
    // Best effort only.
  }
}

function headerValue(headers, name) {
  if (!headers) return "";
  const wanted = String(name || "").toLowerCase();
  for (const key in headers) {
    if (String(key).toLowerCase() === wanted) return String(headers[key]);
  }
  return "";
}

async function fetchPayload(size) {
  const cached = loadCache();
  const request = new Request(baseUrl() + "/api/widget?size=" + encodeURIComponent(size));
  request.method = "GET";
  request.timeoutInterval = FETCH_TIMEOUT;
  request.headers = {
    "Accept": "application/json",
    "User-Agent": "ResearchHubWidget/1.0 (Scriptable)",
  };
  const token = String(TOKEN || "").trim();
  if (token && token.indexOf("__RESEARCH_HUB_TOKEN__") === -1) {
    request.headers["Authorization"] = "Bearer " + token;
  }
  if (cached && cached.etag) request.headers["If-None-Match"] = cached.etag;

  let body = "";
  try {
    body = await request.loadString();
  } catch (error) {
    const status = request.response ? request.response.statusCode : 0;
    if (status === 304 && cached) return cached.payload;
    throw error;
  }
  const status = request.response ? Number(request.response.statusCode) : 200;
  if (status === 304 && cached) return cached.payload;
  if (status < 200 || status >= 300) throw new Error("HTTP " + status);
  const payload = JSON.parse(body);
  if (!payload || typeof payload !== "object") throw new Error("invalid widget payload");
  saveCache(payload, headerValue(request.response && request.response.headers, "etag"));
  return payload;
}

// ---------------------------------------------------------------------------
// Widget assembly
// ---------------------------------------------------------------------------

function resolveFamily() {
  const parameter = (typeof args !== "undefined" && args && args.widgetParameter)
    ? String(args.widgetParameter).trim().toLowerCase() : "";
  if (parameter) {
    if (parameter === "lock" || parameter === "accessory" || parameter === "accessoryrectangular") {
      return "accessoryRectangular";
    }
    if (parameter === "small" || parameter === "medium" || parameter === "large") return parameter;
  }
  const family = (typeof config !== "undefined" && config && config.widgetFamily)
    ? String(config.widgetFamily) : "";
  if (family === "accessoryRectangular") return family;
  if (family === "small" || family === "medium" || family === "large") return family;
  if (family.indexOf("accessory") === 0) return "accessoryRectangular";
  return "large";
}

function sizeForFamily(family) {
  if (family === "accessoryRectangular") return "lock";
  return family;
}

function buildWidget(family, payload, offline) {
  const widget = new ListWidget();
  const overview = deepLink("#/overview");
  if (overview) widget.url = overview;
  widget.refreshAfterDate = new Date(Date.now() + REFRESH_MINUTES * 60 * 1000);
  paintCanvas(widget, family);

  if (family === "accessoryRectangular") return buildLock(widget, payload, offline);
  if (family === "small") return buildSmall(widget, payload, offline);
  if (family === "medium") return buildMedium(widget, payload, offline);
  return buildLarge(widget, payload, offline);
}

function buildNoticeWidget(family, title, detail) {
  const widget = new ListWidget();
  const overview = deepLink("#/overview");
  if (overview) widget.url = overview;
  widget.refreshAfterDate = new Date(Date.now() + REFRESH_MINUTES * 60 * 1000);
  return buildNotice(widget, family, title, detail);
}

async function presentPreview(widget, family) {
  if (family === "small" && widget.presentSmall) return widget.presentSmall();
  if (family === "medium" && widget.presentMedium) return widget.presentMedium();
  return widget.presentLarge();
}

(async function main() {
  const family = resolveFamily();
  let payload = null;
  let offline = false;

  if (!isConfigured()) {
    const widget = buildNoticeWidget(family, "Widget \u672a\u914d\u7f6e",
      "\u670d\u52a1\u5668\u5730\u5740\u5360\u4f4d\u7b26\u5c1a\u672a\u6ce8\u5165\uff0c\u8bf7\u4ece Widget Studio \u590d\u5236\u811a\u672c\u3002");
    Script.setWidget(widget);
    if (typeof config !== "undefined" && !config.runsInWidget) {
      await presentPreview(widget, family);
    }
    Script.complete();
    return;
  }

  try {
    payload = await fetchPayload(sizeForFamily(family));
  } catch (error) {
    const cached = loadCache();
    if (cached && cached.payload) {
      payload = cached.payload;
      offline = true;
    }
  }

  let widget;
  if (payload) {
    widget = buildWidget(family, payload, offline);
  } else {
    widget = buildNoticeWidget(family, "\u65e0\u6cd5\u8fde\u63a5",
      "\u79bb\u7ebf\uff1a\u672a\u80fd\u8bfb\u53d6 Research Hub\uff0c\u4e14\u672c\u673a\u65e0\u7f13\u5b58\u3002\u8f7b\u70b9\u91cd\u8bd5\u3002");
  }

  Script.setWidget(widget);
  if (typeof config !== "undefined" && !config.runsInWidget) {
    await presentPreview(widget, family);
  }
  Script.complete();
})().catch(function (error) {
  try {
    const widget = buildNoticeWidget(resolveFamily(), "\u5c0f\u7ec4\u4ef6\u9519\u8bef",
      String((error && error.message) || error || "unknown error"));
    Script.setWidget(widget);
  } catch (ignored) {
    // Nothing else we can do inside a widget extension.
  }
  Script.complete();
});
