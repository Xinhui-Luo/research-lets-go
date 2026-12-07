---
title: "论文控制台（Paper Console）"
type: "dashboard-console"
cssclasses:
  - rlg-paper-console-wide
tags:
  - dashboard
  - research-lets-go
---

```dataviewjs
// 可选配置：如果你在 obsidian.config.local.json 中自定义了目录名，修改下面 3 行即可
const NOTES_DIR = "01_AI_Papers/Notes";
const DOMAINS_DIR = "01_AI_Papers/Domains";
const CONCEPTS_DIR = "01_AI_Papers/Concepts";
const SELF_PATH = dv.current()?.file?.path || "00_Dashboard/Paper_Console.md";

const ROLE_DEFS = [
  { key: "brief", label: "速览", shortcut: "1", suffix: "_Brief" },
  { key: "notes", label: "精读", shortcut: "2", suffix: "_Notes" },
  { key: "advisorQa", label: "组会", shortcut: "3", suffix: "_AdvisorQA" },
];

const STATUS_META = {
  "deep-read": { label: "精读", pillCls: "rlg-pill-deep" },
  "cited": { label: "已引", pillCls: "rlg-pill-cited" },
  "skimmed": { label: "速览", pillCls: "rlg-pill-skimmed" },
  "dropped": { label: "放弃", pillCls: "rlg-pill-dropped" },
};

const PRIORITY_META = {
  A: { label: "A 级", pillCls: "rlg-pill-prio-a" },
  B: { label: "B 级", pillCls: "rlg-pill-prio-b" },
  C: { label: "C 级", pillCls: "rlg-pill-prio-c" },
};

const KNOW_META = {
  "domain-moc": { label: "地图", group: "领域知识地图（Domains）", pillCls: "rlg-pill-domain" },
  "concept": { label: "概念", group: "悬停概念词卡（Concepts）", pillCls: "rlg-pill-concept" },
};

// Compact inline SVG icons (13px Lucide-style stroke icons)
const ICONS = {
  search: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>`,
  prev: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>`,
  next: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>`,
  back: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>`,
  pdf: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`,
  zotero: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  split: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/><line x1="12" y1="3" x2="12" y2="21"/></svg>`,
  edit: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>`,
  copy: `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`,
  map: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>`,
  link: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
  warn: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
};

function cleanLink(v) {
  if (!v) return "";
  if (typeof v === "object") {
    if (typeof v.path === "string" && v.path) return v.path.replace(/\.md$/i, "").split("/").pop().trim();
    if (typeof v.display === "string" && v.display) return v.display.trim();
  }
  const s = String(v).trim();
  const stripped = s.replace(/^\[+|\]+$/g, "");
  return stripped.split("|")[0].replace(/\.md$/i, "").split("/").pop().trim();
}

function toArr(v) {
  if (!v) return [];
  if (typeof v.array === "function") return v.array().map(cleanLink).filter(Boolean);
  if (Array.isArray(v)) return v.map(cleanLink).filter(Boolean);
  const one = cleanLink(v);
  return one ? [one] : [];
}

function toPlainArr(v) {
  if (!v) return [];
  const raw = typeof v.array === "function" ? v.array() : (Array.isArray(v) ? v : [v]);
  return raw.map(x => String(x || "").trim()).filter(Boolean);
}

function fmtYear(v) {
  if (v === null || v === undefined || v === "") return "";
  const m = String(v).match(/\d{4}/);
  return m ? m[0] : "";
}

function fmtDate(v) {
  if (!v) return "";
  if (typeof v === "object" && typeof v.toFormat === "function") return v.toFormat("yyyy-MM-dd");
  const m = String(v).match(/^\d{4}-\d{2}-\d{2}/);
  return m ? m[0] : String(v).trim();
}

function cleanDisplayTitle(t) {
  return String(t || "")
    .replace(/\s*[—–-]\s*精读与审稿审核$/u, "")
    .replace(/\s*[—–-]\s*导师关键提问与组会答辩$/u, "")
    .replace(/：论文简介与规范引用$/u, "")
    .replace(/：导师关键提问与组会备考$/u, "")
    .trim();
}

function inferRole(page) {
  const r = String(page.doc_role || "").trim().toLowerCase();
  if (r === "brief") return "brief";
  if (r === "notes") return "notes";
  if (r === "advisor-qa" || r === "advisorqa" || r === "advisor_qa") return "advisorQa";
  const name = page.file?.name || "";
  if (/_Brief$/i.test(name)) return "brief";
  if (/_Notes$/i.test(name)) return "notes";
  if (/_AdvisorQA$/i.test(name)) return "advisorQa";
  return "";
}

function inferStatus(ent) {
  const raw = String(ent.status || "").trim().toLowerCase();
  if (STATUS_META[raw]) return raw;
  if (ent.roles.notes && ent.inputScope !== "abstract-only") return "deep-read";
  return "skimmed";
}

function inferPriority(v) {
  const s = String(v || "").trim().toUpperCase();
  if (s === "A" || s === "B" || s === "C") return s;
  return "";
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function highlightText(text, query) {
  const safe = escapeHtml(text);
  if (!query) return safe;
  const escapedQ = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  try {
    return safe.replace(new RegExp(`(${escapedQ})`, "gi"), "<mark class=\"rlg-mark\">$1</mark>");
  } catch (_) {
    return safe;
  }
}

// 1. Index local PDF files in the vault for quick opening
const obsidianApp = dv.app || app;
const PDF_BY_FOLDER = new Map();
const PDF_BY_NAME = new Map();
for (const af of obsidianApp.vault.getFiles()) {
  if (af.extension && af.extension.toLowerCase() === "pdf") {
    const folder = af.parent?.path || af.path.split("/").slice(0, -1).join("/");
    if (af.path.startsWith(NOTES_DIR + "/") && !PDF_BY_FOLDER.has(folder)) {
      PDF_BY_FOLDER.set(folder, af.path);
    }
    if (!PDF_BY_NAME.has(af.name.toLowerCase())) {
      PDF_BY_NAME.set(af.name.toLowerCase(), af.path);
    }
  }
}

// 2. Group Notes/<Stem>/*.md into unified Paper Entities
const paperMap = new Map();
const notePages = dv.pages(`"${NOTES_DIR}"`).array();

for (const p of notePages) {
  const path = p.file.path;
  const folder = p.file.folder || path.split("/").slice(0, -1).join("/");
  const role = inferRole(p);
  if (!role) continue;

  const fallbackStem = String(p.paper_id || "").trim()
    || (folder !== NOTES_DIR ? folder.split("/").pop() : p.file.name.replace(/_(Brief|Notes|AdvisorQA)$/i, ""));
  const groupKey = folder !== NOTES_DIR ? folder : `${NOTES_DIR}/${fallbackStem}`;

  if (!paperMap.has(groupKey)) {
    paperMap.set(groupKey, {
      entityKind: "paper",
      id: groupKey,
      folder,
      stem: fallbackStem || p.file.name,
      title: "",
      shortTitle: "",
      rawTitle: "",
      authors: [],
      year: "",
      venue: "",
      domain: "未分类",
      citekey: "",
      readingPriority: "",
      status: "",
      inputScope: "",
      reviewerDecision: "",
      rating: 0,
      dateRead: "",
      doi: "",
      arxivId: "",
      source: "",
      codeUrl: "",
      zoteroKey: "",
      pdfKey: "",
      zoteroUri: "",
      zoteroPdfUri: "",
      zoteroCollection: "",
      roles: { brief: "", notes: "", advisorQa: "" },
      pdfPath: PDF_BY_FOLDER.get(folder) || "",
      _rank: { title: 99, status: 99 },
    });
  }

  const ent = paperMap.get(groupKey);
  ent.roles[role] = path;

  // Prefer Brief title (cleanest), fallback to cleaned Notes / AdvisorQA title
  const titlePriority = { brief: 1, notes: 2, advisorQa: 3 }[role] || 9;
  const rawT = String(p.title || "").trim();
  if (rawT && titlePriority < ent._rank.title) {
    ent._rank.title = titlePriority;
    ent.rawTitle = rawT;
    ent.title = cleanDisplayTitle(rawT);
  }
  const stTitle = String(p.short_title || "").trim();
  if (stTitle && (!ent.shortTitle || role === "brief")) ent.shortTitle = stTitle;

  const auths = toPlainArr(p.authors);
  if (auths.length && (!ent.authors.length || role === "brief")) ent.authors = auths;

  const yr = fmtYear(p.year);
  if (yr && (!ent.year || role === "brief" || role === "notes")) ent.year = yr;

  const vn = String(p.venue || "").trim();
  if (vn && (!ent.venue || role === "brief" || role === "notes")) ent.venue = vn;

  const dom = cleanLink(p.domain);
  if (dom && (ent.domain === "未分类" || role === "notes" || role === "brief")) ent.domain = dom;

  const ck = String(p.citekey || "").trim();
  if (ck && (!ent.citekey || role === "brief")) ent.citekey = ck;

  const prio = inferPriority(p.reading_priority);
  if (prio && (!ent.readingPriority || role === "notes" || role === "brief")) ent.readingPriority = prio;

  const statusRank = { notes: 1, brief: 2, advisorQa: 3 }[role] || 9;
  const st = String(p.status || "").trim().toLowerCase();
  if (STATUS_META[st] && statusRank < ent._rank.status) {
    ent._rank.status = statusRank;
    ent.status = st;
  }

  const scope = String(p.input_scope || "").trim().toLowerCase();
  if (scope && (!ent.inputScope || role === "notes" || scope === "full-text")) ent.inputScope = scope;

  const dec = String(p.reviewer_decision || "").trim();
  if (dec && (!ent.reviewerDecision || role === "notes")) ent.reviewerDecision = dec;

  const rtg = Number(p.rating || 0);
  if (rtg > 0 && (!ent.rating || role === "notes")) ent.rating = rtg;

  const dr = fmtDate(p.date_read);
  if (dr && (!ent.dateRead || dr > ent.dateRead)) ent.dateRead = dr;

  const doi = String(p.doi || "").trim();
  if (doi && !ent.doi) ent.doi = doi;
  const ax = String(p.arxiv_id || "").trim();
  if (ax && !ent.arxivId) ent.arxivId = ax;
  const src = String(p.source || "").trim();
  if (src && !ent.source) ent.source = src;
  const code = String(p.code_url || "").trim();
  if (code && !ent.codeUrl) ent.codeUrl = code;

  // Optional Zotero SSOT metadata (v1.7.0+)
  const zk = String(p.zotero_key || "").trim();
  if (zk && !ent.zoteroKey) ent.zoteroKey = zk;
  const pk = String(p.pdf_key || "").trim();
  if (pk && !ent.pdfKey) ent.pdfKey = pk;
  const zu = String(p.zotero_uri || "").trim();
  if (zu && !ent.zoteroUri) ent.zoteroUri = zu;
  const zpu = String(p.zotero_pdf_uri || "").trim();
  if (zpu && !ent.zoteroPdfUri) ent.zoteroPdfUri = zpu;
  const zc = String(p.zotero_collection || "").trim();
  if (zc && !ent.zoteroCollection) ent.zoteroCollection = zc;

  if (!ent.pdfPath && p.pdf_file) {
    const rawPdf = typeof p.pdf_file === "object" && p.pdf_file.path
      ? p.pdf_file.path
      : String(p.pdf_file || "").trim().replace(/^\[+|\]+$/g, "").split("|")[0].trim();
    if (rawPdf) {
      const dest = obsidianApp.metadataCache?.getFirstLinkpathDest?.(rawPdf, path);
      if (dest && dest.path) {
        ent.pdfPath = dest.path;
      } else {
        const fname = rawPdf.split(/[\\/]/).pop().toLowerCase();
        const hit = PDF_BY_NAME.get(fname) || PDF_BY_NAME.get(`${fname}.pdf`);
        if (hit) ent.pdfPath = hit;
      }
    }
  }
}

const PAPER_ITEMS = Array.from(paperMap.values()).map(ent => {
  if (!ent.title) ent.title = ent.shortTitle || ent.stem;
  ent.status = inferStatus(ent);
  if (!ent.zoteroUri && ent.zoteroKey) ent.zoteroUri = `zotero://select/library/items/${ent.zoteroKey}`;
  if (!ent.zoteroPdfUri && ent.pdfKey) ent.zoteroPdfUri = `zotero://open-pdf/library/items/${ent.pdfKey}`;
  return ent;
}).sort((a, b) => {
  const ya = Number(a.year || 0);
  const yb = Number(b.year || 0);
  if (yb !== ya) return yb - ya;
  if ((b.dateRead || "") !== (a.dateRead || "")) return (b.dateRead || "").localeCompare(a.dateRead || "");
  return a.title.localeCompare(b.title, "zh-CN");
});

// 3. Index Domains (MOC) and Concepts (Hover-Dictionary)
const KNOW_ITEMS = [];
for (const p of [...dv.pages(`"${DOMAINS_DIR}"`).array(), ...dv.pages(`"${CONCEPTS_DIR}"`).array()]) {
  if (p.file.name.toUpperCase().startsWith("README")) continue;
  const path = p.file.path;
  const rawType = String(p.type || "").trim().toLowerCase();
  const knowType = (path.startsWith(CONCEPTS_DIR + "/") || rawType === "concept") ? "concept" : "domain-moc";
  const domain = knowType === "domain-moc"
    ? p.file.name
    : (cleanLink(p.domain) || "通用概念");

  KNOW_ITEMS.push({
    entityKind: "knowledge",
    id: path,
    path,
    name: p.file.name,
    title: String(p.title || p.file.name).trim(),
    knowType,
    domain,
    aliases: toPlainArr(p.aliases),
    priorBackground: String(p.prior_background || "").trim(),
    dateRead: fmtDate(p.last_updated || p.created),
    roles: { notes: path },
  });
}

const KNOW_ORDER = { "domain-moc": 0, "concept": 1 };
KNOW_ITEMS.sort((a, b) => {
  const oa = KNOW_ORDER[a.knowType] ?? 9;
  const ob = KNOW_ORDER[b.knowType] ?? 9;
  if (oa !== ob) return oa - ob;
  return a.title.localeCompare(b.title, "zh-CN");
});

// 4. Lookup Indexes for In-Place Wikilink Routing
const ALL_ENTITIES = [...PAPER_ITEMS, ...KNOW_ITEMS];
const ENTITY_BY_ID = new Map(ALL_ENTITIES.map(e => [e.id, e]));
const LINK_TARGET = new Map(); // normalized key -> { entity, role }

function registerTarget(key, entity, role) {
  if (!key) return;
  const k = String(key).trim().toLowerCase();
  if (k && !LINK_TARGET.has(k)) LINK_TARGET.set(k, { entity, role });
}

for (const ent of PAPER_ITEMS) {
  for (const def of ROLE_DEFS) {
    const fp = ent.roles[def.key];
    if (!fp) continue;
    const base = fp.replace(/\.md$/i, "");
    const fname = base.split("/").pop();
    registerTarget(fp, ent, def.key);
    registerTarget(base, ent, def.key);
    registerTarget(fname, ent, def.key);
  }
  const defaultRole = ent.roles.notes ? "notes" : (ent.roles.brief ? "brief" : "advisorQa");
  registerTarget(ent.stem, ent, defaultRole);
  registerTarget(ent.title, ent, defaultRole);
  registerTarget(ent.rawTitle, ent, defaultRole);
  if (ent.citekey) registerTarget(ent.citekey, ent, defaultRole);
  if (ent.zoteroKey) registerTarget(ent.zoteroKey, ent, defaultRole);
}

for (const ent of KNOW_ITEMS) {
  const base = ent.path.replace(/\.md$/i, "");
  registerTarget(ent.path, ent, "notes");
  registerTarget(base, ent, "notes");
  registerTarget(ent.name, ent, "notes");
  registerTarget(ent.title, ent, "notes");
  for (const al of ent.aliases) registerTarget(al, ent, "notes");
}

const DOMAINS = Array.from(new Set(PAPER_ITEMS.map(x => x.domain).filter(Boolean)))
  .sort((a, b) => {
    const ca = PAPER_ITEMS.filter(x => x.domain === a).length;
    const cb = PAPER_ITEMS.filter(x => x.domain === b).length;
    return cb - ca || a.localeCompare(b, "zh-CN");
  });

const YEARS = Array.from(new Set(PAPER_ITEMS.map(x => x.year).filter(Boolean)))
  .sort((a, b) => b.localeCompare(a));

function isDeepPaper(x) {
  return Boolean(x.roles.notes) || x.status === "deep-read" || x.status === "cited";
}

function isBriefOnlyPaper(x) {
  return !x.roles.notes && x.status !== "deep-read" && x.status !== "cited" && x.status !== "dropped";
}

const COUNTS = {
  all: PAPER_ITEMS.length,
  deep: PAPER_ITEMS.filter(isDeepPaper).length,
  briefOnly: PAPER_ITEMS.filter(isBriefOnlyPaper).length,
  advisorQa: PAPER_ITEMS.filter(x => Boolean(x.roles.advisorQa)).length,
  knowledge: KNOW_ITEMS.length,
};

// 5. Persistent UI State
const STATE_KEY = "__rlgPaperConsoleState_v1";
const saved = window[STATE_KEY] || {};
const state = {
  tab: saved.tab || "全部",
  domain: saved.domain || "全部",
  priority: saved.priority || "全部",
  year: saved.year || "全部",
  query: saved.query || "",
  searchBody: Boolean(saved.searchBody),
  selectedId: saved.selectedId && ENTITY_BY_ID.has(saved.selectedId)
    ? saved.selectedId
    : (PAPER_ITEMS[0]?.id || KNOW_ITEMS[0]?.id || ""),
  role: saved.role || "notes",
  collapsed: saved.collapsed || {},
  history: Array.isArray(saved.history) ? saved.history.slice(-20) : [],
  scrollKey: saved.scrollKey || "",
  scrollTop: typeof saved.scrollTop === "number" ? saved.scrollTop : 0,
};

function saveState() {
  window[STATE_KEY] = { ...state, history: state.history.slice(-20) };
}

function firstAvailableRole(ent, preferred = "notes") {
  if (!ent) return "notes";
  if (ent.entityKind === "knowledge") return "notes";
  if (preferred && ent.roles[preferred]) return preferred;
  if (ent.roles.notes) return "notes";
  if (ent.roles.brief) return "brief";
  if (ent.roles.advisorQa) return "advisorQa";
  return "brief";
}

function activeFilePath(ent, role) {
  if (!ent) return "";
  if (ent.entityKind === "knowledge") return ent.path;
  const eff = firstAvailableRole(ent, role);
  return ent.roles[eff] || "";
}

// Cached body loader for fast rendering & optional full-text search
const bodyCache = new Map();
async function loadBody(path) {
  if (!path) return "";
  if (bodyCache.has(path)) return bodyCache.get(path);
  let raw = "";
  const af = obsidianApp.vault.getAbstractFileByPath(path);
  if (af) raw = await obsidianApp.vault.cachedRead(af);
  else raw = (await dv.io.load(path)) || "";
  const body = raw.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");
  bodyCache.set(path, body);
  return body;
}

function extractSnippet(body, query) {
  const plain = body
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/^>\s*\[![^\]]+\][^\r\n]*/gm, " ")
    .replace(/[#>*`|_\[\]]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  const idx = plain.toLowerCase().indexOf(query.toLowerCase());
  if (idx < 0) return "";
  const start = Math.max(0, idx - 24);
  const end = Math.min(plain.length, idx + query.length + 52);
  return (start > 0 ? "…" : "") + plain.slice(start, end) + (end < plain.length ? "…" : "");
}

// 6. Scoped Styles (Obsidian Native CSS Variables, Light & Dark Ready)
const root = dv.container;
root.empty();

const styleEl = root.createEl("style");
styleEl.textContent = `
.rlg-paper-console-wide {
  --file-line-width: min(1480px, 100%) !important;
}
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-content,
.markdown-source-view.rlg-paper-console-wide .cm-contentContainer {
  max-width: min(1480px, 100%) !important;
}
.rlg-wrap {
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: var(--font-ui-small, 13px);
  color: var(--text-normal);
  outline: none;
}
.rlg-topbar {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.rlg-title-group {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.rlg-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--text-normal);
}
.rlg-subtitle {
  font-size: 12.5px;
  color: var(--text-muted);
}
.rlg-kbd-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--text-faint);
}
.rlg-kbd {
  display: inline-block;
  padding: 1px 5px;
  border-radius: 4px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-secondary);
  font-family: var(--font-monospace);
  font-size: 10.5px;
  color: var(--text-muted);
  line-height: 1.4;
}
.rlg-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 11px;
  border: 1px solid var(--background-modifier-border);
  border-radius: 8px;
  background: var(--background-secondary);
}
.rlg-tabs {
  display: inline-flex;
  border: 1px solid var(--background-modifier-border);
  border-radius: 6px;
  overflow: hidden;
  background: var(--background-primary);
}
.rlg-tab {
  border: none;
  background: transparent;
  color: var(--text-muted);
  padding: 4px 10px;
  cursor: pointer;
  font-size: 12px;
  box-shadow: none;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  line-height: 1.45;
  white-space: nowrap;
}
.rlg-tab + .rlg-tab {
  border-left: 1px solid var(--background-modifier-border);
}
.rlg-tab:hover {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-tab.is-active {
  background: var(--interactive-accent);
  color: var(--text-on-accent);
  font-weight: 600;
}
.rlg-tab-cnt {
  font-size: 11px;
  opacity: 0.78;
  font-variant-numeric: tabular-nums;
}
.rlg-select {
  height: 28px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-normal);
  font-size: 12px;
  cursor: pointer;
}
.rlg-search-box {
  position: relative;
  display: inline-flex;
  align-items: center;
}
.rlg-search-ico {
  position: absolute;
  left: 8px;
  color: var(--text-faint);
  display: inline-flex;
  pointer-events: none;
}
.rlg-input {
  height: 28px;
  width: 190px;
  padding: 0 8px 0 26px;
  border-radius: 6px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-normal);
  font-size: 12px;
}
.rlg-input:focus {
  outline: none;
  border-color: var(--interactive-accent);
}
.rlg-check {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--text-muted);
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
}
.rlg-stats {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
}
.rlg-stats strong {
  color: var(--text-normal);
  font-weight: 600;
}
.rlg-main {
  display: grid;
  grid-template-columns: minmax(290px, 344px) minmax(0, 1fr);
  gap: 12px;
  align-items: start;
}
@container (max-width: 820px) {
  .rlg-main { grid-template-columns: 1fr; }
}
@media (max-width: 860px) {
  .rlg-main { grid-template-columns: 1fr; }
}
.rlg-nav {
  border: 1px solid var(--background-modifier-border);
  border-radius: 8px;
  background: var(--background-secondary);
  max-height: 78vh;
  overflow-y: auto;
  padding: 8px;
}
.rlg-domain-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 7px;
  margin-top: 2px;
  border-radius: 5px;
  font-weight: 700;
  font-size: 12.5px;
  color: var(--text-normal);
  cursor: pointer;
  user-select: none;
}
.rlg-domain-hd:hover { background: var(--background-modifier-hover); }
.rlg-cnt-chip {
  padding: 0 6px;
  border-radius: 4px;
  font-size: 10.5px;
  line-height: 1.55;
  background: var(--background-primary);
  border: 1px solid var(--background-modifier-border);
  color: var(--text-muted);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}
.rlg-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 7px 9px;
  margin: 3px 0;
  border-radius: 6px;
  cursor: pointer;
  border: 1px solid transparent;
  border-left: 3px solid transparent;
  transition: background 0.1s ease, border-color 0.1s ease;
}
.rlg-item.is-indented {
  margin-left: 8px;
}
.rlg-item:hover {
  background: var(--background-modifier-hover);
}
.rlg-item.is-selected {
  background: var(--background-primary);
  border-color: var(--background-modifier-border);
  border-left-color: var(--interactive-accent);
}
.rlg-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.rlg-item-top-l, .rlg-item-top-r {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-wrap: wrap;
}
.rlg-year {
  font-family: var(--font-monospace);
  font-size: 11px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
}
.rlg-item-title {
  font-weight: 600;
  font-size: 12.4px;
  line-height: 1.38;
  color: var(--text-normal);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.rlg-item-sub {
  font-size: 11px;
  color: var(--text-faint);
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.rlg-item-snippet {
  font-size: 11px;
  color: var(--text-muted);
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.rlg-mark {
  background: rgba(250, 204, 21, 0.35);
  color: inherit;
  padding: 0 2px;
  border-radius: 2px;
}
.theme-dark .rlg-mark {
  background: rgba(234, 179, 8, 0.28);
}
.rlg-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0 5px;
  border-radius: 4px;
  font-size: 10.5px;
  line-height: 1.55;
  font-weight: 600;
  white-space: nowrap;
}
.rlg-pill-deep { background: rgba(124, 92, 255, 0.12); color: #6d4aff; }
.rlg-pill-cited { background: rgba(22, 163, 74, 0.12); color: #15803d; }
.rlg-pill-skimmed { background: rgba(2, 132, 199, 0.12); color: #0369a1; }
.rlg-pill-dropped { background: rgba(100, 116, 139, 0.14); color: #475569; }
.rlg-pill-prio-a { background: rgba(217, 119, 6, 0.14); color: #b45309; }
.rlg-pill-prio-b { background: rgba(59, 130, 246, 0.12); color: #1d4ed8; }
.rlg-pill-prio-c { background: rgba(100, 116, 139, 0.12); color: #64748b; }
.rlg-pill-domain { background: rgba(22, 163, 74, 0.12); color: #15803d; }
.rlg-pill-concept { background: rgba(13, 148, 136, 0.12); color: #0f766e; }

.theme-dark .rlg-pill-deep { background: rgba(139, 92, 246, 0.22); color: #c4b5fd; }
.theme-dark .rlg-pill-cited { background: rgba(34, 197, 94, 0.2); color: #86efac; }
.theme-dark .rlg-pill-skimmed { background: rgba(14, 165, 233, 0.2); color: #7dd3fc; }
.theme-dark .rlg-pill-dropped { background: rgba(148, 163, 184, 0.2); color: #cbd5e1; }
.theme-dark .rlg-pill-prio-a { background: rgba(245, 158, 11, 0.22); color: #fcd34d; }
.theme-dark .rlg-pill-prio-b { background: rgba(96, 165, 250, 0.22); color: #93c5fd; }
.theme-dark .rlg-pill-prio-c { background: rgba(148, 163, 184, 0.18); color: #cbd5e1; }
.theme-dark .rlg-pill-domain { background: rgba(34, 197, 94, 0.2); color: #86efac; }
.theme-dark .rlg-pill-concept { background: rgba(20, 184, 166, 0.22); color: #5eead4; }

.rlg-res-tag {
  display: inline-block;
  padding: 0 4px;
  border-radius: 3px;
  font-size: 10px;
  line-height: 1.5;
  color: var(--text-muted);
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
}
.rlg-res-tag.is-warn {
  color: #b45309;
  border-color: rgba(217, 119, 6, 0.35);
}
.theme-dark .rlg-res-tag.is-warn {
  color: #fcd34d;
  border-color: rgba(245, 158, 11, 0.38);
}
.rlg-meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: 5px;
  font-size: 11.5px;
  line-height: 1.55;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-muted);
  white-space: nowrap;
}
.rlg-meta-chip.is-mono {
  font-family: var(--font-monospace);
  font-size: 11px;
}
.rlg-meta-chip.is-click {
  cursor: pointer;
}
.rlg-meta-chip.is-click:hover {
  background: var(--background-modifier-hover);
  color: var(--text-normal);
  border-color: var(--interactive-accent);
}
.rlg-meta-chip.is-domain {
  background: rgba(124, 92, 255, 0.08);
  border-color: rgba(124, 92, 255, 0.28);
  color: var(--text-accent);
}
.rlg-reader {
  border: 1px solid var(--background-modifier-border);
  border-radius: 8px;
  background: var(--background-primary);
  min-height: 64vh;
  max-height: 78vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}
.rlg-reader-hd {
  position: sticky;
  top: 0;
  z-index: 3;
  background: var(--background-secondary);
  border-bottom: 1px solid var(--background-modifier-border);
}
.rlg-hd-row1 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 14px;
}
.rlg-hd-meta, .rlg-hd-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}
.rlg-hd-sep {
  width: 1px;
  height: 16px;
  background: var(--background-modifier-border);
  margin: 0 2px;
}
.rlg-hd-row2 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 14px;
  border-top: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
}
.rlg-role-tabs {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 0;
}
.rlg-role-tab {
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-muted);
  padding: 3px 9px;
  border-radius: 5px;
  font-size: 12px;
  cursor: pointer;
  box-shadow: none;
  line-height: 1.45;
  position: relative;
}
.rlg-role-tab:hover:not(:disabled) {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-role-tab.is-active {
  color: var(--text-accent);
  font-weight: 600;
  background: rgba(124, 92, 255, 0.1);
  border-color: rgba(124, 92, 255, 0.28);
}
.rlg-role-tab:disabled, .rlg-role-tab.is-disabled {
  border: 1px dashed var(--background-modifier-border);
  color: var(--text-faint);
  opacity: 0.62;
  cursor: not-allowed;
  background: transparent;
}
.rlg-role-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--text-faint);
  padding: 4px 0;
}
.rlg-role-hint.is-warn {
  color: #b45309;
}
.theme-dark .rlg-role-hint.is-warn {
  color: #fcd34d;
}
.rlg-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 5px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-normal);
  font-size: 12px;
  line-height: 1.45;
  cursor: pointer;
  box-shadow: none;
  white-space: nowrap;
}
.rlg-btn:hover:not(:disabled) {
  background: var(--background-modifier-hover);
}
.rlg-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}
.rlg-btn-back {
  background: rgba(124, 92, 255, 0.1);
  border-color: rgba(124, 92, 255, 0.3);
  color: var(--text-accent);
  font-weight: 600;
}
.rlg-reader-body {
  padding: 16px 24px 32px;
  line-height: 1.68;
  overflow-x: auto;
}
.rlg-reader-body h1 {
  margin-top: 0.15em;
  font-size: 1.42em;
}
.rlg-reader-body h2 {
  margin-top: 1.15em;
  font-size: 1.14em;
  border-bottom: 1px solid var(--background-modifier-border);
  padding-bottom: 4px;
}
.rlg-reader-body table {
  max-width: 100%;
}
.rlg-reader-body img {
  max-width: 100%;
  height: auto;
  border-radius: 4px;
}
.rlg-empty {
  padding: 36px 16px;
  text-align: center;
  color: var(--text-muted);
  font-size: 12.5px;
  line-height: 1.6;
}
.rlg-flat-note {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 6px 6px;
  font-size: 11.5px;
  color: var(--text-muted);
}
`;

// 7. Build DOM Skeleton
const wrap = root.createDiv({ cls: "rlg-wrap" });
wrap.tabIndex = 0;

const topbar = wrap.createDiv({ cls: "rlg-topbar" });
const titleGroup = topbar.createDiv({ cls: "rlg-title-group" });
titleGroup.createEl("h1", { text: "论文控制台", cls: "rlg-title" });
titleGroup.createSpan({ text: "单篇三文档 · 页内原地切换", cls: "rlg-subtitle" });

const kbdHint = topbar.createDiv({ cls: "rlg-kbd-hint" });
kbdHint.innerHTML = `<span class="rlg-kbd">↑</span><span class="rlg-kbd">↓</span> 切篇 &nbsp; <span class="rlg-kbd">Alt</span>+<span class="rlg-kbd">1-3</span> 切视角`;

// Filter Bar
const bar = wrap.createDiv({ cls: "rlg-bar" });
const tabBox = bar.createDiv({ cls: "rlg-tabs" });
const TAB_SPEC = [
  { key: "全部", label: "全部", count: COUNTS.all },
  { key: "已精读", label: "已精读", count: COUNTS.deep },
  { key: "仅速览", label: "仅速览", count: COUNTS.briefOnly },
  { key: "含组会", label: "含组会", count: COUNTS.advisorQa },
  { key: "领域与概念", label: "领域与概念", count: COUNTS.knowledge },
];
const tabButtons = {};
for (const spec of TAB_SPEC) {
  const btn = tabBox.createEl("button", { cls: "rlg-tab" });
  btn.createSpan({ text: spec.label });
  btn.createSpan({ text: String(spec.count), cls: "rlg-tab-cnt" });
  btn.addEventListener("click", () => {
    state.tab = spec.key;
    saveState();
    refresh();
  });
  tabButtons[spec.key] = btn;
}

const domainSel = bar.createEl("select", { cls: "rlg-select" });
domainSel.createEl("option", { value: "全部", text: "全部方向" });
for (const d of DOMAINS) domainSel.createEl("option", { value: d, text: d });
domainSel.value = DOMAINS.includes(state.domain) ? state.domain : "全部";
domainSel.addEventListener("change", () => {
  state.domain = domainSel.value;
  saveState();
  refresh();
});

const prioSel = bar.createEl("select", { cls: "rlg-select" });
prioSel.createEl("option", { value: "全部", text: "全部优先级" });
prioSel.createEl("option", { value: "A", text: "A 级核心" });
prioSel.createEl("option", { value: "B", text: "B 级参考" });
prioSel.createEl("option", { value: "C", text: "C 级了解" });
prioSel.createEl("option", { value: "NONE", text: "未评级" });
prioSel.value = ["全部", "A", "B", "C", "NONE"].includes(state.priority) ? state.priority : "全部";
prioSel.addEventListener("change", () => {
  state.priority = prioSel.value;
  saveState();
  refresh();
});

const yearSel = bar.createEl("select", { cls: "rlg-select" });
yearSel.createEl("option", { value: "全部", text: "全部年份" });
for (const y of YEARS) yearSel.createEl("option", { value: y, text: `${y} 年` });
yearSel.value = YEARS.includes(state.year) ? state.year : "全部";
yearSel.addEventListener("change", () => {
  state.year = yearSel.value;
  saveState();
  refresh();
});

const searchBox = bar.createDiv({ cls: "rlg-search-box" });
const searchIco = searchBox.createSpan({ cls: "rlg-search-ico" });
searchIco.innerHTML = ICONS.search;
const searchInput = searchBox.createEl("input", {
  cls: "rlg-input",
  type: "search",
  placeholder: "搜标题 / 引用键 / Key…",
  value: state.query,
});
let searchTimer = null;
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.query = searchInput.value.trim();
    saveState();
    refresh();
  }, 150);
});

const bodyLbl = bar.createEl("label", { cls: "rlg-check" });
const bodyChk = bodyLbl.createEl("input", { type: "checkbox" });
bodyChk.checked = state.searchBody;
bodyLbl.appendText("搜正文");
bodyChk.addEventListener("change", () => {
  state.searchBody = bodyChk.checked;
  saveState();
  refresh();
});

const resetBtn = bar.createEl("button", { text: "重置", cls: "rlg-btn" });
resetBtn.style.display = "none";
resetBtn.addEventListener("click", () => {
  state.tab = "全部";
  state.domain = "全部";
  state.priority = "全部";
  state.year = "全部";
  state.query = "";
  domainSel.value = "全部";
  prioSel.value = "全部";
  yearSel.value = "全部";
  searchInput.value = "";
  saveState();
  refresh();
});

const statsBox = bar.createDiv({ cls: "rlg-stats" });

// Main 2-column grid
const main = wrap.createDiv({ cls: "rlg-main" });
const navEl = main.createDiv({ cls: "rlg-nav" });
const readerEl = main.createDiv({ cls: "rlg-reader" });
const readerHd = readerEl.createDiv({ cls: "rlg-reader-hd" });
const readerBody = readerEl.createDiv({ cls: "rlg-reader-body" });

readerEl.addEventListener("scroll", () => {
  const ent = ENTITY_BY_ID.get(state.selectedId);
  const fpath = activeFilePath(ent, state.role);
  if (fpath) {
    state.scrollKey = fpath;
    state.scrollTop = readerEl.scrollTop;
    saveState();
  }
});

let currentList = [];
let snippetById = new Map();
let refreshSeq = 0;
let renderSeq = 0;
let readerComp = null;

function expandAncestors(ent) {
  if (!ent || ent.entityKind !== "paper") return false;
  const dKey = `D:${ent.domain}`;
  if (state.collapsed[dKey]) {
    state.collapsed[dKey] = false;
    return true;
  }
  return false;
}

function paperRoleBadges(ent) {
  const out = [];
  if (ent.inputScope === "abstract-only") {
    out.push({ text: "仅摘要", warn: true });
  }
  for (const def of ROLE_DEFS) {
    if (ent.roles[def.key]) out.push({ text: def.label, warn: false });
  }
  return out;
}

function makeItemCard(ent, indented = false) {
  const card = document.createElement("div");
  card.className = `rlg-item${indented ? " is-indented" : ""}${ent.id === state.selectedId ? " is-selected" : ""}`;
  card.dataset.id = ent.id;

  const top = card.createDiv({ cls: "rlg-item-top" });
  const topL = top.createDiv({ cls: "rlg-item-top-l" });
  const topR = top.createDiv({ cls: "rlg-item-top-r" });

  if (ent.entityKind === "paper") {
    const sm = STATUS_META[ent.status] || STATUS_META["skimmed"];
    if (ent.year) topL.createSpan({ text: ent.year, cls: "rlg-year" });
    topL.createSpan({ text: sm.label, cls: `rlg-pill ${sm.pillCls}` });
    if (ent.readingPriority && PRIORITY_META[ent.readingPriority]) {
      const pm = PRIORITY_META[ent.readingPriority];
      topL.createSpan({ text: pm.label, cls: `rlg-pill ${pm.pillCls}` });
    }
    for (const b of paperRoleBadges(ent)) {
      topR.createSpan({ text: b.text, cls: `rlg-res-tag${b.warn ? " is-warn" : ""}` });
    }

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    const subParts = [];
    if (ent.venue) subParts.push(ent.venue);
    if (ent.citekey) subParts.push(ent.citekey);
    if (ent.zoteroKey) subParts.push(ent.zoteroKey);
    if (!indented && ent.domain) subParts.push(ent.domain);
    const subDiv = card.createDiv({ cls: "rlg-item-sub" });
    subDiv.innerHTML = highlightText(subParts.join(" · ") || ent.stem, state.query);
  } else {
    const km = KNOW_META[ent.knowType] || KNOW_META["domain-moc"];
    topL.createSpan({ text: km.label, cls: `rlg-pill ${km.pillCls}` });
    topR.createSpan({ text: ent.knowType === "domain-moc" ? "MOC" : "词卡", cls: "rlg-res-tag" });

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    let subText = ent.domain;
    if (ent.knowType === "domain-moc") {
      const total = PAPER_ITEMS.filter(x => x.domain === ent.domain).length;
      const deep = PAPER_ITEMS.filter(x => x.domain === ent.domain && isDeepPaper(x)).length;
      subText = `共 ${total} 篇 · 已精读 ${deep}`;
    } else if (ent.aliases.length) {
      subText = ent.aliases.slice(0, 3).join(" · ");
    }
    const subDiv = card.createDiv({ cls: "rlg-item-sub" });
    subDiv.innerHTML = highlightText(subText, state.query);
  }

  const snip = snippetById.get(ent.id);
  if (snip && state.query) {
    const snDiv = card.createDiv({ cls: "rlg-item-snippet" });
    snDiv.innerHTML = `正文命中：${highlightText(snip, state.query)}`;
  }

  card.addEventListener("click", () => {
    selectEntity(ent.id, state.role, false, true);
  });
  return card;
}

async function computeFiltered() {
  snippetById = new Map();
  const q = state.query.toLowerCase();

  if (state.tab === "领域与概念") {
    const out = [];
    for (const item of KNOW_ITEMS) {
      if (state.domain !== "全部" && item.domain !== state.domain) continue;
      if (q) {
        const hay = `${item.title} ${item.name} ${item.domain} ${item.aliases.join(" ")} ${item.priorBackground}`.toLowerCase();
        if (!hay.includes(q)) {
          if (!state.searchBody) continue;
          const body = await loadBody(item.path);
          if (!body.toLowerCase().includes(q)) continue;
          snippetById.set(item.id, extractSnippet(body, state.query));
        }
      }
      out.push(item);
    }
    return out;
  }

  const out = [];
  for (const item of PAPER_ITEMS) {
    if (state.tab === "已精读" && !isDeepPaper(item)) continue;
    if (state.tab === "仅速览" && !isBriefOnlyPaper(item)) continue;
    if (state.tab === "含组会" && !item.roles.advisorQa) continue;
    if (state.domain !== "全部" && item.domain !== state.domain) continue;
    if (state.priority !== "全部") {
      if (state.priority === "NONE" && item.readingPriority) continue;
      if (state.priority !== "NONE" && item.readingPriority !== state.priority) continue;
    }
    if (state.year !== "全部" && item.year !== state.year) continue;

    if (q) {
      const hay = [
        item.title,
        item.shortTitle,
        item.rawTitle,
        item.stem,
        item.authors.join(" "),
        item.venue,
        item.year,
        item.domain,
        item.citekey,
        item.zoteroKey,
        item.doi,
        item.arxivId,
        item.reviewerDecision,
      ].join(" ").toLowerCase();
      if (!hay.includes(q)) {
        if (!state.searchBody) continue;
        let hitBody = "";
        for (const rKey of ["notes", "brief", "advisorQa"]) {
          const fp = item.roles[rKey];
          if (!fp) continue;
          const b = await loadBody(fp);
          if (b.toLowerCase().includes(q)) {
            hitBody = b;
            break;
          }
        }
        if (!hitBody) continue;
        snippetById.set(item.id, extractSnippet(hitBody, state.query));
      }
    }
    out.push(item);
  }
  return out;
}

function renderNav(list) {
  navEl.empty();
  if (!list.length) {
    const emptyMsg = ALL_ENTITIES.length === 0
      ? `当前 ${NOTES_DIR}/ 暂无笔记，先用 research-lets-go 速览或精读第一篇论文即可自动汇总到这里。`
      : "没有符合当前筛选条件的文献";
    navEl.createDiv({ text: emptyMsg, cls: "rlg-empty" });
    return [];
  }

  // Knowledge tab: grouped by Domains / Concepts (flat when searching or filtering domain)
  if (state.tab === "领域与概念") {
    if (state.query || state.domain !== "全部") {
      const note = navEl.createDiv({ cls: "rlg-flat-note" });
      note.createSpan({ text: `命中 ${list.length} 项` });
      for (const item of list) navEl.appendChild(makeItemCard(item, false));
      return list.slice();
    }
    const visual = [];
    for (const kt of ["domain-moc", "concept"]) {
      const grp = list.filter(x => x.knowType === kt);
      if (!grp.length) continue;
      const km = KNOW_META[kt];
      const cKey = `K:${kt}`;
      const collapsed = Boolean(state.collapsed[cKey]);
      const hd = navEl.createDiv({ cls: "rlg-domain-hd" });
      hd.createSpan({ text: `${collapsed ? "▸" : "▾"} ${km.group}` });
      hd.createSpan({ text: String(grp.length), cls: "rlg-cnt-chip" });
      hd.addEventListener("click", () => {
        state.collapsed[cKey] = !collapsed;
        saveState();
        currentList = renderNav(list);
      });
      for (const item of grp) {
        visual.push(item);
        if (!collapsed) navEl.appendChild(makeItemCard(item, false));
      }
    }
    return visual;
  }

  // Flat highlighted list whenever any tab/dropdown filter or search query is active
  const useTree = state.tab === "全部"
    && state.domain === "全部"
    && state.priority === "全部"
    && state.year === "全部"
    && !state.query;
  if (!useTree) {
    const note = navEl.createDiv({ cls: "rlg-flat-note" });
    note.createSpan({ text: `筛选命中 ${list.length} 篇` });
    for (const item of list) navEl.appendChild(makeItemCard(item, false));
    return list.slice();
  }

  // Default browse mode: collapsible Domain -> Papers tree
  const domainBuckets = new Map();
  for (const item of list) {
    const d = item.domain || "未分类";
    if (!domainBuckets.has(d)) domainBuckets.set(d, []);
    domainBuckets.get(d).push(item);
  }

  const visual = [];
  const sortedDomains = Array.from(domainBuckets.keys()).sort((a, b) => {
    const diff = domainBuckets.get(b).length - domainBuckets.get(a).length;
    return diff || a.localeCompare(b, "zh-CN");
  });

  for (const dom of sortedDomains) {
    const arr = domainBuckets.get(dom);
    const dKey = `D:${dom}`;
    const dCollapsed = Boolean(state.collapsed[dKey]);

    const dHd = navEl.createDiv({ cls: "rlg-domain-hd" });
    dHd.createSpan({ text: `${dCollapsed ? "▸" : "▾"} ${dom}` });
    dHd.createSpan({ text: String(arr.length), cls: "rlg-cnt-chip" });
    dHd.addEventListener("click", () => {
      state.collapsed[dKey] = !dCollapsed;
      saveState();
      currentList = renderNav(list);
    });

    for (const item of arr) {
      visual.push(item);
      if (!dCollapsed) navEl.appendChild(makeItemCard(item, true));
    }
  }
  return visual;
}

function getObsidianModule() {
  try { if (typeof obsidian !== "undefined" && obsidian?.MarkdownRenderer) return obsidian; } catch (_) {}
  try { if (typeof require === "function") { const m = require("obsidian"); if (m?.MarkdownRenderer) return m; } } catch (_) {}
  try { if (typeof window !== "undefined" && typeof window.require === "function") { const m = window.require("obsidian"); if (m?.MarkdownRenderer) return m; } } catch (_) {}
  return null;
}

async function renderReader(preserveScroll = false) {
  const seq = ++renderSeq;
  readerHd.empty();
  readerBody.empty();
  if (readerComp) {
    try { dv.component?.removeChild?.(readerComp); } catch (_) {}
    try { readerComp.unload?.(); } catch (_) {}
    readerComp = null;
  }

  let idx = currentList.findIndex(x => x.id === state.selectedId);
  const ent = idx >= 0 ? currentList[idx] : (ENTITY_BY_ID.get(state.selectedId) || currentList[0]);
  if (!ent) {
    readerBody.createDiv({ text: "请在左侧选择一篇文献或领域地图", cls: "rlg-empty" });
    return;
  }
  if (idx < 0) idx = currentList.findIndex(x => x.id === ent.id);

  const effRole = firstAvailableRole(ent, state.role);
  const fpath = activeFilePath(ent, effRole);
  const sameScroll = preserveScroll && state.scrollKey === fpath;
  state.selectedId = ent.id;
  if (ent.entityKind === "paper") state.role = effRole;
  if (!sameScroll) {
    state.scrollKey = fpath;
    state.scrollTop = 0;
  }
  saveState();

  // Sticky Header Row 1: Meta + Global Actions
  const row1 = readerHd.createDiv({ cls: "rlg-hd-row1" });
  const meta = row1.createDiv({ cls: "rlg-hd-meta" });

  if (state.history.length > 0) {
    const prevRec = state.history[state.history.length - 1];
    const prevEnt = ENTITY_BY_ID.get(prevRec.id);
    const shortName = prevEnt ? prevEnt.title.slice(0, 12) + (prevEnt.title.length > 12 ? "…" : "") : "上一篇";
    const backBtn = meta.createEl("button", { cls: "rlg-btn rlg-btn-back" });
    backBtn.innerHTML = `${ICONS.back}<span>返回 ${escapeHtml(shortName)}</span>`;
    backBtn.title = "返回上一篇阅读位置";
    backBtn.addEventListener("click", () => popHistory());
  }

  if (ent.entityKind === "paper") {
    const sm = STATUS_META[ent.status] || STATUS_META["skimmed"];
    meta.createSpan({ text: sm.label, cls: `rlg-pill ${sm.pillCls}` });
    if (ent.readingPriority && PRIORITY_META[ent.readingPriority]) {
      const pm = PRIORITY_META[ent.readingPriority];
      meta.createSpan({ text: pm.label, cls: `rlg-pill ${pm.pillCls}` });
    }
    if (ent.year) meta.createSpan({ text: ent.year, cls: "rlg-meta-chip is-mono" });
    if (ent.venue) meta.createSpan({ text: ent.venue, cls: "rlg-meta-chip" });

    const domChip = meta.createSpan({ cls: "rlg-meta-chip is-domain is-click" });
    domChip.innerHTML = `${ICONS.map}<span>${escapeHtml(ent.domain)}</span>`;
    domChip.title = "页内打开所属领域地图";
    domChip.addEventListener("click", () => {
      const hit = LINK_TARGET.get(ent.domain.toLowerCase());
      if (hit) navigateToTarget(hit.entity, hit.role);
    });

    if (ent.citekey) {
      const ckChip = meta.createSpan({ cls: "rlg-meta-chip is-mono is-click" });
      ckChip.innerHTML = `<span>@${escapeHtml(ent.citekey)}</span>${ICONS.copy}`;
      ckChip.title = "点击复制行内引用键 [@citekey]";
      ckChip.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(`[@${ent.citekey}]`);
          ckChip.innerHTML = `<span>已复制</span>`;
          setTimeout(() => {
            ckChip.innerHTML = `<span>@${escapeHtml(ent.citekey)}</span>${ICONS.copy}`;
          }, 1100);
        } catch (_) {}
      });
    }

    if (ent.zoteroKey) {
      const keyChip = meta.createSpan({ cls: "rlg-meta-chip is-mono is-click" });
      keyChip.innerHTML = `<span>${escapeHtml(ent.zoteroKey)}</span>${ICONS.copy}`;
      keyChip.title = "点击复制 Zotero 8 位 Key";
      keyChip.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(ent.zoteroKey);
          keyChip.innerHTML = `<span>已复制</span>`;
          setTimeout(() => {
            keyChip.innerHTML = `<span>${escapeHtml(ent.zoteroKey)}</span>${ICONS.copy}`;
          }, 1100);
        } catch (_) {}
      });
    }
  } else {
    const km = KNOW_META[ent.knowType] || KNOW_META["domain-moc"];
    meta.createSpan({ text: km.label, cls: `rlg-pill ${km.pillCls}` });
    if (ent.domain) meta.createSpan({ text: ent.domain, cls: "rlg-meta-chip is-domain" });
    if (ent.priorBackground) meta.createSpan({ text: ent.priorBackground, cls: "rlg-meta-chip" });
  }

  const actions = row1.createDiv({ cls: "rlg-hd-actions" });
  const prevBtn = actions.createEl("button", { cls: "rlg-btn" });
  prevBtn.innerHTML = ICONS.prev;
  prevBtn.title = "上一篇 (↑)";
  prevBtn.disabled = idx <= 0;
  prevBtn.addEventListener("click", () => {
    if (idx > 0) selectEntity(currentList[idx - 1].id, state.role, true, false);
  });

  const nextBtn = actions.createEl("button", { cls: "rlg-btn" });
  nextBtn.innerHTML = ICONS.next;
  nextBtn.title = "下一篇 (↓)";
  nextBtn.disabled = idx < 0 || idx >= currentList.length - 1;
  nextBtn.addEventListener("click", () => {
    if (idx >= 0 && idx < currentList.length - 1) selectEntity(currentList[idx + 1].id, state.role, true, false);
  });

  if (ent.entityKind === "paper") {
    actions.createSpan({ cls: "rlg-hd-sep" });

    const pdfBtn = actions.createEl("button", { cls: "rlg-btn" });
    pdfBtn.innerHTML = `${ICONS.pdf}<span>PDF</span>`;
    pdfBtn.disabled = !ent.pdfPath && !ent.zoteroPdfUri;
    pdfBtn.title = ent.pdfPath
      ? "新标签打开本地 PDF"
      : (ent.zoteroPdfUri ? "在 Zotero 中打开 PDF" : "未关联本地或 Zotero PDF");
    pdfBtn.addEventListener("click", () => {
      if (ent.pdfPath) obsidianApp.workspace.openLinkText(ent.pdfPath, SELF_PATH, true);
      else if (ent.zoteroPdfUri) window.open(ent.zoteroPdfUri);
    });

    const zotBtn = actions.createEl("button", { cls: "rlg-btn" });
    zotBtn.innerHTML = `${ICONS.zotero}<span>Zotero</span>`;
    zotBtn.disabled = !ent.zoteroUri;
    zotBtn.title = ent.zoteroUri ? "在 Zotero 中定位该条目" : "未绑定 Zotero 条目";
    zotBtn.addEventListener("click", () => {
      if (ent.zoteroUri) window.open(ent.zoteroUri);
    });
  }

  actions.createSpan({ cls: "rlg-hd-sep" });

  const splitBtn = actions.createEl("button", { cls: "rlg-btn" });
  splitBtn.innerHTML = `${ICONS.split}<span>分屏</span>`;
  splitBtn.title = "在右侧分屏打开当前文件";
  splitBtn.disabled = !fpath;
  splitBtn.addEventListener("click", () => {
    if (fpath) obsidianApp.workspace.openLinkText(fpath, SELF_PATH, "split");
  });

  const editBtn = actions.createEl("button", { cls: "rlg-btn" });
  editBtn.innerHTML = `${ICONS.edit}<span>编辑</span>`;
  editBtn.title = "新标签打开原文件进行编辑";
  editBtn.disabled = !fpath;
  editBtn.addEventListener("click", () => {
    if (fpath) obsidianApp.workspace.openLinkText(fpath, SELF_PATH, true);
  });

  // Sticky Header Row 2: 3-Slot Role Switcher (Brief / Notes / AdvisorQA; dashed when absent)
  const row2 = readerHd.createDiv({ cls: "rlg-hd-row2" });
  const roleBox = row2.createDiv({ cls: "rlg-role-tabs" });

  if (ent.entityKind === "paper") {
    for (const def of ROLE_DEFS) {
      const exists = Boolean(ent.roles[def.key]);
      const btn = roleBox.createEl("button", {
        text: def.label,
        cls: `rlg-role-tab${effRole === def.key ? " is-active" : ""}${!exists ? " is-disabled" : ""}`,
      });
      btn.disabled = !exists;
      btn.title = exists ? `切换至${def.label} (Alt+${def.shortcut})` : `暂无${def.label}文件（${def.suffix}.md）`;
      if (exists) {
        btn.addEventListener("click", () => {
          if (state.role !== def.key) {
            state.role = def.key;
            saveState();
            renderReader(false);
          }
        });
      }
    }

    const hintEl = row2.createDiv({ cls: "rlg-role-hint" });
    if (ent.inputScope === "abstract-only") {
      hintEl.classList.add("is-warn");
      hintEl.innerHTML = `${ICONS.warn}<span>仅摘要输入 · 审稿打分暂缓</span>`;
    } else if (effRole === "notes" && ent.reviewerDecision) {
      hintEl.innerHTML = `${ICONS.link}<span>模拟审稿：${escapeHtml(ent.reviewerDecision)}</span>`;
    } else {
      hintEl.innerHTML = `${ICONS.link}<span>点双链页内切换 · Ctrl+点击新开</span>`;
    }
  } else {
    for (const kSpec of [
      { kt: "domain-moc", label: "领域地图" },
      { kt: "concept", label: "概念词卡" },
    ]) {
      const firstOfKind = KNOW_ITEMS.find(x => x.knowType === kSpec.kt && x.domain === ent.domain)
        || KNOW_ITEMS.find(x => x.knowType === kSpec.kt);
      const isCur = ent.knowType === kSpec.kt;
      const btn = roleBox.createEl("button", {
        text: kSpec.label,
        cls: `rlg-role-tab${isCur ? " is-active" : ""}${!firstOfKind ? " is-disabled" : ""}`,
      });
      btn.disabled = !firstOfKind;
      if (firstOfKind && !isCur) {
        btn.addEventListener("click", () => navigateToTarget(firstOfKind, "notes"));
      }
    }
    const hintEl = row2.createDiv({ cls: "rlg-role-hint" });
    hintEl.innerHTML = `${ICONS.link}<span>表格内论文双链点选即页内打开</span>`;
  }

  // Render Markdown Body
  const body = await loadBody(fpath);
  if (seq !== renderSeq) return;

  const obs = getObsidianModule();
  let comp = dv.component;
  if (typeof obs?.Component === "function") {
    readerComp = new obs.Component();
    dv.component?.addChild?.(readerComp);
    comp = readerComp;
  }

  if (obs?.MarkdownRenderer?.render) {
    await obs.MarkdownRenderer.render(obsidianApp, body, readerBody, fpath, comp);
  } else if (obs?.MarkdownRenderer?.renderMarkdown) {
    await obs.MarkdownRenderer.renderMarkdown(body, readerBody, fpath, comp);
  } else {
    dv.el("div", body, { container: readerBody });
  }
  if (seq !== renderSeq) return;

  // Smart In-Place Wikilink Routing
  readerBody.querySelectorAll("a.internal-link").forEach(a => {
    a.addEventListener("click", (e) => {
      const href = (a.getAttribute("data-href") || a.getAttribute("href") || "").trim();
      if (!href) return;
      e.preventDefault();
      e.stopPropagation();

      if (e.ctrlKey || e.metaKey) {
        obsidianApp.workspace.openLinkText(href, fpath, true);
        return;
      }

      const clean = href.split("#")[0].trim();
      if (/\.pdf$/i.test(clean)) {
        obsidianApp.workspace.openLinkText(href, fpath, true);
        return;
      }

      const noExt = clean.replace(/\.md$/i, "");
      const hit = LINK_TARGET.get(clean.toLowerCase())
        || LINK_TARGET.get(noExt.toLowerCase())
        || LINK_TARGET.get(noExt.split("/").pop().toLowerCase());

      if (hit) {
        if (hit.entity.id === ent.id) {
          if (hit.entity.entityKind === "paper" && hit.entity.roles[hit.role]) {
            state.role = hit.role;
            saveState();
            renderReader(false);
          }
          return;
        }
        navigateToTarget(hit.entity, hit.role);
      } else {
        obsidianApp.workspace.openLinkText(href, fpath, true);
      }
    });
  });

  readerEl.scrollTop = sameScroll ? state.scrollTop : 0;
}

function resetFiltersForNavigation(targetEnt) {
  state.tab = targetEnt.entityKind === "knowledge" ? "领域与概念" : "全部";
  state.domain = "全部";
  state.priority = "全部";
  state.year = "全部";
  state.query = "";
  domainSel.value = "全部";
  prioSel.value = "全部";
  yearSel.value = "全部";
  searchInput.value = "";
}

function navigateToTarget(targetEnt, targetRole) {
  if (!targetEnt) return;
  if (state.selectedId && state.selectedId !== targetEnt.id) {
    state.history.push({ id: state.selectedId, role: state.role, tab: state.tab });
    if (state.history.length > 20) state.history.shift();
  }
  state.selectedId = targetEnt.id;
  if (targetEnt.entityKind === "paper") {
    state.role = firstAvailableRole(targetEnt, targetRole || "notes");
  }

  const needTabSwitch = (targetEnt.entityKind === "knowledge" && state.tab !== "领域与概念")
    || (targetEnt.entityKind === "paper" && state.tab === "领域与概念");

  if (needTabSwitch || !currentList.some(x => x.id === targetEnt.id)) {
    resetFiltersForNavigation(targetEnt);
    expandAncestors(targetEnt);
    saveState();
    refresh();
    return;
  }

  selectEntity(targetEnt.id, state.role, true, false);
}

function popHistory() {
  if (!state.history.length) return;
  const rec = state.history.pop();
  const prevEnt = ENTITY_BY_ID.get(rec.id);
  if (!prevEnt) {
    saveState();
    renderReader(false);
    return;
  }
  state.selectedId = prevEnt.id;
  if (prevEnt.entityKind === "paper") state.role = firstAvailableRole(prevEnt, rec.role || "notes");
  if (rec.tab && rec.tab !== state.tab) {
    state.tab = rec.tab;
    expandAncestors(prevEnt);
    saveState();
    refresh();
    return;
  }
  if (!currentList.some(x => x.id === prevEnt.id)) {
    resetFiltersForNavigation(prevEnt);
    expandAncestors(prevEnt);
    saveState();
    refresh();
    return;
  }
  selectEntity(prevEnt.id, state.role, true, false);
}

function selectEntity(id, preferredRole = "notes", ensureExpanded = false, clearHistory = false) {
  if (clearHistory) state.history = [];
  state.selectedId = id;
  const ent = ENTITY_BY_ID.get(id);
  if (ent && ent.entityKind === "paper") {
    state.role = firstAvailableRole(ent, preferredRole);
  }
  let needRedraw = false;
  if (ensureExpanded && ent) {
    needRedraw = expandAncestors(ent);
  }
  saveState();
  if (needRedraw) {
    currentList = renderNav(currentList);
  } else {
    navEl.querySelectorAll(".rlg-item").forEach(el => {
      el.classList.toggle("is-selected", el.dataset.id === id);
    });
  }
  const activeEl = navEl.querySelector(".rlg-item.is-selected");
  if (activeEl && typeof activeEl.scrollIntoView === "function") {
    activeEl.scrollIntoView({ block: "nearest" });
  }
  renderReader(false);
}

async function refresh(preserveScroll = false) {
  const myRefresh = ++refreshSeq;
  for (const [k, btn] of Object.entries(tabButtons)) {
    btn.classList.toggle("is-active", state.tab === k);
  }

  const isKnowledgeTab = state.tab === "领域与概念";
  prioSel.style.display = isKnowledgeTab ? "none" : "";
  yearSel.style.display = isKnowledgeTab ? "none" : "";

  const hasFilter = state.tab !== "全部"
    || state.domain !== "全部"
    || state.priority !== "全部"
    || state.year !== "全部"
    || Boolean(state.query);
  resetBtn.style.display = hasFilter ? "" : "none";

  const filtered = await computeFiltered();
  if (myRefresh !== refreshSeq) return;

  statsBox.empty();
  if (isKnowledgeTab) {
    const m = KNOW_ITEMS.filter(x => x.knowType === "domain-moc").length;
    const c = KNOW_ITEMS.filter(x => x.knowType === "concept").length;
    statsBox.innerHTML = `地图 <strong>${m}</strong> · 概念词卡 <strong>${c}</strong>`;
  } else {
    let html = `<strong>${COUNTS.all}</strong> 篇 · 精读 <strong>${COUNTS.deep}</strong> · 速览 <strong>${COUNTS.briefOnly}</strong> · 组会 <strong>${COUNTS.advisorQa}</strong>`;
    if (filtered.length !== COUNTS.all) {
      html += ` ｜ 当前 <strong>${filtered.length}</strong>`;
    }
    statsBox.innerHTML = html;
  }

  currentList = renderNav(filtered);
  if (currentList.length && !currentList.some(x => x.id === state.selectedId)) {
    state.selectedId = currentList[0].id;
    if (expandAncestors(currentList[0])) {
      currentList = renderNav(filtered);
    } else {
      navEl.querySelectorAll(".rlg-item").forEach(el => {
        el.classList.toggle("is-selected", el.dataset.id === state.selectedId);
      });
    }
  }
  await renderReader(preserveScroll);
}

// Keyboard navigation: Up/Down switch paper, Alt+1..3 switch role tab
wrap.addEventListener("keydown", (e) => {
  if (e.target === searchInput) return;
  if (e.altKey && !e.ctrlKey && !e.metaKey && /^[1-3]$/.test(e.key)) {
    const def = ROLE_DEFS[Number(e.key) - 1];
    const ent = ENTITY_BY_ID.get(state.selectedId);
    if (def && ent && ent.entityKind === "paper" && ent.roles[def.key]) {
      e.preventDefault();
      state.role = def.key;
      saveState();
      renderReader(false);
    }
    return;
  }
  if (!currentList.length) return;
  const idx = currentList.findIndex(x => x.id === state.selectedId);
  if (e.key === "ArrowDown" && idx < currentList.length - 1) {
    e.preventDefault();
    selectEntity(currentList[idx + 1].id, state.role, true, false);
  } else if (e.key === "ArrowUp" && idx > 0) {
    e.preventDefault();
    selectEntity(currentList[idx - 1].id, state.role, true, false);
  }
});

await refresh(true);
```
