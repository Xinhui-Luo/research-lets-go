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
// 可选配置：如果你在 obsidian.config.local.json 中自定义了目录名，修改下面配置即可
const NOTES_DIR = "01_AI_Papers/Notes";
const DOMAINS_DIR = "01_AI_Papers/Domains";
const CONCEPTS_DIR = "01_AI_Papers/Concepts";
const EXTRA_KNOW_DIRS = []; // 可选扩展知识目录，例如 ["01_AI_Papers/Methods"]
const LAYOUT_MODE = "auto"; // "auto" | "dual" | "flat"（auto 按双维目录/material_type/MinerU 文件自动识别）
const SELF_PATH = dv.current()?.file?.path || "00_Dashboard/Paper_Console.md";

const ALL_ROLE_DEFS = [
  { key: "brief", label: "速览", shortcut: "1", suffix: "_Brief" },
  { key: "notes", label: "精读", shortcut: "2", suffix: "_Notes" },
  { key: "advisorQa", label: "组会", shortcut: "3", suffix: "_AdvisorQA" },
  { key: "fulltext", label: "原文", shortcut: "4", suffix: "_Fulltext" },
  { key: "translation", label: "译文", shortcut: "5", suffix: "_Translation" },
];
const FLAT_ROLE_DEFS = ALL_ROLE_DEFS.slice(0, 3);

const META_RANK = { notes: 1, brief: 2, advisorQa: 3, fulltext: 4, translation: 5 };
const BIB_RANK = { brief: 1, notes: 2, advisorQa: 3, fulltext: 4, translation: 5 };

const MATERIAL_FOLDER_MAP = {
  "学术论文": "academic-paper",
  "待全文": "pending-fulltext",
  "工程文档": "engineering-doc",
};

const MATERIAL_META = {
  "academic-paper": { label: "学术论文", pillCls: "rlg-pill-paper" },
  "pending-fulltext": { label: "待全文", pillCls: "rlg-pill-pending" },
  "engineering-doc": { label: "工程文档", pillCls: "rlg-pill-eng" },
};

const STATUS_META = {
  "deep-read": { label: "精读", pillCls: "rlg-pill-deep" },
  "cited": { label: "已引", pillCls: "rlg-pill-cited" },
  "skimmed": { label: "速览", pillCls: "rlg-pill-skimmed" },
  "dropped": { label: "放弃", pillCls: "rlg-pill-dropped" },
};

const PRIORITY_META = {
  A: { label: "A 级", pillCls: "rlg-pill-prio-a", order: 1 },
  B: { label: "B 级", pillCls: "rlg-pill-prio-b", order: 2 },
  C: { label: "C 级", pillCls: "rlg-pill-prio-c", order: 3 },
};

const SORT_LABELS = {
  default: "默认排序",
  priority: "按契合度",
  rating: "按评分",
  year: "按年份",
};

const KNOW_META = {
  "domain-moc": { label: "地图", group: "领域知识地图（Domains）", pillCls: "rlg-pill-domain" },
  "domain-synthesis": { label: "综合", group: "跨论文综合（Synthesis）", pillCls: "rlg-pill-domain" },
  "concept": { label: "概念", group: "悬停概念词卡（Concepts）", pillCls: "rlg-pill-concept" },
  "extra-know": { label: "知识", group: "扩展知识库", pillCls: "rlg-pill-extra" },
};

const ICONS = {
  search: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>`,
  chevDown: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>`,
  chevRight: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>`,
  prev: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>`,
  next: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>`,
  back: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 19-7-7 7-7"/><path d="M19 12H5"/></svg>`,
  pdf: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`,
  zotero: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  split: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2"/><line x1="12" y1="3" x2="12" y2="21"/></svg>`,
  edit: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>`,
  copy: `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></svg>`,
  map: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>`,
  link: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>`,
  star: `<svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M12 2.5l2.93 5.94 6.56.95-4.74 4.62 1.12 6.53L12 17.45l-5.87 3.09 1.12-6.53-4.74-4.62 6.56-.95L12 2.5z"/></svg>`,
  reset: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/></svg>`,
  warn: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  x: `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>`,
  settings: `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>`,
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
  if (v === null || v === undefined || v === "" || v === 0 || v === "0") return "";
  const m = String(v).match(/\b(19\d{2}|20\d{2}|2100)\b/);
  return m ? m[1] : "";
}

function fmtDate(v) {
  if (!v) return "";
  if (typeof v === "object" && typeof v.toFormat === "function") return v.toFormat("yyyy-MM-dd");
  const m = String(v).match(/^\d{4}-\d{2}-\d{2}/);
  return m ? m[0] : String(v).trim();
}

function parseRating(v) {
  if (v === null || v === undefined || v === "" || typeof v === "boolean") return 0;
  const n = Number(v);
  return Number.isInteger(n) && n >= 1 && n <= 5 ? n : 0;
}

function cleanDisplayTitle(t) {
  return String(t || "")
    .replace(/\s*[—–-]\s*精读与审稿审核$/u, "")
    .replace(/\s*[—–-]\s*导师关键提问与组会答辩$/u, "")
    .replace(/\s*[—–-]\s*导师核心质询与组会答辩$/u, "")
    .replace(/：论文简介与规范引用$/u, "")
    .replace(/：导师关键提问与组会备考$/u, "")
    .replace(/\s*[（(](?:精读笔记|工程资料|待全文|中文翻译|原文全文)[）)]$/u, "")
    .replace(/\s*[—–-]\s*(Fulltext|Translation|原文|译文)$/iu, "")
    .replace(/_(Fulltext|Translation|Brief|Notes|AdvisorQA)$/i, "")
    .trim();
}

function isFolderGuide(page) {
  const name = String(page?.file?.name || "");
  const t = String(page?.type || "").trim().toLowerCase();
  return /^README/i.test(name) || t === "folder-guide";
}

function inferRole(page) {
  const r = String(page?.doc_role || "").trim().toLowerCase();
  if (r === "brief") return "brief";
  if (r === "notes") return "notes";
  if (r === "advisor-qa" || r === "advisorqa" || r === "advisor_qa") return "advisorQa";
  if (r === "fulltext" || r === "full-text") return "fulltext";
  if (r === "translation") return "translation";
  const name = page?.file?.name || "";
  if (/_Brief$/i.test(name)) return "brief";
  if (/_Notes$/i.test(name)) return "notes";
  if (/_AdvisorQA$/i.test(name)) return "advisorQa";
  if (/_Fulltext$/i.test(name)) return "fulltext";
  if (/_Translation$/i.test(name)) return "translation";
  return "";
}

function parseExplicitMaterialType(v) {
  const s = String(v || "").trim().toLowerCase();
  if (s === "academic-paper" || s === "pending-fulltext" || s === "engineering-doc") return s;
  return "";
}

function extractDualPathInfo(folder, notesDir) {
  const normDir = notesDir.replace(/\/+$/, "");
  const prefix = normDir + "/";
  if (!folder.startsWith(prefix)) {
    return { isDualPath: false, folderMaterialType: "", folderDomain: "" };
  }
  const segs = folder.slice(prefix.length).split("/").filter(Boolean);
  for (let i = 0; i < segs.length; i++) {
    const mapped = MATERIAL_FOLDER_MAP[segs[i]];
    if (mapped) {
      const domSeg = i > 0 ? segs[i - 1] : "";
      return {
        isDualPath: true,
        folderMaterialType: mapped,
        folderDomain: domSeg && domSeg !== "待分类" ? domSeg : "",
      };
    }
  }
  return { isDualPath: false, folderMaterialType: "", folderDomain: "" };
}

function inferMaterialTypeFromTags(page) {
  const rawTags = [
    ...toPlainArr(page?.tags),
    ...toPlainArr(page?.file?.tags),
    String(page?.type || "").trim(),
  ];
  const lowered = rawTags.map(t => t.replace(/^#/, "").trim().toLowerCase()).filter(Boolean);
  for (const t of lowered) {
    if (t === "material/engineering-doc" || t === "engineering-doc" || t === "engineering-note" || t === "工程文档") {
      return "engineering-doc";
    }
  }
  for (const t of lowered) {
    if (t === "material/pending-fulltext" || t === "pending-fulltext" || t === "待全文") {
      return "pending-fulltext";
    }
  }
  for (const t of lowered) {
    if (t === "material/academic-paper" || t === "academic-paper" || t === "学术论文") {
      return "academic-paper";
    }
  }
  return "";
}

function inferMaterialType(ent) {
  if (ent.explicitMaterialType) return ent.explicitMaterialType;
  if (ent.folderMaterialType) return ent.folderMaterialType;
  if (ent.tagMaterialType) return ent.tagMaterialType;
  if (ent.countedAsAcademicEvidence === false) {
    if (ent.inputScope === "abstract-only" && !ent.roles.fulltext && !ent.fulltextPath && !ent.pdfPath) {
      return "pending-fulltext";
    }
    return "engineering-doc";
  }
  return "academic-paper";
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
  const raw = String(text || "");
  if (!query) return escapeHtml(raw);
  const escapedQ = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  try {
    const re = new RegExp(escapedQ, "gi");
    let out = "";
    let last = 0;
    let m;
    while ((m = re.exec(raw)) !== null) {
      if (m[0].length === 0) { re.lastIndex++; continue; }
      out += escapeHtml(raw.slice(last, m.index));
      out += `<mark class="rlg-mark">${escapeHtml(m[0])}</mark>`;
      last = m.index + m[0].length;
    }
    return out + escapeHtml(raw.slice(last));
  } catch (_) {
    return escapeHtml(raw);
  }
}

function resolveVaultFile(rawLink, sourcePath, byNameMap, defaultExt) {
  if (!rawLink) return "";
  const raw = typeof rawLink === "object" && rawLink.path
    ? rawLink.path
    : String(rawLink || "").trim().replace(/^\[+|\]+$/g, "").split("|")[0].trim();
  if (!raw) return "";
  const dest = obsidianApp.metadataCache?.getFirstLinkpathDest?.(raw, sourcePath);
  if (dest && dest.path) return dest.path;
  const fname = raw.split(/[\\/]/).pop().toLowerCase();
  return byNameMap.get(fname) || (defaultExt ? byNameMap.get(`${fname}.${defaultExt}`) : "") || "";
}

// 0. User-Customizable Preferences (persisted in localStorage; editable via in-page "自定义" drawer)
const obsidianApp = dv.app || app;
const VAULT_NAME_KEY = String(obsidianApp?.vault?.getName?.() || "default");
const PREFS_STORAGE_KEY = `rlg_paper_console_prefs_v1::${VAULT_NAME_KEY}::${SELF_PATH}`;
const DEFAULT_PREFS = {
  layoutMode: LAYOUT_MODE,        // "auto" | "flat" | "dual"
  roleSlots: "auto",              // "auto" | "core" (3 tabs) | "all" (5 tabs)
  navStyle: "auto",               // "auto" | "tree" | "flat"
  maxWidth: "1480",               // "1280" | "1480" | "1680" | "full"
  sidebarWidth: 0,                // 0 = responsive auto, else 260..560 px
  density: "comfortable",         // "comfortable" | "compact"
  readerFontSize: "auto",         // "auto" | "14" | "15.5" | "17"
  defaultRole: "notes",           // "notes" | "brief" | "advisorQa"
  defaultSort: "default",         // "default" | "priority" | "rating" | "year"
  showPriority: true,
  showRating: true,
  showStatus: true,
  showYear: true,
  showVenue: true,
  showKey: true,
  showDocTags: true,
  showPdfBtn: true,
  showZoteroBtn: true,
  showKbdHint: true,
  notesDir: NOTES_DIR,
  domainsDir: DOMAINS_DIR,
  conceptsDir: CONCEPTS_DIR,
};

function sanitizeDirPath(raw, fallback) {
  const cleaned = String(raw || "").trim().replace(/^\/+|\/+$/g, "");
  return cleaned || fallback;
}

function loadPrefs() {
  let raw = null;
  try {
    if (typeof localStorage !== "undefined" && localStorage?.getItem) {
      const s = localStorage.getItem(PREFS_STORAGE_KEY);
      if (s) raw = JSON.parse(s);
    }
  } catch (_) {}
  if (!raw && typeof window !== "undefined" && window[PREFS_STORAGE_KEY]) {
    raw = window[PREFS_STORAGE_KEY];
  }
  const src = (raw && typeof raw === "object") ? raw : {};
  const sw = Number(src.sidebarWidth);
  return {
    layoutMode: ["auto", "flat", "dual"].includes(src.layoutMode) ? src.layoutMode : DEFAULT_PREFS.layoutMode,
    roleSlots: ["auto", "core", "all"].includes(src.roleSlots) ? src.roleSlots : DEFAULT_PREFS.roleSlots,
    navStyle: ["auto", "tree", "flat"].includes(src.navStyle) ? src.navStyle : DEFAULT_PREFS.navStyle,
    maxWidth: ["1280", "1480", "1680", "full"].includes(String(src.maxWidth)) ? String(src.maxWidth) : DEFAULT_PREFS.maxWidth,
    sidebarWidth: Number.isFinite(sw) && sw >= 260 && sw <= 560 ? Math.round(sw) : 0,
    density: ["comfortable", "compact"].includes(src.density) ? src.density : DEFAULT_PREFS.density,
    readerFontSize: ["auto", "14", "15.5", "17"].includes(String(src.readerFontSize)) ? String(src.readerFontSize) : DEFAULT_PREFS.readerFontSize,
    defaultRole: ["notes", "brief", "advisorQa"].includes(src.defaultRole) ? src.defaultRole : DEFAULT_PREFS.defaultRole,
    defaultSort: ["default", "priority", "rating", "year"].includes(src.defaultSort) ? src.defaultSort : DEFAULT_PREFS.defaultSort,
    showPriority: src.showPriority !== undefined ? Boolean(src.showPriority) : DEFAULT_PREFS.showPriority,
    showRating: src.showRating !== undefined ? Boolean(src.showRating) : DEFAULT_PREFS.showRating,
    showStatus: src.showStatus !== undefined ? Boolean(src.showStatus) : DEFAULT_PREFS.showStatus,
    showYear: src.showYear !== undefined ? Boolean(src.showYear) : DEFAULT_PREFS.showYear,
    showVenue: src.showVenue !== undefined ? Boolean(src.showVenue) : DEFAULT_PREFS.showVenue,
    showKey: src.showKey !== undefined ? Boolean(src.showKey) : DEFAULT_PREFS.showKey,
    showDocTags: src.showDocTags !== undefined ? Boolean(src.showDocTags) : DEFAULT_PREFS.showDocTags,
    showPdfBtn: src.showPdfBtn !== undefined ? Boolean(src.showPdfBtn) : DEFAULT_PREFS.showPdfBtn,
    showZoteroBtn: src.showZoteroBtn !== undefined ? Boolean(src.showZoteroBtn) : DEFAULT_PREFS.showZoteroBtn,
    showKbdHint: src.showKbdHint !== undefined ? Boolean(src.showKbdHint) : DEFAULT_PREFS.showKbdHint,
    notesDir: sanitizeDirPath(src.notesDir, DEFAULT_PREFS.notesDir),
    domainsDir: sanitizeDirPath(src.domainsDir, DEFAULT_PREFS.domainsDir),
    conceptsDir: sanitizeDirPath(src.conceptsDir, DEFAULT_PREFS.conceptsDir),
  };
}

const prefs = loadPrefs();
function savePrefs() {
  try {
    if (typeof localStorage !== "undefined" && localStorage?.setItem) {
      localStorage.setItem(PREFS_STORAGE_KEY, JSON.stringify(prefs));
    }
  } catch (_) {}
  if (typeof window !== "undefined") window[PREFS_STORAGE_KEY] = { ...prefs };
}

function getActiveNotesDir() { return sanitizeDirPath(prefs.notesDir, NOTES_DIR); }
function getActiveDomainsDir() { return sanitizeDirPath(prefs.domainsDir, DOMAINS_DIR); }
function getActiveConceptsDir() { return sanitizeDirPath(prefs.conceptsDir, CONCEPTS_DIR); }

// 1-4. Live Vault Index (re-callable when user updates folder paths in Customize Panel)
let PDF_BY_FOLDER = new Map();
let PDF_BY_NAME = new Map();
let MD_BY_NAME = new Map();
let PAPER_ITEMS = [];
let HAS_DUAL_SIGNAL = false;
let IS_DUAL_MODE = false;
let HAS_MINERU_ROLES = false;
let ROLE_DEFS = FLAT_ROLE_DEFS;
let VAULT_HAS_FULLTEXT_MD = false;
let KNOW_ITEMS = [];
let ALL_ENTITIES = [];
let ENTITY_BY_ID = new Map();
let LINK_TARGET = new Map();
let DOMAINS = [];
let YEARS = [];
let TAB_SPEC = [];
let VALID_TABS = new Set();

function registerTarget(key, entity, role) {
  if (!key) return;
  const k = String(key).trim().toLowerCase();
  if (k && !LINK_TARGET.has(k)) LINK_TARGET.set(k, { entity, role });
}

function firstAvailableRole(ent, preferred = "") {
  if (!ent) return prefs.defaultRole || "notes";
  if (ent.entityKind === "knowledge") return "notes";
  const pref = preferred || prefs.defaultRole || "notes";
  if (pref && ent.roles[pref]) return pref;
  if (ent.roles.notes) return "notes";
  if (ent.roles.brief) return "brief";
  if (ent.roles.advisorQa) return "advisorQa";
  if (ent.roles.fulltext) return "fulltext";
  if (ent.roles.translation) return "translation";
  return "brief";
}

function activeFilePath(ent, role) {
  if (!ent) return "";
  if (ent.entityKind === "knowledge") return ent.path;
  const eff = firstAvailableRole(ent, role);
  return ent.roles[eff] || "";
}

function recomputeLayoutDerived() {
  IS_DUAL_MODE = prefs.layoutMode === "dual"
    ? true
    : (prefs.layoutMode === "flat" ? false : HAS_DUAL_SIGNAL);

  HAS_MINERU_ROLES = IS_DUAL_MODE || PAPER_ITEMS.some(x => Boolean(x.roles.fulltext || x.roles.translation));
  if (prefs.roleSlots === "all") ROLE_DEFS = ALL_ROLE_DEFS;
  else if (prefs.roleSlots === "core") ROLE_DEFS = FLAT_ROLE_DEFS;
  else ROLE_DEFS = HAS_MINERU_ROLES ? ALL_ROLE_DEFS : FLAT_ROLE_DEFS;

  TAB_SPEC = IS_DUAL_MODE
    ? [
        { key: "全部", label: "全部" },
        { key: "学术论文", label: "学术论文" },
        { key: "待全文", label: "待全文" },
        { key: "工程文档", label: "工程文档" },
        { key: "领域与概念", label: "领域与概念" },
      ]
    : [
        { key: "全部", label: "全部" },
        { key: "已精读", label: "已精读" },
        { key: "仅速览", label: "仅速览" },
        { key: "含组会", label: "含组会" },
        { key: "领域与概念", label: "领域与概念" },
      ];
  VALID_TABS = new Set(TAB_SPEC.map(t => t.key));
}

function rebuildVaultIndex() {
  const curNotesDir = getActiveNotesDir();
  const curDomainsDir = getActiveDomainsDir();
  const curConceptsDir = getActiveConceptsDir();

  // 1. Index local PDF & Markdown files in the vault for quick resolution
  PDF_BY_FOLDER = new Map();
  PDF_BY_NAME = new Map();
  MD_BY_NAME = new Map();
  for (const af of (obsidianApp.vault?.getFiles?.() || [])) {
    const ext = String(af.extension || "").toLowerCase();
    const folder = af.parent?.path || af.path.split("/").slice(0, -1).join("/");
    if (ext === "pdf") {
      if (af.path.startsWith(curNotesDir + "/") && !PDF_BY_FOLDER.has(folder)) {
        PDF_BY_FOLDER.set(folder, af.path);
      }
      if (!PDF_BY_NAME.has(af.name.toLowerCase())) {
        PDF_BY_NAME.set(af.name.toLowerCase(), af.path);
      }
    } else if (ext === "md") {
      const low = af.name.toLowerCase();
      if (!MD_BY_NAME.has(low)) MD_BY_NAME.set(low, af.path);
    }
  }

  // 2. Group Notes/**/<Stem>/*.md into unified Paper Entities with deterministic per-field _rank
  const paperMap = new Map();
  const notePages = (dv.pages(`"${curNotesDir}"`)?.array?.() || []);

  for (const p of notePages) {
    if (isFolderGuide(p)) continue;
    const path = p.file.path;
    const folder = p.file.folder || path.split("/").slice(0, -1).join("/");
    const role = inferRole(p);
    if (!role) continue;

    const fallbackStem = String(p.paper_id || "").trim()
      || (folder !== curNotesDir
        ? folder.split("/").pop()
        : p.file.name.replace(/_(Brief|Notes|AdvisorQA|Fulltext|Translation)$/i, ""));
    const groupKey = folder !== curNotesDir ? folder : `${curNotesDir}/${fallbackStem}`;

    if (!paperMap.has(groupKey)) {
      const dualInfo = extractDualPathInfo(folder, curNotesDir);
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
      domain: "",
      folderDomain: dualInfo.folderDomain,
      secondaryDomainSet: new Set(),
      secondaryDomains: [],
      isDualPath: dualInfo.isDualPath,
      explicitMaterialType: "",
      folderMaterialType: dualInfo.folderMaterialType,
      tagMaterialType: "",
      countedAsAcademicEvidence: null,
      materialType: "academic-paper",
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
      mineruStatus: "",
      translationStatus: "",
      roles: { brief: "", notes: "", advisorQa: "", fulltext: "", translation: "" },
      pdfPath: PDF_BY_FOLDER.get(folder) || "",
      fulltextPath: "",
      translationPath: "",
      _rank: {
        title: 99,
        shortTitle: 99,
        authors: 99,
        citekey: 99,
        year: 99,
        venue: 99,
        doi: 99,
        arxivId: 99,
        source: 99,
        codeUrl: 99,
        readingPriority: 99,
        rating: 99,
        status: 99,
        explicitMaterialType: 99,
        tagMaterialType: 99,
        countedAsAcademicEvidence: 99,
        domain: 99,
        inputScope: 99,
        reviewerDecision: 99,
        zoteroKey: 99,
        pdfKey: 99,
        zoteroUri: 99,
        zoteroPdfUri: 99,
        zoteroCollection: 99,
        mineruStatus: 99,
        translationStatus: 99,
        pdfPath: PDF_BY_FOLDER.get(folder) ? 0 : 99,
        fulltextPath: 99,
        translationPath: 99,
      },
    });
  }

  const ent = paperMap.get(groupKey);
  ent.roles[role] = path;
  if (role === "fulltext") {
    ent.fulltextPath = path;
    ent._rank.fulltextPath = 0;
  }
  if (role === "translation") {
    ent.translationPath = path;
    ent._rank.translationPath = 0;
  }

  const mRank = META_RANK[role] || 9;
  const bRank = BIB_RANK[role] || 9;

  // BIB_RANK: brief(1) > notes(2) > advisorQa(3) > fulltext(4) > translation(5)
  const rawT = String(p.title || "").trim();
  if (rawT && bRank < ent._rank.title) {
    ent._rank.title = bRank;
    ent.rawTitle = rawT;
    ent.title = cleanDisplayTitle(rawT);
  }
  const stTitle = String(p.short_title || "").trim();
  if (stTitle && bRank < ent._rank.shortTitle) {
    ent._rank.shortTitle = bRank;
    ent.shortTitle = stTitle;
  }
  const auths = toPlainArr(p.authors);
  if (auths.length && bRank < ent._rank.authors) {
    ent._rank.authors = bRank;
    ent.authors = auths;
  }
  const ck = String(p.citekey || "").trim();
  if (ck && bRank < ent._rank.citekey) {
    ent._rank.citekey = bRank;
    ent.citekey = ck;
  }
  const yr = fmtYear(p.year);
  if (yr && bRank < ent._rank.year) {
    ent._rank.year = bRank;
    ent.year = yr;
  }
  const vn = String(p.venue || "").trim();
  if (vn && bRank < ent._rank.venue) {
    ent._rank.venue = bRank;
    ent.venue = vn;
  }
  const doi = String(p.doi || "").trim();
  if (doi && bRank < ent._rank.doi) {
    ent._rank.doi = bRank;
    ent.doi = doi;
  }
  const ax = String(p.arxiv_id || "").trim();
  if (ax && bRank < ent._rank.arxivId) {
    ent._rank.arxivId = bRank;
    ent.arxivId = ax;
  }
  const src = String(p.source || "").trim();
  if (src && bRank < ent._rank.source) {
    ent._rank.source = bRank;
    ent.source = src;
  }
  const code = String(p.code_url || "").trim();
  if (code && bRank < ent._rank.codeUrl) {
    ent._rank.codeUrl = bRank;
    ent.codeUrl = code;
  }

  // META_RANK: notes(1) > brief(2) > advisorQa(3) > fulltext(4) > translation(5)
  const prio = inferPriority(p.reading_priority);
  if (prio && mRank < ent._rank.readingPriority) {
    ent._rank.readingPriority = mRank;
    ent.readingPriority = prio;
  }
  const rtg = parseRating(p.rating);
  if (rtg > 0 && mRank < ent._rank.rating) {
    ent._rank.rating = mRank;
    ent.rating = rtg;
  }
  const st = String(p.status || "").trim().toLowerCase();
  if (STATUS_META[st] && mRank < ent._rank.status) {
    ent._rank.status = mRank;
    ent.status = st;
  }
  const expMt = parseExplicitMaterialType(p.material_type);
  if (expMt && mRank < ent._rank.explicitMaterialType) {
    ent._rank.explicitMaterialType = mRank;
    ent.explicitMaterialType = expMt;
  }
  const tagMt = inferMaterialTypeFromTags(p);
  if (tagMt && mRank < ent._rank.tagMaterialType) {
    ent._rank.tagMaterialType = mRank;
    ent.tagMaterialType = tagMt;
  }
  if (typeof p.counted_as_academic_evidence === "boolean" && mRank < ent._rank.countedAsAcademicEvidence) {
    ent._rank.countedAsAcademicEvidence = mRank;
    ent.countedAsAcademicEvidence = p.counted_as_academic_evidence;
  }
  const dom = cleanLink(p.domain);
  if (dom && mRank < ent._rank.domain) {
    ent._rank.domain = mRank;
    ent.domain = dom;
  }
  for (const sd of toArr(p.secondary_domains)) {
    if (sd) ent.secondaryDomainSet.add(sd);
  }
  const scope = String(p.input_scope || "").trim().toLowerCase();
  if (scope && mRank < ent._rank.inputScope) {
    ent._rank.inputScope = mRank;
    ent.inputScope = scope;
  }
  const dec = String(p.reviewer_decision || "").trim();
  if (dec && mRank < ent._rank.reviewerDecision) {
    ent._rank.reviewerDecision = mRank;
    ent.reviewerDecision = dec;
  }

  // Provenance & artifact links (META_RANK deterministic)
  const dr = fmtDate(p.date_read || p.created);
  if (dr && (!ent.dateRead || dr > ent.dateRead)) ent.dateRead = dr;

  const zk = String(p.zotero_key || "").trim();
  if (zk && mRank < ent._rank.zoteroKey) { ent._rank.zoteroKey = mRank; ent.zoteroKey = zk; }
  const pk = String(p.pdf_key || "").trim();
  if (pk && mRank < ent._rank.pdfKey) { ent._rank.pdfKey = mRank; ent.pdfKey = pk; }
  const zu = String(p.zotero_uri || "").trim();
  if (zu && mRank < ent._rank.zoteroUri) { ent._rank.zoteroUri = mRank; ent.zoteroUri = zu; }
  const zpu = String(p.zotero_pdf_uri || "").trim();
  if (zpu && mRank < ent._rank.zoteroPdfUri) { ent._rank.zoteroPdfUri = mRank; ent.zoteroPdfUri = zpu; }
  const zc = String(p.zotero_collection || "").trim();
  if (zc && mRank < ent._rank.zoteroCollection) { ent._rank.zoteroCollection = mRank; ent.zoteroCollection = zc; }
  const ms = String(p.mineru_status || "").trim();
  if (ms && mRank < ent._rank.mineruStatus) { ent._rank.mineruStatus = mRank; ent.mineruStatus = ms; }
  const ts = String(p.translation_status || "").trim();
  if (ts && mRank < ent._rank.translationStatus) { ent._rank.translationStatus = mRank; ent.translationStatus = ts; }

  if (p.pdf_file && mRank < ent._rank.pdfPath) {
    const resolvedPdf = resolveVaultFile(p.pdf_file, path, PDF_BY_NAME, "pdf");
    if (resolvedPdf) {
      ent._rank.pdfPath = mRank;
      ent.pdfPath = resolvedPdf;
    }
  }
  if (p.fulltext_file && mRank < ent._rank.fulltextPath) {
    const resolvedFt = resolveVaultFile(p.fulltext_file, path, MD_BY_NAME, "md");
    if (resolvedFt) {
      ent._rank.fulltextPath = mRank;
      ent.fulltextPath = resolvedFt;
      if (!ent.roles.fulltext) ent.roles.fulltext = resolvedFt;
    }
  }
  if (p.translation_file && mRank < ent._rank.translationPath) {
    const resolvedTr = resolveVaultFile(p.translation_file, path, MD_BY_NAME, "md");
    if (resolvedTr) {
      ent._rank.translationPath = mRank;
      ent.translationPath = resolvedTr;
      if (!ent.roles.translation) ent.roles.translation = resolvedTr;
    }
  }
}

  PAPER_ITEMS = Array.from(paperMap.values()).map(ent => {
    if (!ent.title) ent.title = cleanDisplayTitle(ent.shortTitle || ent.stem) || ent.stem;
    if (!ent.domain) ent.domain = ent.folderDomain || "未分类";
    ent.secondaryDomains = Array.from(ent.secondaryDomainSet)
      .filter(d => d && d !== ent.domain)
      .sort((a, b) => a.localeCompare(b, "zh-CN"));
    delete ent.secondaryDomainSet;
    ent.materialType = inferMaterialType(ent);
    ent.status = inferStatus(ent);
    if (!ent.zoteroUri && ent.zoteroKey) ent.zoteroUri = `zotero://select/library/items/${ent.zoteroKey}`;
    if (!ent.zoteroPdfUri && ent.pdfKey) ent.zoteroPdfUri = `zotero://open-pdf/library/items/${ent.pdfKey}`;
    return ent;
  }).sort(cmpDefault);

  HAS_DUAL_SIGNAL = PAPER_ITEMS.some(x =>
    Boolean(x.explicitMaterialType)
    || x.isDualPath
    || Boolean(x.roles.fulltext)
    || Boolean(x.roles.translation)
  );
  VAULT_HAS_FULLTEXT_MD = PAPER_ITEMS.some(x => Boolean(x.roles.fulltext || x.fulltextPath));

  // 3. Index Domains (MOC), Concepts (Hover-Dictionary) & optional EXTRA_KNOW_DIRS
  KNOW_ITEMS = [];
  const seenKnowPaths = new Set();
  const knowDirList = [
    { dir: curDomainsDir, defaultKind: "domain-moc" },
    { dir: curConceptsDir, defaultKind: "concept" },
    ...(Array.isArray(EXTRA_KNOW_DIRS) ? EXTRA_KNOW_DIRS.filter(Boolean).map(d => ({ dir: d, defaultKind: "extra-know" })) : []),
  ];

  for (const cfg of knowDirList) {
    for (const p of (dv.pages(`"${cfg.dir}"`)?.array?.() || [])) {
      if (isFolderGuide(p)) continue;
      const path = p.file.path;
      if (seenKnowPaths.has(path)) continue;
      seenKnowPaths.add(path);

      const rawType = String(p.type || "").trim().toLowerCase();
      let knowType = cfg.defaultKind;
      if (rawType === "concept" || path.startsWith(curConceptsDir + "/")) knowType = "concept";
      else if (rawType === "domain-synthesis" || (path.startsWith(curDomainsDir + "/") && p.file.name.includes("综合"))) knowType = "domain-synthesis";
      else if (rawType === "domain-moc" || path.startsWith(curDomainsDir + "/")) knowType = "domain-moc";

      const explicitDomain = knowType === "domain-moc" ? p.file.name : cleanLink(p.domain);
      const domain = explicitDomain || "通用概念";

      KNOW_ITEMS.push({
        entityKind: "knowledge",
        id: path,
        path,
        name: p.file.name,
        title: String(p.title || p.file.name).trim(),
        knowType,
        domain,
        explicitDomain,
        aliases: toPlainArr(p.aliases),
        priorBackground: String(p.prior_background || "").trim(),
        dateRead: fmtDate(p.last_updated || p.created),
        roles: { notes: path },
      });
    }
  }

  const KNOW_ORDER = { "domain-moc": 0, "domain-synthesis": 1, "concept": 2, "extra-know": 3 };
  KNOW_ITEMS.sort((a, b) => {
    const oa = KNOW_ORDER[a.knowType] ?? 9;
    const ob = KNOW_ORDER[b.knowType] ?? 9;
    if (oa !== ob) return oa - ob;
    return a.title.localeCompare(b.title, "zh-CN");
  });

  // 4. Lookup Indexes for In-Place Wikilink Routing
  ALL_ENTITIES = [...PAPER_ITEMS, ...KNOW_ITEMS];
  ENTITY_BY_ID = new Map(ALL_ENTITIES.map(e => [e.id, e]));
  LINK_TARGET = new Map();

  for (const ent of PAPER_ITEMS) {
    for (const def of ALL_ROLE_DEFS) {
      const fp = ent.roles[def.key];
      if (!fp) continue;
      const base = fp.replace(/\.md$/i, "");
      const fname = base.split("/").pop();
      registerTarget(fp, ent, def.key);
      registerTarget(base, ent, def.key);
      registerTarget(fname, ent, def.key);
    }
    const defaultRole = firstAvailableRole(ent, prefs.defaultRole);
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

  // Union DOMAINS across PAPER_ITEMS (primary + secondary) and KNOW_ITEMS (MOCs + explicit concept domains)
  const domainSet = new Set();
  for (const x of PAPER_ITEMS) {
    if (x.domain) domainSet.add(x.domain);
    for (const sd of x.secondaryDomains) domainSet.add(sd);
  }
  for (const k of KNOW_ITEMS) {
    if (k.explicitDomain) domainSet.add(k.explicitDomain);
  }
  DOMAINS = Array.from(domainSet).sort((a, b) => {
    const ca = PAPER_ITEMS.filter(x => matchesPaperDomain(x, a)).length;
    const cb = PAPER_ITEMS.filter(x => matchesPaperDomain(x, b)).length;
    return cb - ca || a.localeCompare(b, "zh-CN");
  });

  YEARS = Array.from(new Set(PAPER_ITEMS.map(x => x.year).filter(Boolean)))
    .sort((a, b) => b.localeCompare(a));

  recomputeLayoutDerived();
}

function cmpDefault(a, b) {
  const ya = Number(a.year || 0);
  const yb = Number(b.year || 0);
  if (yb !== ya) return yb - ya;
  if ((b.dateRead || "") !== (a.dateRead || "")) return (b.dateRead || "").localeCompare(a.dateRead || "");
  return a.title.localeCompare(b.title, "zh-CN");
}

function prioOrder(p) {
  return PRIORITY_META[p]?.order || 4;
}

function sortPapers(list, sortMode) {
  const arr = list.slice();
  if (sortMode === "priority") {
    return arr.sort((a, b) => {
      const pd = prioOrder(a.readingPriority) - prioOrder(b.readingPriority);
      if (pd !== 0) return pd;
      const rd = (b.rating || 0) - (a.rating || 0);
      if (rd !== 0) return rd;
      const yd = Number(b.year || 0) - Number(a.year || 0);
      if (yd !== 0) return yd;
      return a.title.localeCompare(b.title, "zh-CN");
    });
  }
  if (sortMode === "rating") {
    return arr.sort((a, b) => {
      const rd = (b.rating || 0) - (a.rating || 0);
      if (rd !== 0) return rd;
      const pd = prioOrder(a.readingPriority) - prioOrder(b.readingPriority);
      if (pd !== 0) return pd;
      const yd = Number(b.year || 0) - Number(a.year || 0);
      if (yd !== 0) return yd;
      return a.title.localeCompare(b.title, "zh-CN");
    });
  }
  if (sortMode === "year") {
    return arr.sort((a, b) => {
      const yd = Number(b.year || 0) - Number(a.year || 0);
      if (yd !== 0) return yd;
      const pd = prioOrder(a.readingPriority) - prioOrder(b.readingPriority);
      if (pd !== 0) return pd;
      const rd = (b.rating || 0) - (a.rating || 0);
      if (rd !== 0) return rd;
      return a.title.localeCompare(b.title, "zh-CN");
    });
  }
  return arr.sort(cmpDefault);
}

function hasFulltext(ent) {
  if (VAULT_HAS_FULLTEXT_MD) {
    return Boolean(ent.roles.fulltext || ent.fulltextPath || ent.pdfPath);
  }
  return ent.materialType !== "pending-fulltext"
    && (Boolean(ent.pdfPath) || ent.inputScope === "full-text");
}

function isDeepPaper(x) {
  return Boolean(x.roles.notes) || x.status === "deep-read" || x.status === "cited";
}

function isBriefOnlyPaper(x) {
  return !x.roles.notes && x.status !== "deep-read" && x.status !== "cited" && x.status !== "dropped";
}

function matchesPaperDomain(item, selectedDomain) {
  if (selectedDomain === "全部") return true;
  if (item.domain === selectedDomain) return true;
  return Array.isArray(item.secondaryDomains) && item.secondaryDomains.includes(selectedDomain);
}

rebuildVaultIndex();

// 5. Persistent UI State
const STATE_KEY = "__rlgPaperConsoleState_v2";
const saved = window[STATE_KEY] || {};
const state = {
  tab: VALID_TABS.has(saved.tab) ? saved.tab : "全部",
  domain: DOMAINS.includes(saved.domain) ? saved.domain : "全部",
  priority: ["全部", "A", "B", "C", "NONE"].includes(saved.priority) ? saved.priority : "全部",
  year: YEARS.includes(saved.year) ? saved.year : "全部",
  sort: ["default", "priority", "rating", "year"].includes(saved.sort) ? saved.sort : prefs.defaultSort,
  query: typeof saved.query === "string" ? saved.query : "",
  searchBody: Boolean(saved.searchBody),
  onlyFulltext: Boolean(saved.onlyFulltext),
  selectedId: saved.selectedId && ENTITY_BY_ID.has(saved.selectedId)
    ? saved.selectedId
    : (PAPER_ITEMS[0]?.id || KNOW_ITEMS[0]?.id || ""),
  role: saved.role || prefs.defaultRole || "notes",
  collapsed: saved.collapsed || {},
  history: Array.isArray(saved.history) ? saved.history.slice(-20) : [],
  scrollKey: saved.scrollKey || "",
  scrollTop: typeof saved.scrollTop === "number" ? saved.scrollTop : 0,
};

function saveState() {
  window[STATE_KEY] = { ...state, history: state.history.slice(-20) };
}

// Cached body loader (mtime-aware) for fast rendering & optional full-text search
const bodyCache = new Map();
function getFileMtime(path) {
  const af = obsidianApp.vault?.getAbstractFileByPath?.(path);
  return af?.stat?.mtime || 0;
}
async function loadBody(path) {
  if (!path) return "";
  const mtime = getFileMtime(path);
  const cached = bodyCache.get(path);
  if (cached && cached.mtime === mtime) return cached.body;
  let raw = "";
  const af = obsidianApp.vault?.getAbstractFileByPath?.(path);
  if (af && obsidianApp.vault?.cachedRead) raw = await obsidianApp.vault.cachedRead(af);
  else if (dv.io?.load) raw = (await dv.io.load(path)) || "";
  const body = String(raw || "").replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");
  bodyCache.set(path, { mtime, body });
  return body;
}

function extractSnippet(body, query) {
  const plain = String(body || "")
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

// 6. Scoped Centered Wide-Page Obsidian Styles (Light & Dark WCAG AA Ready)
const root = dv.container;
root.empty();

const styleEl = root.createEl("style");
styleEl.textContent = `
/* Strictly scoped centered wide-page overrides for Paper Console note ONLY */
.rlg-paper-console-wide,
.markdown-preview-view.rlg-paper-console-wide,
.markdown-source-view.rlg-paper-console-wide {
  --file-line-width: var(--rlg-console-max-w, min(1480px, 100%)) !important;
  --line-width: var(--rlg-console-max-w, min(1480px, 100%)) !important;
  --line-width-adaptive: var(--rlg-console-max-w, min(1480px, 100%)) !important;
  --max-width: var(--rlg-console-max-w, min(1480px, 100%)) !important;
  --readable-line-width: var(--rlg-console-max-w, min(1480px, 100%)) !important;
}
.markdown-preview-view.rlg-paper-console-wide {
  padding-top: 12px !important;
  padding-bottom: 14px !important;
}
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-sizer,
.markdown-preview-view.rlg-paper-console-wide.is-readable-line-width .markdown-preview-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-content,
.markdown-source-view.rlg-paper-console-wide .cm-contentContainer {
  max-width: var(--rlg-console-max-w, min(1480px, 100%)) !important;
  width: 100% !important;
  margin-left: auto !important;
  margin-right: auto !important;
}
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-sizer > div,
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-section,
.markdown-preview-view.rlg-paper-console-wide .block-language-dataviewjs {
  max-width: 100% !important;
  width: 100% !important;
}
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-sizer {
  padding-bottom: 0 !important;
  min-height: 0 !important;
}
.markdown-preview-view.rlg-paper-console-wide .el-pre,
.markdown-preview-view.rlg-paper-console-wide .block-language-dataviewjs {
  margin: 0 !important;
}
/* Hide note title / YAML properties in Reading View ONLY (editable in Source/Live Preview) */
.markdown-preview-view.rlg-paper-console-wide .inline-title,
.markdown-preview-view.rlg-paper-console-wide .metadata-container,
.markdown-preview-view.rlg-paper-console-wide .mod-header {
  display: none !important;
}

/* Semantic Color Tokens (Light default + .theme-dark WCAG AA) */
.rlg-wrap {
  --rlg-accent-rgb: var(--interactive-accent-rgb, 124, 92, 255);
  --rlg-prio-a-bg: rgba(217, 119, 6, 0.12);
  --rlg-prio-a-bd: rgba(217, 119, 6, 0.32);
  --rlg-prio-a-fg: #92400e;
  --rlg-prio-b-bg: rgba(37, 99, 235, 0.10);
  --rlg-prio-b-bd: rgba(37, 99, 235, 0.28);
  --rlg-prio-b-fg: #1d4ed8;
  --rlg-prio-c-bg: rgba(100, 116, 139, 0.11);
  --rlg-prio-c-bd: rgba(100, 116, 139, 0.26);
  --rlg-prio-c-fg: #475569;

  --rlg-star-fill: #d97706;
  --rlg-star-fg: #92400e;
  --rlg-star-bg: rgba(245, 158, 11, 0.08);
  --rlg-star-bd: rgba(217, 119, 6, 0.26);

  --rlg-mat-paper-bg: rgba(124, 58, 237, 0.10);
  --rlg-mat-paper-fg: #6d28d9;
  --rlg-mat-pending-bg: rgba(225, 29, 72, 0.10);
  --rlg-mat-pending-fg: #be123c;
  --rlg-mat-eng-bg: rgba(13, 148, 136, 0.10);
  --rlg-mat-eng-fg: #0f766e;

  --rlg-st-deep-bg: rgba(124, 58, 237, 0.10);
  --rlg-st-deep-fg: #6d28d9;
  --rlg-st-cited-bg: rgba(22, 163, 74, 0.12);
  --rlg-st-cited-fg: #15803d;
  --rlg-st-skimmed-bg: rgba(2, 132, 199, 0.10);
  --rlg-st-skimmed-fg: #0369a1;
  --rlg-st-dropped-bg: rgba(100, 116, 139, 0.13);
  --rlg-st-dropped-fg: #475569;

  --rlg-know-domain-bg: rgba(22, 163, 74, 0.12);
  --rlg-know-domain-fg: #15803d;
  --rlg-know-concept-bg: rgba(13, 148, 136, 0.10);
  --rlg-know-concept-fg: #0f766e;
  --rlg-know-extra-bg: rgba(37, 99, 235, 0.10);
  --rlg-know-extra-fg: #1d4ed8;

  --rlg-shadow-card: 0 1px 2px rgba(0, 0, 0, 0.04);

  container-type: inline-size;
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 14px;
  color: var(--text-normal);
  outline: none;
  box-sizing: border-box;
}
.rlg-wrap *, .rlg-wrap *::before, .rlg-wrap *::after {
  box-sizing: border-box;
}
.theme-dark .rlg-wrap {
  --rlg-accent-rgb: var(--interactive-accent-rgb, 127, 109, 242);
  --rlg-prio-a-bg: rgba(245, 158, 11, 0.18);
  --rlg-prio-a-bd: rgba(251, 191, 36, 0.38);
  --rlg-prio-a-fg: #fcd34d;
  --rlg-prio-b-bg: rgba(96, 165, 250, 0.18);
  --rlg-prio-b-bd: rgba(96, 165, 250, 0.36);
  --rlg-prio-b-fg: #93c5fd;
  --rlg-prio-c-bg: rgba(148, 163, 184, 0.16);
  --rlg-prio-c-bd: rgba(148, 163, 184, 0.30);
  --rlg-prio-c-fg: #cbd5e1;

  --rlg-star-fill: #fbbf24;
  --rlg-star-fg: #fde68a;
  --rlg-star-bg: rgba(245, 158, 11, 0.11);
  --rlg-star-bd: rgba(251, 191, 36, 0.30);

  --rlg-mat-paper-bg: rgba(139, 92, 246, 0.20);
  --rlg-mat-paper-fg: #c4b5fd;
  --rlg-mat-pending-bg: rgba(251, 113, 133, 0.18);
  --rlg-mat-pending-fg: #fda4af;
  --rlg-mat-eng-bg: rgba(20, 184, 166, 0.18);
  --rlg-mat-eng-fg: #5eead4;

  --rlg-st-deep-bg: rgba(139, 92, 246, 0.20);
  --rlg-st-deep-fg: #c4b5fd;
  --rlg-st-cited-bg: rgba(34, 197, 94, 0.20);
  --rlg-st-cited-fg: #86efac;
  --rlg-st-skimmed-bg: rgba(14, 165, 233, 0.20);
  --rlg-st-skimmed-fg: #7dd3fc;
  --rlg-st-dropped-bg: rgba(148, 163, 184, 0.20);
  --rlg-st-dropped-fg: #cbd5e1;

  --rlg-know-domain-bg: rgba(34, 197, 94, 0.20);
  --rlg-know-domain-fg: #86efac;
  --rlg-know-concept-bg: rgba(20, 184, 166, 0.20);
  --rlg-know-concept-fg: #5eead4;
  --rlg-know-extra-bg: rgba(96, 165, 250, 0.20);
  --rlg-know-extra-fg: #93c5fd;

  --rlg-shadow-card: 0 1px 3px rgba(0, 0, 0, 0.26);
}

/* Tier 1: Console Header (Title + Live 5-Tab Switch + Kbd Hint) */
.rlg-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 38px;
  flex-wrap: wrap;
}
.rlg-topbar-left {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 0;
  flex-wrap: wrap;
}
.rlg-title-group {
  display: flex;
  align-items: baseline;
  gap: 10px;
  white-space: nowrap;
}
.rlg-title {
  margin: 0 !important;
  font-size: 22px !important;
  font-weight: 700 !important;
  letter-spacing: -0.02em;
  color: var(--text-normal);
  line-height: 1.2 !important;
}
.rlg-subtitle {
  font-size: 13px;
  color: var(--text-muted);
  font-weight: 400;
}

/* Segmented Tabs (Live-Synced Faceted Counts) */
.rlg-tabs {
  display: inline-flex;
  align-items: stretch;
  height: 34px;
  border: 1px solid var(--background-modifier-border);
  border-radius: 8px;
  overflow: hidden;
  background: var(--background-secondary);
}
.rlg-wrap .rlg-tab {
  border: none !important;
  border-radius: 0 !important;
  background: transparent;
  color: var(--text-muted);
  padding: 0 13px !important;
  height: 100%;
  font-size: 13.5px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  cursor: pointer;
  box-shadow: none !important;
  font-family: inherit;
  transition: background 0.12s ease, color 0.12s ease;
}
.rlg-wrap .rlg-tab + .rlg-tab {
  border-left: 1px solid var(--background-modifier-border) !important;
}
.rlg-wrap .rlg-tab:hover:not(.is-active) {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-wrap .rlg-tab.is-active {
  background: var(--interactive-accent);
  color: var(--text-on-accent);
  font-weight: 600;
}
.rlg-wrap .rlg-tab.is-zero:not(.is-active) {
  opacity: 0.52;
}
.rlg-tab-cnt {
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  padding: 1px 6px;
  border-radius: 99px;
  background: var(--background-modifier-hover);
  color: var(--text-muted);
  line-height: 1.35;
}
.rlg-tabs.is-filtered .rlg-tab:not(.is-active):not(.is-zero) .rlg-tab-cnt {
  color: var(--text-accent);
  background: rgba(var(--rlg-accent-rgb), 0.11);
}
.rlg-wrap .rlg-tab.is-active .rlg-tab-cnt {
  background: rgba(255, 255, 255, 0.22);
  color: #ffffff;
}

.rlg-kbd-hint {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--text-faint);
  white-space: nowrap;
}
.rlg-kbd {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 20px;
  padding: 0 5px;
  border-radius: 4px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-secondary);
  font-family: var(--font-monospace);
  font-size: 11px;
  color: var(--text-muted);
}

/* Tier 2: Unified Filter & Search Bar */
.rlg-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  border: 1px solid var(--background-modifier-border);
  border-radius: 10px;
  background: var(--background-secondary);
  min-height: 48px;
  flex-wrap: nowrap;
}
.rlg-select-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
}
.rlg-wrap .rlg-select-wrap select.rlg-select {
  appearance: none !important;
  -webkit-appearance: none !important;
  height: 34px !important;
  padding: 0 28px 0 11px !important;
  margin: 0 !important;
  border-radius: 7px !important;
  border: 1px solid var(--background-modifier-border) !important;
  background: var(--background-modifier-form-field, var(--background-primary)) !important;
  background-image: none !important;
  color: var(--text-normal) !important;
  font-size: 13px !important;
  font-family: inherit !important;
  font-weight: 500;
  cursor: pointer;
  line-height: 32px !important;
  white-space: nowrap;
  max-width: 210px;
  box-shadow: none !important;
}
.rlg-wrap .rlg-select-wrap select.rlg-select.is-active-filter {
  border-color: rgba(var(--rlg-accent-rgb), 0.55) !important;
  background: rgba(var(--rlg-accent-rgb), 0.08) !important;
  color: var(--text-accent) !important;
  font-weight: 600;
}
.theme-dark .rlg-wrap .rlg-select-wrap select.rlg-select.is-active-filter {
  background: rgba(var(--rlg-accent-rgb), 0.16) !important;
  border-color: rgba(var(--rlg-accent-rgb), 0.58) !important;
}
.rlg-select-chev {
  position: absolute;
  right: 9px;
  pointer-events: none;
  color: var(--text-faint);
  display: inline-flex;
  align-items: center;
}
.rlg-select.is-active-filter + .rlg-select-chev {
  color: var(--text-accent);
}
.rlg-bar-sep {
  width: 1px;
  height: 20px;
  background: var(--background-modifier-border);
  margin: 0 2px;
  flex: 0 0 1px;
}

/* Search Box — Flex Container (Eliminates Icon Overlap Across All Obsidian Themes) */
.rlg-search-box {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 34px;
  flex: 1 1 220px;
  min-width: 170px;
  max-width: 360px;
  padding: 0 8px 0 11px;
  border-radius: 7px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-modifier-form-field, var(--background-primary));
  transition: border-color 0.12s ease;
}
.rlg-search-box:focus-within {
  border-color: var(--interactive-accent);
}
.rlg-search-ico {
  flex: 0 0 auto;
  color: var(--text-faint);
  display: inline-flex;
  align-items: center;
  pointer-events: none;
}
.rlg-wrap .rlg-search-box input.rlg-input {
  flex: 1 1 auto !important;
  min-width: 0 !important;
  width: 100% !important;
  height: 100% !important;
  border: none !important;
  outline: none !important;
  background: transparent !important;
  background-image: none !important;
  box-shadow: none !important;
  padding: 0 !important;
  margin: 0 !important;
  -webkit-appearance: none !important;
  appearance: none !important;
  color: var(--text-normal) !important;
  font-size: 13px !important;
  font-family: inherit !important;
}
.rlg-wrap .rlg-search-box input.rlg-input::placeholder {
  color: var(--text-faint);
}
.rlg-wrap .rlg-search-clear {
  flex: 0 0 auto;
  width: 20px;
  height: 20px;
  padding: 0 !important;
  border: none !important;
  border-radius: 50% !important;
  background: transparent;
  color: var(--text-faint);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: none !important;
}
.rlg-wrap .rlg-search-clear:hover {
  background: var(--background-modifier-hover);
  color: var(--text-normal);
}

/* Checkboxes */
.rlg-check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-muted);
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
  padding: 0 2px;
  flex: 0 0 auto;
}
.rlg-check input[type="checkbox"] {
  width: 15px;
  height: 15px;
  margin: 0;
  cursor: pointer;
  accent-color: var(--interactive-accent);
}

/* Right Filter Status & Reset */
.rlg-bar-right {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 auto;
}
.rlg-stats {
  display: inline-flex;
  align-items: center;
}
.rlg-scope-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 10px;
  border-radius: 7px;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  border: 1px solid rgba(var(--rlg-accent-rgb), 0.30);
  background: rgba(var(--rlg-accent-rgb), 0.08);
  color: var(--text-accent);
  font-weight: 500;
}
.theme-dark .rlg-scope-pill {
  background: rgba(var(--rlg-accent-rgb), 0.16);
  border-color: rgba(var(--rlg-accent-rgb), 0.38);
}
.rlg-scope-pill strong { font-weight: 700; }
.rlg-scope-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--interactive-accent);
  flex: 0 0 6px;
}
.rlg-summary-quiet {
  font-size: 12.5px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.rlg-summary-quiet strong {
  color: var(--text-normal);
  font-weight: 600;
}

.rlg-wrap .rlg-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px !important;
  border-radius: 6px !important;
  border: 1px solid var(--background-modifier-border) !important;
  background: var(--background-primary);
  color: var(--text-normal);
  font-size: 12.5px;
  font-weight: 500;
  font-family: inherit;
  white-space: nowrap;
  cursor: pointer;
  box-shadow: none !important;
}
.rlg-wrap .rlg-btn:hover:not(:disabled) {
  background: var(--background-modifier-hover);
}
.rlg-wrap .rlg-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}
.rlg-wrap .rlg-btn-reset {
  height: 32px;
  padding: 0 11px !important;
  font-size: 13px;
}
.rlg-wrap .rlg-btn-icon {
  width: 30px;
  padding: 0 !important;
}
.rlg-wrap .rlg-btn-back {
  background: rgba(var(--rlg-accent-rgb), 0.10);
  border-color: rgba(var(--rlg-accent-rgb), 0.32) !important;
  color: var(--text-accent);
  font-weight: 600;
}

/* Main Split Workspace (Equal-Height Dynamic Viewport Columns + Draggable Divider) */
.rlg-main {
  display: grid;
  grid-template-columns: var(--rlg-sidebar-col, minmax(340px, clamp(360px, 27%, 420px))) 12px minmax(0, 1fr);
  gap: 0;
  align-items: stretch;
}
.rlg-resizer {
  position: relative;
  cursor: col-resize;
  user-select: none;
  display: flex;
  align-items: center;
  justify-content: center;
  touch-action: none;
}
.rlg-resizer::before {
  content: "";
  width: 3px;
  height: 44px;
  border-radius: 999px;
  background: var(--background-modifier-border);
  opacity: 0.55;
  transition: background 0.14s ease, height 0.14s ease, opacity 0.14s ease;
}
.rlg-resizer:hover::before,
.rlg-resizer.is-dragging::before {
  background: var(--interactive-accent);
  height: 76px;
  opacity: 1;
}
.rlg-nav,
.rlg-reader {
  height: var(--rlg-pane-h, clamp(560px, calc(100vh - 188px), 1180px));
  min-height: 0;
}

/* Left Navigation Rail */
.rlg-nav {
  border: 1px solid var(--background-modifier-border);
  border-radius: 10px;
  background: var(--background-secondary);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.rlg-nav-subhd {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 13px 8px;
  border-bottom: 1px solid var(--background-modifier-border-subtle, var(--background-modifier-border));
  font-size: 12px;
  color: var(--text-muted);
}
.rlg-nav-subhd strong {
  color: var(--text-normal);
  font-weight: 600;
}
.rlg-nav-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px 9px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

/* Collapsible Domain Group Header */
.rlg-domain-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 9px;
  margin-top: 4px;
  border-radius: 7px;
  font-weight: 700;
  font-size: 13.5px;
  color: var(--text-normal);
  cursor: pointer;
  user-select: none;
}
.rlg-domain-hd:first-child { margin-top: 0; }
.rlg-domain-hd:hover { background: var(--background-modifier-hover); }
.rlg-domain-hd-l {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rlg-domain-chev {
  color: var(--text-faint);
  display: inline-flex;
  flex: 0 0 auto;
}
.rlg-cnt-chip {
  padding: 1px 7px;
  border-radius: 5px;
  font-size: 11.5px;
  line-height: 1.45;
  background: var(--background-primary);
  border: 1px solid var(--background-modifier-border);
  color: var(--text-muted);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  flex: 0 0 auto;
}

/* Literature Card (3-Row Structured Anatomy) */
.rlg-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px 12px;
  border-radius: 8px;
  cursor: pointer;
  border: 1px solid transparent;
  border-left: 3px solid transparent;
  background: transparent;
  transition: background 0.1s ease, border-color 0.1s ease;
}
.rlg-item.is-indented { margin-left: 10px; }
.rlg-item:hover { background: var(--background-modifier-hover); }
.rlg-item.is-selected {
  background: var(--background-primary);
  border-color: var(--background-modifier-border);
  border-left-color: var(--interactive-accent);
  box-shadow: var(--rlg-shadow-card);
}
.rlg-item-row1 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.rlg-item-badges {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
  min-width: 0;
}
.rlg-year {
  font-family: var(--font-monospace);
  font-size: 12px;
  color: var(--text-muted);
  font-variant-numeric: tabular-nums;
  flex: 0 0 auto;
}
.rlg-item-title {
  font-weight: 600;
  font-size: 14px;
  line-height: 1.42;
  color: var(--text-normal);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.rlg-item-row3 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}
.rlg-item-sub {
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}
.rlg-item-sub .mono {
  font-family: var(--font-monospace);
  font-size: 11.5px;
}
.rlg-doc-tags {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: 0 0 auto;
}
.rlg-res-tag {
  display: inline-flex;
  align-items: center;
  height: 19px;
  padding: 0 5px;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1;
  color: var(--text-muted);
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  white-space: nowrap;
}
.rlg-res-tag.is-warn {
  color: var(--rlg-mat-pending-fg);
  border-color: rgba(225, 29, 72, 0.32);
  background: var(--rlg-mat-pending-bg);
  font-weight: 500;
}
.theme-dark .rlg-res-tag.is-warn {
  border-color: rgba(251, 113, 133, 0.34);
}
.rlg-item-snippet {
  font-size: 11.5px;
  color: var(--text-muted);
  line-height: 1.4;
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

/* Semantic Pills (Priority, Rating, Material Type, Status, Knowledge) */
.rlg-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  height: 21px;
  padding: 0 7px;
  border-radius: 5px;
  font-size: 11.5px;
  line-height: 1;
  font-weight: 600;
  white-space: nowrap;
  border: 1px solid transparent;
  flex: 0 0 auto;
}
.rlg-pill-prio-a { background: var(--rlg-prio-a-bg); border-color: var(--rlg-prio-a-bd); color: var(--rlg-prio-a-fg); }
.rlg-pill-prio-b { background: var(--rlg-prio-b-bg); border-color: var(--rlg-prio-b-bd); color: var(--rlg-prio-b-fg); }
.rlg-pill-prio-c { background: var(--rlg-prio-c-bg); border-color: var(--rlg-prio-c-bd); color: var(--rlg-prio-c-fg); }
.rlg-pill-star {
  background: var(--rlg-star-bg);
  border-color: var(--rlg-star-bd);
  color: var(--rlg-star-fg);
  font-variant-numeric: tabular-nums;
  padding: 0 6px;
}
.rlg-pill-star svg { color: var(--rlg-star-fill); flex: 0 0 auto; }
.rlg-pill-paper { background: var(--rlg-mat-paper-bg); color: var(--rlg-mat-paper-fg); }
.rlg-pill-pending { background: var(--rlg-mat-pending-bg); color: var(--rlg-mat-pending-fg); }
.rlg-pill-eng { background: var(--rlg-mat-eng-bg); color: var(--rlg-mat-eng-fg); }
.rlg-pill-deep { background: var(--rlg-st-deep-bg); color: var(--rlg-st-deep-fg); }
.rlg-pill-cited { background: var(--rlg-st-cited-bg); color: var(--rlg-st-cited-fg); }
.rlg-pill-skimmed { background: var(--rlg-st-skimmed-bg); color: var(--rlg-st-skimmed-fg); }
.rlg-pill-dropped { background: var(--rlg-st-dropped-bg); color: var(--rlg-st-dropped-fg); }
.rlg-pill-domain { background: var(--rlg-know-domain-bg); color: var(--rlg-know-domain-fg); }
.rlg-pill-concept { background: var(--rlg-know-concept-bg); color: var(--rlg-know-concept-fg); }
.rlg-pill-extra { background: var(--rlg-know-extra-bg); color: var(--rlg-know-extra-fg); }

/* Right Reader Pane (Pinned 2-Row Header + Scrollable Note Body) */
.rlg-reader {
  border: 1px solid var(--background-modifier-border);
  border-radius: 10px;
  background: var(--background-primary);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.rlg-reader-hd {
  flex: 0 0 auto;
  background: var(--background-secondary);
  border-bottom: 1px solid var(--background-modifier-border);
}
.rlg-hd-row1 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 11px 18px;
}
.rlg-hd-meta, .rlg-hd-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.rlg-hd-meta .rlg-pill {
  height: 24px;
  font-size: 12px;
  padding: 0 8px;
}
.rlg-meta-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 24px;
  padding: 0 8px;
  border-radius: 6px;
  font-size: 12px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-muted);
  white-space: nowrap;
}
.rlg-meta-chip.is-mono {
  font-family: var(--font-monospace);
  font-size: 11.5px;
}
.rlg-meta-chip.is-click { cursor: pointer; }
.rlg-meta-chip.is-click:hover {
  background: var(--background-modifier-hover);
  color: var(--text-normal);
  border-color: var(--interactive-accent);
}
.rlg-meta-chip.is-domain {
  background: rgba(var(--rlg-accent-rgb), 0.08);
  border-color: rgba(var(--rlg-accent-rgb), 0.28);
  color: var(--text-accent);
  font-weight: 500;
}
.theme-dark .rlg-meta-chip.is-domain {
  background: rgba(var(--rlg-accent-rgb), 0.16);
  border-color: rgba(var(--rlg-accent-rgb), 0.36);
}
.rlg-hd-sep {
  width: 1px;
  height: 18px;
  background: var(--background-modifier-border);
  margin: 0 2px;
}

/* Sticky Row 2: 5-Slot Role Switcher */
.rlg-hd-row2 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 18px;
  border-top: 1px solid var(--background-modifier-border-subtle, var(--background-modifier-border));
  background: var(--background-primary);
}
.rlg-role-tabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.rlg-wrap .rlg-role-tab {
  height: 30px;
  padding: 0 13px !important;
  border-radius: 6px !important;
  border: 1px solid transparent !important;
  background: transparent;
  color: var(--text-muted);
  font-size: 13px;
  font-weight: 500;
  font-family: inherit;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
  cursor: pointer;
  box-shadow: none !important;
}
.rlg-wrap .rlg-role-tab:hover:not(:disabled) {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-wrap .rlg-role-tab.is-active {
  color: var(--text-accent);
  font-weight: 600;
  background: rgba(var(--rlg-accent-rgb), 0.10);
  border-color: rgba(var(--rlg-accent-rgb), 0.32) !important;
}
.theme-dark .rlg-wrap .rlg-role-tab.is-active {
  background: rgba(var(--rlg-accent-rgb), 0.18);
  border-color: rgba(var(--rlg-accent-rgb), 0.42) !important;
}
.rlg-wrap .rlg-role-tab:disabled,
.rlg-wrap .rlg-role-tab.is-disabled {
  border: 1px dashed var(--background-modifier-border) !important;
  color: var(--text-faint);
  opacity: 0.68;
  cursor: not-allowed;
  background: transparent;
}
.theme-dark .rlg-wrap .rlg-role-tab:disabled,
.theme-dark .rlg-wrap .rlg-role-tab.is-disabled {
  border-color: #4c4e55 !important;
  color: #8f96a0;
  opacity: 0.74;
}
.rlg-role-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--text-faint);
  white-space: nowrap;
}
.rlg-role-hint.is-warn { color: var(--rlg-mat-pending-fg); font-weight: 500; }

/* Reader Scroll Body (Resets Font Size to Obsidian Text Scale) */
.rlg-reader-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}
.rlg-reader-body {
  padding: 22px 34px 36px;
  font-size: var(--rlg-reader-fs, var(--font-text-size, 15.5px));
  line-height: 1.72;
  color: var(--text-normal);
  overflow-x: auto;
}
.rlg-reader-body h1 {
  margin-top: 0.1em;
  font-size: 1.4em;
  line-height: 1.35;
}
.rlg-reader-body h2 {
  margin-top: 1.2em;
  font-size: 1.14em;
  border-bottom: 1px solid var(--background-modifier-border-subtle, var(--background-modifier-border));
  padding-bottom: 5px;
}
.rlg-reader-body table { max-width: 100%; }
.rlg-reader-body img { max-width: 100%; height: auto; border-radius: 6px; }
.rlg-chunk-deferred {
  content-visibility: auto;
  contain-intrinsic-size: auto 380px;
}
.rlg-loading, .rlg-stream-hint {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  margin: 8px 0;
  border-radius: 6px;
  font-size: 12.5px;
  color: var(--text-muted);
  background: var(--background-secondary);
  border: 1px solid var(--background-modifier-border);
}
.rlg-empty {
  padding: 40px 18px;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.65;
}

/* Topbar Right Group + Visual Customize Settings Drawer */
.rlg-topbar-right {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex: 0 0 auto;
}
.rlg-wrap .rlg-btn-settings {
  height: 32px;
  padding: 0 11px !important;
  font-size: 12.5px;
}
.rlg-wrap .rlg-btn-settings.is-open {
  background: rgba(var(--rlg-accent-rgb), 0.12);
  border-color: rgba(var(--rlg-accent-rgb), 0.36) !important;
  color: var(--text-accent);
  font-weight: 600;
}
.rlg-settings-panel {
  border: 1px solid var(--background-modifier-border);
  border-radius: 10px;
  background: var(--background-secondary);
  padding: 13px 16px 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  box-shadow: var(--rlg-shadow-card);
}
.rlg-settings-panel.is-hidden {
  display: none;
}
.rlg-settings-hd {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--background-modifier-border-subtle, var(--background-modifier-border));
}
.rlg-settings-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--text-normal);
  display: inline-flex;
  align-items: center;
  gap: 7px;
}
.rlg-settings-hint {
  font-size: 12px;
  font-weight: 400;
  color: var(--text-muted);
}
.rlg-settings-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.rlg-settings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
  gap: 10px 14px;
}
.rlg-setting-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}
.rlg-setting-label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.rlg-wrap .rlg-setting-select,
.rlg-wrap .rlg-setting-input {
  height: 30px !important;
  padding: 0 9px !important;
  border-radius: 6px !important;
  border: 1px solid var(--background-modifier-border) !important;
  background: var(--background-primary) !important;
  color: var(--text-normal) !important;
  font-size: 12.5px !important;
  font-family: inherit !important;
  width: 100%;
  box-shadow: none !important;
}
.rlg-wrap .rlg-setting-input {
  font-family: var(--font-monospace) !important;
  font-size: 12px !important;
}
.rlg-setting-range {
  width: 100%;
  accent-color: var(--interactive-accent);
  cursor: pointer;
  margin: 4px 0;
}
.rlg-settings-section-title {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--text-muted);
  margin-bottom: 6px;
}
.rlg-toggle-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 7px 10px;
}
.rlg-toggle-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  font-size: 12px;
  color: var(--text-normal);
  cursor: pointer;
  user-select: none;
}
.rlg-toggle-pill:hover {
  border-color: var(--interactive-accent);
}
.rlg-toggle-pill input[type="checkbox"] {
  width: 13px;
  height: 13px;
  margin: 0;
  accent-color: var(--interactive-accent);
  cursor: pointer;
}
.rlg-dir-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(150px, 1fr)) auto;
  gap: 8px 10px;
  align-items: end;
}
.rlg-wrap .rlg-btn-apply-dirs {
  height: 30px;
  padding: 0 12px !important;
  background: rgba(var(--rlg-accent-rgb), 0.12);
  border-color: rgba(var(--rlg-accent-rgb), 0.36) !important;
  color: var(--text-accent);
  font-weight: 600;
}

/* Compact Density Mode */
.rlg-wrap.is-compact .rlg-nav-list {
  gap: 2px;
  padding: 6px 7px 10px;
}
.rlg-wrap.is-compact .rlg-item {
  padding: 6px 9px;
  gap: 3px;
}
.rlg-wrap.is-compact .rlg-item-title {
  font-size: 13px;
  line-height: 1.32;
}
.rlg-wrap.is-compact .rlg-item-row3 {
  font-size: 11px;
}
.rlg-wrap.is-compact .rlg-domain-hd {
  padding: 5px 8px;
  font-size: 12.5px;
}

/* Responsive Container Breakpoints */
@container (max-width: 1160px) {
  .rlg-kbd-hint { display: none; }
  .rlg-bar { flex-wrap: wrap; }
  .rlg-bar-sep { display: none; }
  .rlg-main { grid-template-columns: var(--rlg-sidebar-col, minmax(300px, 340px)) 12px minmax(0, 1fr); }
  .rlg-dir-row { grid-template-columns: repeat(2, minmax(140px, 1fr)); }
}
@container (max-width: 860px) {
  .rlg-main { grid-template-columns: 1fr; gap: 12px; }
  .rlg-resizer { display: none; }
  .rlg-nav { height: auto; max-height: 44vh; }
  .rlg-reader { height: auto; min-height: 55vh; max-height: 76vh; }
  .rlg-dir-row { grid-template-columns: 1fr; }
}
@media (max-width: 860px) {
  .rlg-main { grid-template-columns: 1fr; }
  .rlg-resizer { display: none; }
}
`;

// 7. Build Two-Tier Header + Main Split DOM Skeleton
const wrap = root.createDiv({ cls: "rlg-wrap" });
wrap.tabIndex = 0;

// Tier 1: Title + Subtitle + 5 Segmented Tabs + Kbd Hint + Customize Button
const topbar = wrap.createDiv({ cls: "rlg-topbar" });
const topbarLeft = topbar.createDiv({ cls: "rlg-topbar-left" });
const titleGroup = topbarLeft.createDiv({ cls: "rlg-title-group" });
titleGroup.createEl("h1", { text: "论文控制台", cls: "rlg-title" });
const subtitleEl = titleGroup.createSpan({
  text: IS_DUAL_MODE ? "双维索引 · 页内切换" : "单篇三文档 · 页内切换",
  cls: "rlg-subtitle",
});

const tabBox = topbarLeft.createDiv({ cls: "rlg-tabs" });
let tabButtons = {};
let tabCountEls = {};
function rebuildTabButtons() {
  tabBox.empty();
  tabButtons = {};
  tabCountEls = {};
  for (const spec of TAB_SPEC) {
    const btn = tabBox.createEl("button", { cls: "rlg-tab", attr: { type: "button", "data-tab": spec.key } });
    btn.createSpan({ text: spec.label });
    const cntSpan = btn.createSpan({ text: "0", cls: "rlg-tab-cnt" });
    btn.addEventListener("click", () => {
      state.tab = spec.key;
      saveState();
      refresh();
    });
    tabButtons[spec.key] = btn;
    tabCountEls[spec.key] = cntSpan;
  }
}
rebuildTabButtons();

const topbarRight = topbar.createDiv({ cls: "rlg-topbar-right" });
const kbdHint = topbarRight.createDiv({ cls: "rlg-kbd-hint" });
function updateHeaderMeta() {
  subtitleEl.textContent = IS_DUAL_MODE ? "双维索引 · 页内切换" : "单篇三文档 · 页内切换";
  kbdHint.innerHTML = `<span class="rlg-kbd">↑</span><span class="rlg-kbd">↓</span><span>切篇</span><span style="opacity:.45">·</span><span class="rlg-kbd">Alt</span>+<span class="rlg-kbd">1-${ROLE_DEFS.length}</span><span>切视角</span>`;
  kbdHint.style.display = prefs.showKbdHint ? "" : "none";
}
updateHeaderMeta();

const settingsToggleBtn = topbarRight.createEl("button", {
  cls: "rlg-btn rlg-btn-settings",
  attr: { type: "button", "data-action": "toggle-settings", "aria-expanded": "false" },
});
settingsToggleBtn.innerHTML = `${ICONS.settings}<span>自定义</span>`;
settingsToggleBtn.title = "自由调整看板布局、宽度、显示字段与默认排序（自动记住偏好）";

// Tier 2: Unified Filter & Search Bar
const bar = wrap.createDiv({ cls: "rlg-bar" });

function makeSelect(options, initialValue, onChange) {
  const sWrap = bar.createDiv({ cls: "rlg-select-wrap" });
  const sel = sWrap.createEl("select", { cls: "rlg-select" });
  for (const [val, txt] of options) sel.createEl("option", { value: val, text: txt });
  sel.value = initialValue;
  const chev = sWrap.createSpan({ cls: "rlg-select-chev", attr: { "aria-hidden": "true" } });
  chev.innerHTML = ICONS.chevDown;
  sel.addEventListener("change", () => onChange(sel.value));
  return { wrap: sWrap, sel };
}

const { wrap: domainWrap, sel: domainSel } = makeSelect(
  [["全部", "全部方向"], ...DOMAINS.map(d => [d, d])],
  state.domain,
  (v) => { state.domain = v; saveState(); refresh(); },
);
domainSel.dataset.filter = "domain";

const { wrap: prioWrap, sel: prioSel } = makeSelect(
  [
    ["全部", "全部契合度"],
    ["A", "A 级核心"],
    ["B", "B 级参考"],
    ["C", "C 级了解"],
    ["NONE", "未评级"],
  ],
  state.priority,
  (v) => { state.priority = v; saveState(); refresh(); },
);
prioSel.dataset.filter = "priority";

const { wrap: yearWrap, sel: yearSel } = makeSelect(
  [["全部", "全部年份"], ...YEARS.map(y => [y, `${y} 年`])],
  state.year,
  (v) => { state.year = v; saveState(); refresh(); },
);
yearSel.dataset.filter = "year";

const { wrap: sortWrap, sel: sortSel } = makeSelect(
  [
    ["default", SORT_LABELS.default],
    ["priority", SORT_LABELS.priority],
    ["rating", SORT_LABELS.rating],
    ["year", SORT_LABELS.year],
  ],
  state.sort,
  (v) => { state.sort = v; saveState(); refresh(); },
);
sortSel.dataset.filter = "sort";

bar.createSpan({ cls: "rlg-bar-sep" });

// Bulletproof Flex Search Box + Inline Clear Button
const searchBox = bar.createDiv({ cls: "rlg-search-box" });
const searchIco = searchBox.createSpan({ cls: "rlg-search-ico", attr: { "aria-hidden": "true" } });
searchIco.innerHTML = ICONS.search;
const searchInput = searchBox.createEl("input", {
  cls: "rlg-input",
  type: "text",
  placeholder: "搜标题 / 作者 / Key…",
  value: state.query,
  attr: { autocomplete: "off", spellcheck: "false" },
});
const searchClearBtn = searchBox.createEl("button", {
  cls: "rlg-search-clear",
  attr: { type: "button", title: "清空搜索", "aria-label": "清空搜索" },
});
searchClearBtn.innerHTML = ICONS.x;
searchClearBtn.style.display = state.query ? "" : "none";

let searchTimer = null;
searchInput.addEventListener("input", () => {
  searchClearBtn.style.display = searchInput.value ? "" : "none";
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    state.query = searchInput.value.trim();
    saveState();
    refresh();
  }, 150);
});
searchClearBtn.addEventListener("click", () => {
  clearTimeout(searchTimer);
  searchInput.value = "";
  searchClearBtn.style.display = "none";
  state.query = "";
  saveState();
  refresh();
  searchInput.focus?.();
});
searchInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    clearTimeout(searchTimer);
    state.query = searchInput.value.trim();
    saveState();
    refresh();
  } else if (e.key === "Escape" && searchInput.value) {
    e.preventDefault();
    clearTimeout(searchTimer);
    searchInput.value = "";
    searchClearBtn.style.display = "none";
    state.query = "";
    saveState();
    refresh();
  }
});

const bodyLbl = bar.createEl("label", { cls: "rlg-check" });
const bodyChk = bodyLbl.createEl("input", { type: "checkbox" });
bodyChk.checked = state.searchBody;
bodyChk.dataset.filter = "searchBody";
bodyLbl.createSpan({ text: "搜正文" });
bodyChk.addEventListener("change", () => {
  state.searchBody = bodyChk.checked;
  saveState();
  refresh();
});

const fulltextLbl = bar.createEl("label", { cls: "rlg-check" });
const fulltextChk = fulltextLbl.createEl("input", { type: "checkbox" });
fulltextChk.checked = state.onlyFulltext;
fulltextChk.dataset.filter = "onlyFulltext";
fulltextLbl.createSpan({ text: "仅含全文" });
fulltextChk.addEventListener("change", () => {
  state.onlyFulltext = fulltextChk.checked;
  saveState();
  refresh();
});

const barRight = bar.createDiv({ cls: "rlg-bar-right" });
const statsBox = barRight.createDiv({ cls: "rlg-stats" });
const resetBtn = barRight.createEl("button", { cls: "rlg-btn rlg-btn-reset", attr: { type: "button" } });
resetBtn.innerHTML = `${ICONS.reset}<span>重置</span>`;
resetBtn.style.display = "none";

function applyResetControls() {
  state.tab = "全部";
  state.domain = "全部";
  state.priority = "全部";
  state.year = "全部";
  state.sort = prefs.defaultSort || "default";
  state.onlyFulltext = false;
  state.query = "";
  domainSel.value = "全部";
  prioSel.value = "全部";
  yearSel.value = "全部";
  sortSel.value = state.sort;
  fulltextChk.checked = false;
  searchInput.value = "";
  searchClearBtn.style.display = "none";
}

function rebuildFilterSelectOptions() {
  domainSel.empty?.();
  if (!domainSel.empty) domainSel.innerHTML = "";
  for (const [val, txt] of [["全部", "全部方向"], ...DOMAINS.map(d => [d, d])]) {
    domainSel.createEl("option", { value: val, text: txt });
  }
  if (!DOMAINS.includes(state.domain)) state.domain = "全部";
  domainSel.value = state.domain;

  yearSel.empty?.();
  if (!yearSel.empty) yearSel.innerHTML = "";
  for (const [val, txt] of [["全部", "全部年份"], ...YEARS.map(y => [y, `${y} 年`])]) {
    yearSel.createEl("option", { value: val, text: txt });
  }
  if (!YEARS.includes(state.year)) state.year = "全部";
  yearSel.value = state.year;
}

resetBtn.addEventListener("click", () => {
  clearTimeout(searchTimer);
  applyResetControls();
  state.history = [];
  saveState();
  refresh();
});

// Collapsible Visual Customize Settings Drawer (freely adjust layout, width, fields & folders)
const settingsPanel = wrap.createDiv({ cls: "rlg-settings-panel is-hidden", attr: { "data-panel": "settings" } });
let settingsOpen = false;
function setSettingsOpen(open) {
  settingsOpen = Boolean(open);
  settingsPanel.classList.toggle("is-hidden", !settingsOpen);
  settingsToggleBtn.classList.toggle("is-open", settingsOpen);
  settingsToggleBtn.setAttribute("aria-expanded", settingsOpen ? "true" : "false");
  updatePaneHeight();
}
settingsToggleBtn.addEventListener("click", () => setSettingsOpen(!settingsOpen));

const sHd = settingsPanel.createDiv({ cls: "rlg-settings-hd" });
const sTitle = sHd.createDiv({ cls: "rlg-settings-title" });
sTitle.innerHTML = `${ICONS.settings}<span>自定义看板（即时生效 · 本地自动记住）</span>`;
const sActions = sHd.createDiv({ cls: "rlg-settings-actions" });
const sResetBtn = sActions.createEl("button", {
  cls: "rlg-btn",
  text: "恢复默认",
  attr: { type: "button", "data-setting-action": "reset-prefs" },
});
const sCloseBtn = sActions.createEl("button", {
  cls: "rlg-btn",
  text: "收起",
  attr: { type: "button", "data-setting-action": "close-settings" },
});
sCloseBtn.addEventListener("click", () => setSettingsOpen(false));

const sGrid = settingsPanel.createDiv({ cls: "rlg-settings-grid" });
const settingControls = {};

function addSettingSelect(key, label, options, onSelectChange) {
  const field = sGrid.createDiv({ cls: "rlg-setting-field" });
  field.createDiv({ cls: "rlg-setting-label", text: label });
  const sel = field.createEl("select", { cls: "rlg-setting-select", attr: { "data-setting": key } });
  for (const [val, txt] of options) sel.createEl("option", { value: val, text: txt });
  sel.value = String(prefs[key]);
  sel.addEventListener("change", () => onSelectChange(sel.value));
  settingControls[key] = sel;
  return sel;
}

function applyVisualPrefs() {
  const maxW = prefs.maxWidth === "full" ? "100%" : `min(${prefs.maxWidth}px, 100%)`;
  wrap.style.setProperty("--rlg-console-max-w", maxW);
  const host = typeof root.closest === "function" ? root.closest(".rlg-paper-console-wide") : null;
  if (host && host.style) host.style.setProperty("--rlg-console-max-w", maxW);
  if (prefs.sidebarWidth >= 260 && prefs.sidebarWidth <= 560) {
    wrap.style.setProperty("--rlg-sidebar-col", `${prefs.sidebarWidth}px`);
  } else {
    wrap.style.removeProperty("--rlg-sidebar-col");
  }
  if (prefs.readerFontSize && prefs.readerFontSize !== "auto") {
    wrap.style.setProperty("--rlg-reader-fs", `${prefs.readerFontSize}px`);
  } else {
    wrap.style.removeProperty("--rlg-reader-fs");
  }
  wrap.classList.toggle("is-compact", prefs.density === "compact");
  updateHeaderMeta();
  if (sidebarWidthValEl) {
    sidebarWidthValEl.textContent = prefs.sidebarWidth ? `${prefs.sidebarWidth}px` : "自适应";
  }
  if (settingControls.sidebarWidth) {
    settingControls.sidebarWidth.value = String(prefs.sidebarWidth || 380);
  }
}

addSettingSelect("layoutMode", "目录分类模式", [
  ["auto", "自动识别（推荐）"],
  ["flat", "扁平模式（精读/速览/组会）"],
  ["dual", "双维模式（学术/待全文/工程）"],
], (v) => {
  prefs.layoutMode = v;
  savePrefs();
  recomputeLayoutDerived();
  if (!VALID_TABS.has(state.tab)) state.tab = "全部";
  rebuildTabButtons();
  applyVisualPrefs();
  saveState();
  refresh(true);
});

addSettingSelect("roleSlots", "视角切换栏", [
  ["auto", "自动（3/5 视角）"],
  ["core", "精简三视角（速览/精读/组会）"],
  ["all", "完整五视角（含原文/译文）"],
], (v) => {
  prefs.roleSlots = v;
  savePrefs();
  recomputeLayoutDerived();
  applyVisualPrefs();
  refresh(true);
});

addSettingSelect("navStyle", "左侧列表分组", [
  ["auto", "智能（全览分组 · 筛选平铺）"],
  ["tree", "按方向折叠树"],
  ["flat", "始终平铺卡片"],
], (v) => {
  prefs.navStyle = v;
  savePrefs();
  refresh(true);
});

addSettingSelect("maxWidth", "页面最大宽度", [
  ["1280", "标准 1280px"],
  ["1480", "宽屏 1480px（默认）"],
  ["1680", "超宽 1680px"],
  ["full", "满屏 100%"],
], (v) => {
  prefs.maxWidth = v;
  savePrefs();
  applyVisualPrefs();
  updatePaneHeight();
});

const swField = sGrid.createDiv({ cls: "rlg-setting-field" });
const swLbl = swField.createDiv({ cls: "rlg-setting-label" });
swLbl.createSpan({ text: "左侧栏宽度（也可拖拽分栏）" });
const sidebarWidthValEl = swLbl.createSpan({ text: prefs.sidebarWidth ? `${prefs.sidebarWidth}px` : "自适应" });
const swSlider = swField.createEl("input", {
  cls: "rlg-setting-range",
  type: "range",
  attr: { min: "260", max: "560", step: "10", "data-setting": "sidebarWidth" },
});
swSlider.value = String(prefs.sidebarWidth || 380);
swSlider.addEventListener("input", () => {
  prefs.sidebarWidth = Number(swSlider.value) || 380;
  savePrefs();
  applyVisualPrefs();
});
settingControls.sidebarWidth = swSlider;

addSettingSelect("density", "卡片信息密度", [
  ["comfortable", "舒适（默认）"],
  ["compact", "紧凑（一屏显示更多）"],
], (v) => {
  prefs.density = v;
  savePrefs();
  applyVisualPrefs();
});

addSettingSelect("readerFontSize", "正文阅读字号", [
  ["auto", "跟随 Obsidian 主题"],
  ["14", "小号 14px"],
  ["15.5", "标准 15.5px"],
  ["17", "大号 17px"],
], (v) => {
  prefs.readerFontSize = v;
  savePrefs();
  applyVisualPrefs();
});

addSettingSelect("defaultRole", "默认打开视角", [
  ["notes", "精读 (_Notes)"],
  ["brief", "速览 (_Brief)"],
  ["advisorQa", "组会 (_AdvisorQA)"],
], (v) => {
  prefs.defaultRole = v;
  state.role = v;
  savePrefs();
  saveState();
  renderReader(false);
});

addSettingSelect("defaultSort", "默认排序方式", [
  ["default", "默认（年份 + 日期）"],
  ["priority", "按契合度 (A → C)"],
  ["rating", "按评分 (5★ → 1★)"],
  ["year", "按年份 (新 → 旧)"],
], (v) => {
  prefs.defaultSort = v;
  state.sort = v;
  sortSel.value = v;
  savePrefs();
  saveState();
  refresh(true);
});

const toggleSec = settingsPanel.createDiv({ cls: "rlg-settings-sec" });
toggleSec.createDiv({ cls: "rlg-settings-section-title", text: "自由开关显示字段与按钮" });
const toggleGrid = toggleSec.createDiv({ cls: "rlg-toggle-grid" });
const TOGGLE_DEFS = [
  ["showPriority", "A/B/C 契合度"],
  ["showRating", "★ 评分徽章"],
  ["showStatus", "状态/分类标签"],
  ["showYear", "卡片年份"],
  ["showVenue", "期刊/会议"],
  ["showKey", "Citekey / Zotero Key"],
  ["showDocTags", "右下角角色标签"],
  ["showPdfBtn", "顶栏 PDF 按钮"],
  ["showZoteroBtn", "顶栏 Zotero 按钮"],
  ["showKbdHint", "顶部快捷键提示"],
];
for (const [key, text] of TOGGLE_DEFS) {
  const lbl = toggleGrid.createEl("label", { cls: "rlg-toggle-pill" });
  const chk = lbl.createEl("input", { type: "checkbox", attr: { "data-setting-toggle": key } });
  chk.checked = Boolean(prefs[key]);
  lbl.createSpan({ text });
  chk.addEventListener("change", () => {
    prefs[key] = chk.checked;
    savePrefs();
    applyVisualPrefs();
    refresh(true);
  });
  settingControls[key] = chk;
}

const dirSec = settingsPanel.createDiv({ cls: "rlg-settings-sec" });
dirSec.createDiv({ cls: "rlg-settings-section-title", text: "自定义目录路径（与 obsidian.config.local.json 对应，修改后点「应用目录」实时重建索引）" });
const dirRow = dirSec.createDiv({ cls: "rlg-dir-row" });
function addDirInput(key, label) {
  const field = dirRow.createDiv({ cls: "rlg-setting-field" });
  field.createDiv({ cls: "rlg-setting-label", text: label });
  const inp = field.createEl("input", {
    cls: "rlg-setting-input",
    type: "text",
    value: prefs[key],
    attr: { "data-setting-dir": key, spellcheck: "false" },
  });
  settingControls[key] = inp;
  return inp;
}
const notesDirInp = addDirInput("notesDir", "论文笔记目录 (Notes)");
const domainsDirInp = addDirInput("domainsDir", "领域地图目录 (Domains)");
const conceptsDirInp = addDirInput("conceptsDir", "概念词卡目录 (Concepts)");
const applyDirsBtn = dirRow.createEl("button", {
  cls: "rlg-btn rlg-btn-apply-dirs",
  text: "应用目录",
  attr: { type: "button", "data-setting-action": "apply-dirs" },
});
applyDirsBtn.addEventListener("click", () => {
  prefs.notesDir = sanitizeDirPath(notesDirInp.value, DEFAULT_PREFS.notesDir);
  prefs.domainsDir = sanitizeDirPath(domainsDirInp.value, DEFAULT_PREFS.domainsDir);
  prefs.conceptsDir = sanitizeDirPath(conceptsDirInp.value, DEFAULT_PREFS.conceptsDir);
  notesDirInp.value = prefs.notesDir;
  domainsDirInp.value = prefs.domainsDir;
  conceptsDirInp.value = prefs.conceptsDir;
  savePrefs();
  rebuildVaultIndex();
  if (!VALID_TABS.has(state.tab)) state.tab = "全部";
  if (!ENTITY_BY_ID.has(state.selectedId)) {
    state.selectedId = PAPER_ITEMS[0]?.id || KNOW_ITEMS[0]?.id || "";
  }
  rebuildTabButtons();
  rebuildFilterSelectOptions();
  applyVisualPrefs();
  saveState();
  refresh(false);
});

sResetBtn.addEventListener("click", () => {
  Object.assign(prefs, DEFAULT_PREFS);
  savePrefs();
  for (const key of ["layoutMode", "roleSlots", "navStyle", "maxWidth", "density", "readerFontSize", "defaultRole", "defaultSort"]) {
    if (settingControls[key]) settingControls[key].value = String(prefs[key]);
  }
  for (const [key] of TOGGLE_DEFS) {
    if (settingControls[key]) settingControls[key].checked = Boolean(prefs[key]);
  }
  notesDirInp.value = prefs.notesDir;
  domainsDirInp.value = prefs.domainsDir;
  conceptsDirInp.value = prefs.conceptsDir;
  rebuildVaultIndex();
  state.tab = VALID_TABS.has(state.tab) ? state.tab : "全部";
  state.sort = prefs.defaultSort;
  sortSel.value = state.sort;
  state.role = prefs.defaultRole;
  if (!ENTITY_BY_ID.has(state.selectedId)) {
    state.selectedId = PAPER_ITEMS[0]?.id || KNOW_ITEMS[0]?.id || "";
  }
  rebuildTabButtons();
  rebuildFilterSelectOptions();
  applyVisualPrefs();
  saveState();
  refresh(false);
});

// Main 2-column split workspace + draggable column divider
const main = wrap.createDiv({ cls: "rlg-main" });
const navEl = main.createDiv({ cls: "rlg-nav" });
const resizerEl = main.createDiv({
  cls: "rlg-resizer",
  attr: { role: "separator", "aria-orientation": "vertical", title: "拖拽调整左侧栏宽度（双击恢复默认）" },
});
const readerEl = main.createDiv({ cls: "rlg-reader" });
const readerHd = readerEl.createDiv({ cls: "rlg-reader-hd" });
const readerScroll = readerEl.createDiv({ cls: "rlg-reader-scroll" });
const readerBody = readerScroll.createDiv({ cls: "rlg-reader-body" });

let dragActive = false;
let dragStartX = 0;
let dragStartW = 380;
function onResizerMove(e) {
  if (!dragActive) return;
  const nextW = Math.max(260, Math.min(560, Math.round(dragStartW + (e.clientX - dragStartX))));
  prefs.sidebarWidth = nextW;
  applyVisualPrefs();
}
function onResizerUp() {
  if (!dragActive) return;
  dragActive = false;
  resizerEl.classList.remove("is-dragging");
  savePrefs();
}
resizerEl.addEventListener("mousedown", (e) => {
  e.preventDefault?.();
  dragActive = true;
  dragStartX = e.clientX || 0;
  dragStartW = navEl.getBoundingClientRect?.().width || prefs.sidebarWidth || 380;
  resizerEl.classList.add("is-dragging");
});
resizerEl.addEventListener("dblclick", () => {
  prefs.sidebarWidth = 0;
  savePrefs();
  applyVisualPrefs();
});
if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
  window.addEventListener("mousemove", onResizerMove);
  window.addEventListener("mouseup", onResizerUp);
  dv.component?.register?.(() => {
    window.removeEventListener("mousemove", onResizerMove);
    window.removeEventListener("mouseup", onResizerUp);
  });
}

applyVisualPrefs();

readerScroll.addEventListener("scroll", () => {
  const ent = ENTITY_BY_ID.get(state.selectedId);
  const fpath = activeFilePath(ent, state.role);
  if (fpath) {
    state.scrollKey = fpath;
    state.scrollTop = readerScroll.scrollTop;
    saveState();
  }
});

// Dynamic Viewport Pane Height (lazily binds ResizeObserver once Dataview mounts root)
let heightRoBound = false;
let windowResizeBound = false;
function ensureHeightObservers(pv) {
  if (!heightRoBound && pv && typeof ResizeObserver === "function") {
    heightRoBound = true;
    const ro = new ResizeObserver(updatePaneHeight);
    ro.observe(pv);
    ro.observe(topbar);
    ro.observe(bar);
    ro.observe(settingsPanel);
    dv.component?.register?.(() => ro.disconnect());
  }
  if (!windowResizeBound && typeof window !== "undefined" && typeof window.addEventListener === "function") {
    windowResizeBound = true;
    window.addEventListener("resize", updatePaneHeight);
    dv.component?.register?.(() => window.removeEventListener("resize", updatePaneHeight));
  }
}

function updatePaneHeight() {
  const pv = typeof root.closest === "function" ? root.closest(".markdown-preview-view") : null;
  const maxW = prefs.maxWidth === "full" ? "100%" : `min(${prefs.maxWidth}px, 100%)`;
  if (pv && pv.style) pv.style.setProperty("--rlg-console-max-w", maxW);
  ensureHeightObservers(pv);
  let avail = 0;
  if (pv && typeof pv.getBoundingClientRect === "function" && typeof main.getBoundingClientRect === "function") {
    const pvRect = pv.getBoundingClientRect();
    const mainRect = main.getBoundingClientRect();
    const pvStyle = typeof getComputedStyle === "function" ? getComputedStyle(pv) : null;
    const padB = pvStyle ? (parseFloat(pvStyle.paddingBottom) || 0) : 14;
    if (pvRect.height > 0 && mainRect.top > 0) {
      const contentAboveMain = (mainRect.top - pvRect.top) + (pv.scrollTop || 0);
      avail = Math.floor((pv.clientHeight || pvRect.height) - contentAboveMain - padB - 4);
    }
  }
  if (!avail) {
    const viewH = pv && pv.clientHeight ? pv.clientHeight : (typeof window !== "undefined" && window.innerHeight ? window.innerHeight : 900);
    const pvStyle = pv && typeof getComputedStyle === "function" ? getComputedStyle(pv) : null;
    const padTop = pvStyle ? (parseFloat(pvStyle.paddingTop) || 0) : 10;
    const padB = pvStyle ? (parseFloat(pvStyle.paddingBottom) || 0) : 14;
    const topH = topbar.offsetHeight || 40;
    const barH = bar.offsetHeight || 50;
    const setH = settingsOpen ? (settingsPanel.offsetHeight || 190) : 0;
    avail = Math.floor(viewH - topH - barH - setH - padTop - padB - 24);
  }
  const clamped = Math.max(460, Math.min(1400, avail));
  wrap.style.setProperty("--rlg-pane-h", `${clamped}px`);
}

updatePaneHeight();

let currentList = [];
let snippetById = new Map();
let refreshSeq = 0;
let renderSeq = 0;
let activePartialComp = null;

// Rendered DOM + Component LRU cache (instant switching across recent notes & role tabs)
const MAX_RENDER_CACHE = 12;
const renderCache = new Map(); // fpath -> { fpath, mtime, wrapper, comp }

function unloadCompSafe(comp) {
  if (!comp) return;
  try { dv.component?.removeChild?.(comp); } catch (_) {}
  try { comp.unload?.(); } catch (_) {}
}

function evictRenderCacheEntry(key) {
  const entry = renderCache.get(key);
  if (!entry) return;
  renderCache.delete(key);
  unloadCompSafe(entry.comp);
}

function putRenderCache(fpath, entry) {
  if (renderCache.has(fpath)) evictRenderCacheEntry(fpath);
  while (renderCache.size >= MAX_RENDER_CACHE) {
    const oldestKey = renderCache.keys().next().value;
    if (oldestKey === undefined) break;
    evictRenderCacheEntry(oldestKey);
  }
  renderCache.set(fpath, entry);
}

dv.component?.register?.(() => {
  unloadCompSafe(activePartialComp);
  activePartialComp = null;
  for (const key of Array.from(renderCache.keys())) evictRenderCacheEntry(key);
});

function detachChildren(el) {
  if (typeof el.removeChild === "function") {
    while (el.firstChild) el.removeChild(el.firstChild);
  } else if (typeof el.empty === "function") {
    el.empty();
  }
}

function yieldToPaint() {
  if (typeof requestAnimationFrame === "function") {
    return new Promise(resolve => requestAnimationFrame(() => setTimeout(resolve, 0)));
  }
  return Promise.resolve();
}

// Split long Markdown into safe top-level chunks (never breaks code fences, $$ math, tables, or callouts)
function splitMarkdownChunks(md) {
  const text = String(md || "");
  if (text.length <= 4000 || /^\[\^[^\]]+\]:/m.test(text)) return [text];

  const lines = text.split("\n");
  const chunks = [];
  let buf = [];
  let bufLen = 0;
  let fenceChar = "";
  let fenceLen = 0;
  let inMath = false;

  const targetFor = () => (chunks.length === 0 ? 2600 : 4200);
  const flush = () => {
    if (!buf.length) return;
    const part = buf.join("\n").trim();
    if (part) chunks.push(part);
    buf = [];
    bufLen = 0;
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!inMath) {
      const fMatch = trimmed.match(/^(`{3,}|~{3,})/);
      if (fMatch) {
        const ch = fMatch[1][0];
        const len = fMatch[1].length;
        if (!fenceChar) {
          fenceChar = ch;
          fenceLen = len;
        } else if (ch === fenceChar && len >= fenceLen && trimmed.slice(len).trim() === "") {
          fenceChar = "";
          fenceLen = 0;
        }
      }
    }

    if (!fenceChar && /^\$\$\s*$/.test(trimmed)) {
      inMath = !inMath;
    }

    const inBlock = Boolean(fenceChar) || inMath;
    const target = targetFor();

    // Clean split right before a top-level heading when buffer is reasonably filled
    if (!inBlock && bufLen >= target * 0.45 && /^#{1,3}\s+/.test(line)) {
      flush();
    }

    buf.push(line);
    bufLen += line.length + 1;

    // Clean split on a top-level blank line when buffer exceeds target and next block isn't a continuation
    if (!inBlock && trimmed === "" && bufLen >= target) {
      let j = i + 1;
      while (j < lines.length && lines[j].trim() === "") j++;
      const nextLine = j < lines.length ? lines[j] : "";
      if (nextLine && !/^\s*(\||>|\s{2,})/.test(nextLine)) {
        flush();
      }
    }
  }
  flush();
  return chunks.length ? chunks : [text];
}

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
  for (const def of ROLE_DEFS) {
    if (ent.roles[def.key]) out.push({ text: def.label, warn: false });
  }
  if (ent.inputScope === "abstract-only") {
    out.push({ text: "仅摘要", warn: true });
  }
  return out;
}

function appendStarPill(container, rating) {
  if (!rating || rating < 1 || rating > 5) return;
  const pill = container.createSpan({ cls: "rlg-pill rlg-pill-star" });
  pill.innerHTML = `${ICONS.star}<span>${rating}</span>`;
  pill.title = `个人评分 ${rating} / 5`;
}

function makeItemCard(ent, indented = false) {
  const card = document.createElement("div");
  card.className = `rlg-item${indented ? " is-indented" : ""}${ent.id === state.selectedId ? " is-selected" : ""}`;
  card.dataset.id = ent.id;

  const row1 = card.createDiv({ cls: "rlg-item-row1" });
  const badges = row1.createDiv({ cls: "rlg-item-badges" });

  if (ent.entityKind === "paper") {
    if (prefs.showPriority && ent.readingPriority && PRIORITY_META[ent.readingPriority]) {
      const pm = PRIORITY_META[ent.readingPriority];
      badges.createSpan({ text: pm.label, cls: `rlg-pill ${pm.pillCls}` });
    }
    if (prefs.showRating) appendStarPill(badges, ent.rating);
    if (prefs.showStatus) {
      if (IS_DUAL_MODE) {
        const mm = MATERIAL_META[ent.materialType] || MATERIAL_META["academic-paper"];
        badges.createSpan({ text: mm.label, cls: `rlg-pill ${mm.pillCls}` });
      } else {
        const sm = STATUS_META[ent.status] || STATUS_META["skimmed"];
        badges.createSpan({ text: sm.label, cls: `rlg-pill ${sm.pillCls}` });
      }
    }
    if (prefs.showYear && ent.year) row1.createSpan({ text: ent.year, cls: "rlg-year" });

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    const row3 = card.createDiv({ cls: "rlg-item-row3" });
    const subParts = [];
    if (prefs.showVenue && ent.venue) subParts.push(highlightText(ent.venue, state.query));
    const keyToken = ent.citekey || ent.zoteroKey;
    if (prefs.showKey && keyToken) subParts.push(`<span class="mono">${highlightText(keyToken, state.query)}</span>`);
    if (!indented && ent.domain) subParts.push(highlightText(ent.domain, state.query));
    const subDiv = row3.createDiv({ cls: "rlg-item-sub" });
    subDiv.innerHTML = subParts.length ? subParts.join(" · ") : highlightText(ent.stem, state.query);

    if (prefs.showDocTags) {
      const docTags = row3.createDiv({ cls: "rlg-doc-tags" });
      for (const b of paperRoleBadges(ent)) {
        docTags.createSpan({ text: b.text, cls: `rlg-res-tag${b.warn ? " is-warn" : ""}` });
      }
    }
  } else {
    const km = KNOW_META[ent.knowType] || KNOW_META["domain-moc"];
    badges.createSpan({ text: km.label, cls: `rlg-pill ${km.pillCls}` });
    row1.createSpan({
      text: ent.knowType === "domain-moc" ? "MOC" : (ent.knowType === "domain-synthesis" ? "综合" : (ent.knowType === "concept" ? "词卡" : "知识")),
      cls: "rlg-res-tag",
    });

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    let subText = ent.domain;
    if (ent.knowType === "domain-moc") {
      const domPapers = PAPER_ITEMS.filter(x => matchesPaperDomain(x, ent.domain));
      if (IS_DUAL_MODE) {
        const acad = domPapers.filter(x => x.materialType === "academic-paper").length;
        const pend = domPapers.filter(x => x.materialType === "pending-fulltext").length;
        const eng = domPapers.filter(x => x.materialType === "engineering-doc").length;
        subText = `学术 ${acad} · 待全文 ${pend} · 工程 ${eng}`;
      } else {
        const deep = domPapers.filter(isDeepPaper).length;
        subText = `共 ${domPapers.length} 篇 · 已精读 ${deep}`;
      }
    } else if (ent.aliases.length) {
      subText = ent.aliases.slice(0, 3).join(" · ");
    }
    const row3 = card.createDiv({ cls: "rlg-item-row3" });
    const subDiv = row3.createDiv({ cls: "rlg-item-sub" });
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

async function computePools() {
  const snippets = new Map();
  const q = state.query.toLowerCase();

  // 1. Base Papers (passing all non-tab filters)
  const basePapers = [];
  for (const item of PAPER_ITEMS) {
    if (!matchesPaperDomain(item, state.domain)) continue;
    if (state.priority !== "全部") {
      if (state.priority === "NONE" && item.readingPriority) continue;
      if (state.priority !== "NONE" && item.readingPriority !== state.priority) continue;
    }
    if (state.year !== "全部" && item.year !== state.year) continue;
    if (state.onlyFulltext && !hasFulltext(item)) continue;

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
        ...(item.secondaryDomains || []),
        item.citekey,
        item.zoteroKey,
        item.doi,
        item.arxivId,
        item.reviewerDecision,
        MATERIAL_META[item.materialType]?.label || "",
      ].join(" ").toLowerCase();
      if (!hay.includes(q)) {
        if (!state.searchBody) continue;
        let hitBody = "";
        for (const rKey of ["notes", "brief", "advisorQa", "fulltext", "translation"]) {
          const fp = item.roles[rKey];
          if (!fp) continue;
          const b = await loadBody(fp);
          if (b.toLowerCase().includes(q)) {
            hitBody = b;
            break;
          }
        }
        if (!hitBody) continue;
        snippets.set(item.id, extractSnippet(hitBody, state.query));
      }
    }
    basePapers.push(item);
  }

  // 2. Base Knowledge (passing domain + query/searchBody; ignores paper-only filters)
  const baseKnowledge = [];
  for (const item of KNOW_ITEMS) {
    if (state.domain !== "全部" && item.domain !== state.domain) continue;
    if (q) {
      const hay = `${item.title} ${item.name} ${item.domain} ${item.aliases.join(" ")} ${item.priorBackground}`.toLowerCase();
      if (!hay.includes(q)) {
        if (!state.searchBody) continue;
        const body = await loadBody(item.path);
        if (!body.toLowerCase().includes(q)) continue;
        snippets.set(item.id, extractSnippet(body, state.query));
      }
    }
    baseKnowledge.push(item);
  }

  const tabCounts = IS_DUAL_MODE
    ? {
        "全部": basePapers.length,
        "学术论文": basePapers.filter(x => x.materialType === "academic-paper").length,
        "待全文": basePapers.filter(x => x.materialType === "pending-fulltext").length,
        "工程文档": basePapers.filter(x => x.materialType === "engineering-doc").length,
        "领域与概念": baseKnowledge.length,
      }
    : {
        "全部": basePapers.length,
        "已精读": basePapers.filter(isDeepPaper).length,
        "仅速览": basePapers.filter(isBriefOnlyPaper).length,
        "含组会": basePapers.filter(x => Boolean(x.roles.advisorQa)).length,
        "领域与概念": baseKnowledge.length,
      };

  let filtered;
  if (state.tab === "领域与概念") {
    filtered = baseKnowledge;
  } else {
    let tabPapers = basePapers;
    if (IS_DUAL_MODE) {
      if (state.tab === "学术论文") tabPapers = basePapers.filter(x => x.materialType === "academic-paper");
      else if (state.tab === "待全文") tabPapers = basePapers.filter(x => x.materialType === "pending-fulltext");
      else if (state.tab === "工程文档") tabPapers = basePapers.filter(x => x.materialType === "engineering-doc");
    } else {
      if (state.tab === "已精读") tabPapers = basePapers.filter(isDeepPaper);
      else if (state.tab === "仅速览") tabPapers = basePapers.filter(isBriefOnlyPaper);
      else if (state.tab === "含组会") tabPapers = basePapers.filter(x => Boolean(x.roles.advisorQa));
    }
    filtered = sortPapers(tabPapers, state.sort);
  }

  return { basePapers, baseKnowledge, tabCounts, filtered, snippets };
}

function renderNav(list) {
  navEl.empty();
  if (!list.length) {
    const emptyMsg = ALL_ENTITIES.length === 0
      ? `当前 ${getActiveNotesDir()}/ 暂无笔记，先用 research-lets-go 速览或精读第一篇论文即可自动汇总到这里。`
      : "没有符合当前筛选条件的文献";
    navEl.createDiv({ text: emptyMsg, cls: "rlg-empty" });
    return [];
  }

  // Knowledge tab: grouped by Domains / Concepts (flat when searching or filtering domain)
  if (state.tab === "领域与概念") {
    const isKnowFiltered = Boolean(state.query) || state.domain !== "全部";
    const subhd = navEl.createDiv({ cls: "rlg-nav-subhd rlg-flat-note" });
    subhd.innerHTML = isKnowFiltered
      ? `<span>匹配 <strong>${list.length}</strong> 项</span><span>知识索引</span>`
      : `<span>知识索引 · <strong>${list.length}</strong> 项</span><span>按类型分组</span>`;
    const listBox = navEl.createDiv({ cls: "rlg-nav-list" });

    if (isKnowFiltered) {
      for (const item of list) listBox.appendChild(makeItemCard(item, false));
      return list.slice();
    }
    const visual = [];
    for (const kt of ["domain-moc", "domain-synthesis", "concept", "extra-know"]) {
      const grp = list.filter(x => x.knowType === kt);
      if (!grp.length) continue;
      const km = KNOW_META[kt];
      const cKey = `K:${kt}`;
      const collapsed = Boolean(state.collapsed[cKey]);
      const hd = listBox.createDiv({ cls: "rlg-domain-hd" });
      const hdL = hd.createSpan({ cls: "rlg-domain-hd-l" });
      const chev = hdL.createSpan({ cls: "rlg-domain-chev" });
      chev.innerHTML = collapsed ? ICONS.chevRight : ICONS.chevDown;
      hdL.createSpan({ text: km.group });
      hd.createSpan({ text: String(grp.length), cls: "rlg-cnt-chip" });
      hd.addEventListener("click", () => {
        state.collapsed[cKey] = !collapsed;
        saveState();
        currentList = renderNav(list);
      });
      for (const item of grp) {
        visual.push(item);
        if (!collapsed) listBox.appendChild(makeItemCard(item, false));
      }
    }
    return visual;
  }

  // Tree vs flat controlled by user's `prefs.navStyle` (auto = tree on unfiltered default browse, flat otherwise)
  const defaultBrowse = state.tab === "全部"
    && state.domain === "全部"
    && state.priority === "全部"
    && state.year === "全部"
    && state.sort === "default"
    && !state.onlyFulltext
    && !state.query;
  const useTree = prefs.navStyle === "flat"
    ? false
    : (prefs.navStyle === "tree" ? (!state.query && state.domain === "全部") : defaultBrowse);

  const sortLabel = SORT_LABELS[state.sort] || SORT_LABELS.default;
  if (!useTree) {
    const subhd = navEl.createDiv({ cls: "rlg-nav-subhd rlg-flat-note" });
    subhd.innerHTML = `<span>匹配 <strong>${list.length}</strong> 篇</span><span>${escapeHtml(sortLabel)}</span>`;
    const listBox = navEl.createDiv({ cls: "rlg-nav-list" });
    for (const item of list) listBox.appendChild(makeItemCard(item, false));
    return list.slice();
  }

  // Default browse mode: collapsible Domain -> Papers tree
  const domainBuckets = new Map();
  for (const item of list) {
    const d = item.domain || "未分类";
    if (!domainBuckets.has(d)) domainBuckets.set(d, []);
    domainBuckets.get(d).push(item);
  }
  const sortedDomains = Array.from(domainBuckets.keys()).sort((a, b) => {
    const diff = domainBuckets.get(b).length - domainBuckets.get(a).length;
    return diff || a.localeCompare(b, "zh-CN");
  });

  const subhd = navEl.createDiv({ cls: "rlg-nav-subhd" });
  subhd.innerHTML = `<span>按方向分组 · <strong>${sortedDomains.length}</strong> 类</span><span>${escapeHtml(sortLabel)}</span>`;
  const listBox = navEl.createDiv({ cls: "rlg-nav-list" });

  const visual = [];
  for (const dom of sortedDomains) {
    const arr = domainBuckets.get(dom);
    const dKey = `D:${dom}`;
    const dCollapsed = Boolean(state.collapsed[dKey]);

    const dHd = listBox.createDiv({ cls: "rlg-domain-hd" });
    const dHdL = dHd.createSpan({ cls: "rlg-domain-hd-l" });
    const chev = dHdL.createSpan({ cls: "rlg-domain-chev" });
    chev.innerHTML = dCollapsed ? ICONS.chevRight : ICONS.chevDown;
    dHdL.createSpan({ text: dom });
    dHd.createSpan({ text: String(arr.length), cls: "rlg-cnt-chip" });
    dHd.addEventListener("click", () => {
      state.collapsed[dKey] = !dCollapsed;
      saveState();
      currentList = renderNav(list);
    });

    for (const item of arr) {
      visual.push(item);
      if (!dCollapsed) listBox.appendChild(makeItemCard(item, true));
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

function bindChunkInteractions(containerEl, ent, fpath) {
  containerEl.querySelectorAll?.("img")?.forEach(img => {
    try { img.loading = "lazy"; img.decoding = "async"; } catch (_) {}
  });
  containerEl.querySelectorAll?.("a.internal-link")?.forEach(a => {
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
}

async function renderReader(preserveScroll = false) {
  const seq = ++renderSeq;
  readerHd.empty();
  detachChildren(readerBody);
  if (activePartialComp) {
    unloadCompSafe(activePartialComp);
    activePartialComp = null;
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
    const shortName = prevEnt ? prevEnt.title.slice(0, 10) + (prevEnt.title.length > 10 ? "…" : "") : "上一篇";
    const backBtn = meta.createEl("button", { cls: "rlg-btn rlg-btn-back", attr: { type: "button" } });
    backBtn.innerHTML = `${ICONS.back}<span>返回 ${escapeHtml(shortName)}</span>`;
    backBtn.title = "返回上一篇阅读位置";
    backBtn.addEventListener("click", () => popHistory());
  }

  if (ent.entityKind === "paper") {
    if (prefs.showStatus) {
      if (IS_DUAL_MODE) {
        const mm = MATERIAL_META[ent.materialType] || MATERIAL_META["academic-paper"];
        meta.createSpan({ text: mm.label, cls: `rlg-pill ${mm.pillCls}` });
      } else {
        const sm = STATUS_META[ent.status] || STATUS_META["skimmed"];
        meta.createSpan({ text: sm.label, cls: `rlg-pill ${sm.pillCls}` });
      }
    }
    if (prefs.showPriority && ent.readingPriority && PRIORITY_META[ent.readingPriority]) {
      const pm = PRIORITY_META[ent.readingPriority];
      meta.createSpan({ text: pm.label, cls: `rlg-pill ${pm.pillCls}` });
    }
    if (prefs.showRating) appendStarPill(meta, ent.rating);
    if (prefs.showYear && ent.year) meta.createSpan({ text: ent.year, cls: "rlg-meta-chip is-mono" });

    const domChip = meta.createSpan({ cls: "rlg-meta-chip is-domain is-click" });
    domChip.innerHTML = `${ICONS.map}<span>${escapeHtml(ent.domain)}</span>`;
    domChip.title = "页内打开所属领域地图";
    domChip.addEventListener("click", () => {
      const moc = KNOW_ITEMS.find(k => k.knowType === "domain-moc" && k.domain.toLowerCase() === ent.domain.toLowerCase());
      if (moc) {
        navigateToTarget(moc, "notes");
        return;
      }
      const hit = LINK_TARGET.get(ent.domain.toLowerCase());
      if (hit) navigateToTarget(hit.entity, hit.role);
    });

    if (prefs.showKey && ent.citekey) {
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

    if (prefs.showKey && ent.zoteroKey) {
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
  const prevBtn = actions.createEl("button", { cls: "rlg-btn rlg-btn-icon", attr: { type: "button" } });
  prevBtn.innerHTML = ICONS.prev;
  prevBtn.title = "上一篇 (↑)";
  prevBtn.disabled = idx <= 0;
  prevBtn.addEventListener("click", () => {
    if (idx > 0) selectEntity(currentList[idx - 1].id, state.role, true, false);
  });

  const nextBtn = actions.createEl("button", { cls: "rlg-btn rlg-btn-icon", attr: { type: "button" } });
  nextBtn.innerHTML = ICONS.next;
  nextBtn.title = "下一篇 (↓)";
  nextBtn.disabled = idx < 0 || idx >= currentList.length - 1;
  nextBtn.addEventListener("click", () => {
    if (idx >= 0 && idx < currentList.length - 1) selectEntity(currentList[idx + 1].id, state.role, true, false);
  });

  if (ent.entityKind === "paper" && (prefs.showPdfBtn || prefs.showZoteroBtn)) {
    actions.createSpan({ cls: "rlg-hd-sep" });

    if (prefs.showPdfBtn) {
      const pdfBtn = actions.createEl("button", { cls: "rlg-btn", attr: { type: "button", "data-action": "open-pdf" } });
      pdfBtn.innerHTML = `${ICONS.pdf}<span>PDF</span>`;
      pdfBtn.disabled = !ent.pdfPath && !ent.zoteroPdfUri;
      pdfBtn.title = ent.pdfPath
        ? "新标签打开本地 PDF"
        : (ent.zoteroPdfUri ? "在 Zotero 中打开 PDF" : "未关联本地或 Zotero PDF");
      pdfBtn.addEventListener("click", () => {
        if (ent.pdfPath) obsidianApp.workspace.openLinkText(ent.pdfPath, SELF_PATH, true);
        else if (ent.zoteroPdfUri) window.open(ent.zoteroPdfUri);
      });
    }

    if (prefs.showZoteroBtn) {
      const zotBtn = actions.createEl("button", { cls: "rlg-btn", attr: { type: "button", "data-action": "open-zotero" } });
      zotBtn.innerHTML = `${ICONS.zotero}<span>Zotero</span>`;
      zotBtn.disabled = !ent.zoteroUri;
      zotBtn.title = ent.zoteroUri ? "在 Zotero 中定位该条目" : "未绑定 Zotero 条目";
      zotBtn.addEventListener("click", () => {
        if (ent.zoteroUri) window.open(ent.zoteroUri);
      });
    }
  }

  actions.createSpan({ cls: "rlg-hd-sep" });

  const splitBtn = actions.createEl("button", { cls: "rlg-btn", attr: { type: "button" } });
  splitBtn.innerHTML = `${ICONS.split}<span>分屏</span>`;
  splitBtn.title = "在右侧分屏打开当前文件";
  splitBtn.disabled = !fpath;
  splitBtn.addEventListener("click", () => {
    if (fpath) obsidianApp.workspace.openLinkText(fpath, SELF_PATH, "split");
  });

  const editBtn = actions.createEl("button", { cls: "rlg-btn", attr: { type: "button" } });
  editBtn.innerHTML = `${ICONS.edit}<span>编辑</span>`;
  editBtn.title = "新标签打开原文件进行编辑";
  editBtn.disabled = !fpath;
  editBtn.addEventListener("click", () => {
    if (fpath) obsidianApp.workspace.openLinkText(fpath, SELF_PATH, true);
  });

  // Sticky Header Row 2: 5-Slot (or 3-Slot) Role Switcher
  const row2 = readerHd.createDiv({ cls: "rlg-hd-row2" });
  const roleBox = row2.createDiv({ cls: "rlg-role-tabs" });

  if (ent.entityKind === "paper") {
    for (const def of ROLE_DEFS) {
      const exists = Boolean(ent.roles[def.key]);
      const btn = roleBox.createEl("button", {
        text: def.label,
        cls: `rlg-role-tab${effRole === def.key ? " is-active" : ""}${!exists ? " is-disabled" : ""}`,
        attr: { type: "button", "data-role": def.key },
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
      hintEl.innerHTML = `${ICONS.warn}<span>仅摘要 · 暂缓打分</span>`;
    } else {
      hintEl.innerHTML = `${ICONS.link}<span>双链页内切 · Ctrl 新开</span>`;
    }
  } else {
    const kSpecs = [
      { kt: "domain-moc", label: "领域地图" },
      ...(KNOW_ITEMS.some(x => x.knowType === "domain-synthesis") ? [{ kt: "domain-synthesis", label: "跨论文综合" }] : []),
      { kt: "concept", label: "概念词卡" },
    ];
    for (const kSpec of kSpecs) {
      const firstOfKind = KNOW_ITEMS.find(x => x.knowType === kSpec.kt && x.domain === ent.domain)
        || KNOW_ITEMS.find(x => x.knowType === kSpec.kt);
      const isCur = ent.knowType === kSpec.kt;
      const btn = roleBox.createEl("button", {
        text: kSpec.label,
        cls: `rlg-role-tab${isCur ? " is-active" : ""}${!firstOfKind ? " is-disabled" : ""}`,
        attr: { type: "button" },
      });
      btn.disabled = !firstOfKind;
      if (firstOfKind && !isCur) {
        btn.addEventListener("click", () => navigateToTarget(firstOfKind, "notes"));
      }
    }
    const hintEl = row2.createDiv({ cls: "rlg-role-hint" });
    hintEl.innerHTML = `${ICONS.link}<span>表内双链页内直达</span>`;
  }

  // Fast Path: LRU Rendered DOM Cache Hit (instant <2ms switch, zero MathJax/Mermaid re-parse)
  const curMtime = getFileMtime(fpath);
  const cachedDoc = renderCache.get(fpath);
  if (cachedDoc && cachedDoc.mtime === curMtime) {
    renderCache.delete(fpath);
    renderCache.set(fpath, cachedDoc);
    readerBody.appendChild(cachedDoc.wrapper);
    readerScroll.scrollTop = sameScroll ? state.scrollTop : 0;
    return;
  }
  if (cachedDoc) evictRenderCacheEntry(fpath);

  // Paint-First Yield: show new card highlight + reader header immediately before heavy Markdown/MathJax/Mermaid work
  const estSize = obsidianApp.vault?.getAbstractFileByPath?.(fpath)?.stat?.size || 0;
  if (estSize > 8000) {
    readerBody.createDiv({ text: "正在加载正文…", cls: "rlg-loading" });
  }
  await yieldToPaint();
  if (seq !== renderSeq) return;

  const body = await loadBody(fpath);
  if (seq !== renderSeq) return;

  const obs = getObsidianModule();
  let comp = dv.component;
  let ownedComp = null;
  if (typeof obs?.Component === "function") {
    ownedComp = new obs.Component();
    dv.component?.addChild?.(ownedComp);
    comp = ownedComp;
    activePartialComp = ownedComp;
  }

  const wrapper = document.createElement("div");
  wrapper.className = "rlg-doc-root";
  const chunks = splitMarkdownChunks(body);
  const renderOneChunk = async (chunkMd, chunkIdx) => {
    const chunkEl = document.createElement("div");
    chunkEl.className = chunkIdx >= 2 ? "rlg-chunk rlg-chunk-deferred" : "rlg-chunk";
    if (obs?.MarkdownRenderer?.render) {
      await obs.MarkdownRenderer.render(obsidianApp, chunkMd, chunkEl, fpath, comp);
    } else if (obs?.MarkdownRenderer?.renderMarkdown) {
      await obs.MarkdownRenderer.renderMarkdown(chunkMd, chunkEl, fpath, comp);
    } else {
      dv.el("div", chunkMd, { container: chunkEl });
    }
    bindChunkInteractions(chunkEl, ent, fpath);
    return chunkEl;
  };

  // Render Chunk 0 (first screen) immediately and display
  const firstChunkEl = await renderOneChunk(chunks[0] || "", 0);
  if (seq !== renderSeq) {
    unloadCompSafe(ownedComp);
    if (activePartialComp === ownedComp) activePartialComp = null;
    return;
  }
  detachChildren(readerBody);
  wrapper.appendChild(firstChunkEl);
  readerBody.appendChild(wrapper);
  readerScroll.scrollTop = sameScroll ? state.scrollTop : 0;

  // Progressively stream remaining chunks one per frame so UI never freezes
  if (chunks.length > 1) {
    const streamHint = document.createElement("div");
    streamHint.className = "rlg-stream-hint";
    streamHint.textContent = `正在渲染其余章节… (1/${chunks.length})`;
    wrapper.appendChild(streamHint);

    for (let ci = 1; ci < chunks.length; ci++) {
      await yieldToPaint();
      if (seq !== renderSeq) {
        unloadCompSafe(ownedComp);
        if (activePartialComp === ownedComp) activePartialComp = null;
        return;
      }
      const chunkEl = await renderOneChunk(chunks[ci], ci);
      if (seq !== renderSeq) {
        unloadCompSafe(ownedComp);
        if (activePartialComp === ownedComp) activePartialComp = null;
        return;
      }
      if (typeof wrapper.insertBefore === "function") {
        wrapper.insertBefore(chunkEl, streamHint);
      } else {
        wrapper.appendChild(chunkEl);
      }
      streamHint.textContent = `正在渲染其余章节… (${ci + 1}/${chunks.length})`;
    }
    if (typeof streamHint.remove === "function") {
      streamHint.remove();
    } else if (Array.isArray(wrapper.children)) {
      const sIdx = wrapper.children.indexOf(streamHint);
      if (sIdx >= 0) wrapper.children.splice(sIdx, 1);
    }
  }

  if (seq !== renderSeq) {
    unloadCompSafe(ownedComp);
    if (activePartialComp === ownedComp) activePartialComp = null;
    return;
  }
  if (activePartialComp === ownedComp) activePartialComp = null;
  if (sameScroll && state.scrollTop > 0) readerScroll.scrollTop = state.scrollTop;
  putRenderCache(fpath, { fpath, mtime: curMtime, wrapper, comp: ownedComp });
}

function resetFiltersForNavigation(targetEnt) {
  applyResetControls();
  state.tab = targetEnt.entityKind === "knowledge" ? "领域与概念" : "全部";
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
  if (rec.tab && VALID_TABS.has(rec.tab) && rec.tab !== state.tab) {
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

  const isKnowledgeTab = state.tab === "领域与概念";
  prioWrap.style.display = isKnowledgeTab ? "none" : "";
  yearWrap.style.display = isKnowledgeTab ? "none" : "";
  sortWrap.style.display = isKnowledgeTab ? "none" : "";
  fulltextLbl.style.display = isKnowledgeTab ? "none" : "";

  domainSel.classList.toggle("is-active-filter", state.domain !== "全部");
  prioSel.classList.toggle("is-active-filter", state.priority !== "全部");
  yearSel.classList.toggle("is-active-filter", state.year !== "全部");
  const defaultSortMode = prefs.defaultSort || "default";
  sortSel.classList.toggle("is-active-filter", state.sort !== defaultSortMode);

  const hasNonTabFilter = state.domain !== "全部"
    || state.priority !== "全部"
    || state.year !== "全部"
    || state.onlyFulltext
    || Boolean(state.query);
  const hasFilter = state.tab !== "全部"
    || hasNonTabFilter
    || state.sort !== defaultSortMode;
  resetBtn.style.display = hasFilter ? "" : "none";

  const { basePapers, baseKnowledge, tabCounts, filtered, snippets } = await computePools();
  if (myRefresh !== refreshSeq) return;
  snippetById = snippets;

  // Live-update all 5 tab counts, active state, .is-filtered & .is-zero
  tabBox.classList.toggle("is-filtered", hasNonTabFilter);
  for (const spec of TAB_SPEC) {
    const cnt = tabCounts[spec.key] ?? 0;
    const btn = tabButtons[spec.key];
    tabCountEls[spec.key].textContent = String(cnt);
    btn.classList.toggle("is-active", state.tab === spec.key);
    btn.classList.toggle("is-zero", cnt === 0);
  }

  // Dynamic status summary / scope pill
  statsBox.empty();
  if (isKnowledgeTab) {
    const knowFiltered = state.domain !== "全部" || Boolean(state.query);
    if (knowFiltered) {
      const pill = statsBox.createSpan({ cls: "rlg-scope-pill", attr: { role: "status", "aria-atomic": "true" } });
      pill.createSpan({ cls: "rlg-scope-dot" });
      pill.createSpan().innerHTML = `当前 <strong>${filtered.length}</strong> / 共 ${KNOW_ITEMS.length}`;
    } else {
      const m = baseKnowledge.filter(x => x.knowType === "domain-moc").length;
      const s = baseKnowledge.filter(x => x.knowType === "domain-synthesis").length;
      const c = baseKnowledge.filter(x => x.knowType === "concept").length;
      const e = baseKnowledge.filter(x => x.knowType === "extra-know").length;
      const synPart = s > 0 ? ` · 综合 <strong>${s}</strong>` : "";
      const extraPart = e > 0 ? ` · 扩展 <strong>${e}</strong>` : "";
      statsBox.createSpan({ cls: "rlg-summary-quiet" }).innerHTML = `地图 <strong>${m}</strong>${synPart} · 概念 <strong>${c}</strong>${extraPart}`;
    }
  } else {
    const paperNarrowed = state.tab !== "全部" || hasNonTabFilter;
    if (paperNarrowed) {
      const pill = statsBox.createSpan({ cls: "rlg-scope-pill", attr: { role: "status", "aria-atomic": "true" } });
      pill.createSpan({ cls: "rlg-scope-dot" });
      pill.createSpan().innerHTML = `当前 <strong>${filtered.length}</strong> / 共 ${PAPER_ITEMS.length}`;
    } else if (IS_DUAL_MODE) {
      const ftCnt = basePapers.filter(hasFulltext).length;
      statsBox.createSpan({ cls: "rlg-summary-quiet" }).innerHTML = `共 <strong>${PAPER_ITEMS.length}</strong> 篇 · 含全文 <strong>${ftCnt}</strong>`;
    } else {
      const deepCnt = basePapers.filter(isDeepPaper).length;
      statsBox.createSpan({ cls: "rlg-summary-quiet" }).innerHTML = `共 <strong>${PAPER_ITEMS.length}</strong> 篇 · 精读 <strong>${deepCnt}</strong>`;
    }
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
  updatePaneHeight();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(updatePaneHeight);
  }
}

// Keyboard navigation: Up/Down switch paper, Alt+1..5 (or 1..3) switch role tab
wrap.addEventListener("keydown", (e) => {
  const tag = String(e.target?.tagName || "").toUpperCase();
  if (e.target === searchInput || tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
  if (e.altKey && !e.ctrlKey && !e.metaKey && /^[1-5]$/.test(e.key)) {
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
