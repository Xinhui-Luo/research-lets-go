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

const EVAL_RANK = { notes: 1, brief: 2, advisorQa: 3 };
const META_RANK = { brief: 1, notes: 2, advisorQa: 3 };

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

const PRIO_SORT_WEIGHT = { A: 1, B: 2, C: 3, "": 4 };

const SORT_DEFS = [
  { value: "default", label: "默认排序" },
  { value: "priority", label: "按契合度" },
  { value: "rating", label: "按评分" },
  { value: "year", label: "按年份" },
];
const SORT_LABELS = Object.fromEntries(SORT_DEFS.map(s => [s.value, s.label]));

const KNOW_META = {
  "domain-moc": { label: "地图", group: "领域知识地图（Domains）", pillCls: "rlg-pill-domain" },
  "concept": { label: "概念", group: "悬停概念词卡（Concepts）", pillCls: "rlg-pill-concept" },
};

// Compact inline SVG icons (Lucide-style stroke icons)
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
  x: `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>`,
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
  const name = page.file?.name || "";
  if (name.toUpperCase().startsWith("README")) return "";
  if (String(page.type || "").trim().toLowerCase() === "folder-guide") return "";
  const r = String(page.doc_role || "").trim().toLowerCase();
  if (r === "brief") return "brief";
  if (r === "notes") return "notes";
  if (r === "advisor-qa" || r === "advisorqa" || r === "advisor_qa") return "advisorQa";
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

function parseRating(v) {
  if (v === null || v === undefined || v === "" || typeof v === "boolean") return 0;
  const s = String(v).trim();
  if (!s) return 0;
  const n = Number(s);
  return Number.isInteger(n) && n >= 1 && n <= 5 ? n : 0;
}

function setRanked(ent, field, value, rank) {
  const hasVal = Array.isArray(value) ? value.length > 0 : Boolean(value);
  if (!hasVal) return false;
  const cur = ent._rank[field] ?? 99;
  if (rank < cur) {
    ent._rank[field] = rank;
    ent[field] = value;
    return true;
  }
  return false;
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

function makeStarPill(parent, rating) {
  if (!(rating >= 1 && rating <= 5)) return null;
  const sp = parent.createSpan({ cls: "rlg-pill rlg-pill-star" });
  sp.innerHTML = `${ICONS.star}<span>${rating}</span>`;
  sp.title = `推荐评分 ${rating} / 5`;
  return sp;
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

// 2. Group Notes/<Stem>/*.md into unified Paper Entities (deterministic per-field precedence)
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
      secondaryDomains: [],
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
      _rank: {},
    });
  }

  const ent = paperMap.get(groupKey);
  ent.roles[role] = path;

  const eRank = EVAL_RANK[role] ?? 9;
  const mRank = META_RANK[role] ?? 9;

  // Bibliographic identity: brief > notes > advisorQa
  const rawT = String(p.title || "").trim();
  if (rawT && setRanked(ent, "rawTitle", rawT, mRank)) {
    ent.title = cleanDisplayTitle(rawT);
  }
  setRanked(ent, "shortTitle", String(p.short_title || "").trim(), mRank);
  setRanked(ent, "authors", toPlainArr(p.authors), mRank);
  setRanked(ent, "year", fmtYear(p.year), mRank);
  setRanked(ent, "venue", String(p.venue || "").trim(), mRank);
  setRanked(ent, "citekey", String(p.citekey || "").trim(), mRank);

  // Evaluation & classification: notes > brief > advisorQa
  setRanked(ent, "readingPriority", inferPriority(p.reading_priority), eRank);
  setRanked(ent, "rating", parseRating(p.rating), eRank);
  const st = String(p.status || "").trim().toLowerCase();
  if (STATUS_META[st]) setRanked(ent, "status", st, eRank);
  setRanked(ent, "domain", cleanLink(p.domain), eRank);
  setRanked(ent, "inputScope", String(p.input_scope || "").trim().toLowerCase(), eRank);
  setRanked(ent, "reviewerDecision", String(p.reviewer_decision || "").trim(), eRank);

  for (const sd of toArr(p.secondary_domains)) {
    if (sd && !ent.secondaryDomains.includes(sd)) ent.secondaryDomains.push(sd);
  }

  const dr = fmtDate(p.date_read);
  if (dr && (!ent.dateRead || dr > ent.dateRead)) ent.dateRead = dr;

  setRanked(ent, "doi", String(p.doi || "").trim(), mRank);
  setRanked(ent, "arxivId", String(p.arxiv_id || "").trim(), mRank);
  setRanked(ent, "source", String(p.source || "").trim(), mRank);
  setRanked(ent, "codeUrl", String(p.code_url || "").trim(), mRank);

  // Optional Zotero SSOT metadata (v1.7.0+)
  setRanked(ent, "zoteroKey", String(p.zotero_key || "").trim(), mRank);
  setRanked(ent, "pdfKey", String(p.pdf_key || "").trim(), mRank);
  setRanked(ent, "zoteroUri", String(p.zotero_uri || "").trim(), mRank);
  setRanked(ent, "zoteroPdfUri", String(p.zotero_pdf_uri || "").trim(), mRank);
  setRanked(ent, "zoteroCollection", String(p.zotero_collection || "").trim(), mRank);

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

function compareDefault(a, b) {
  const ya = Number(a.year || 0);
  const yb = Number(b.year || 0);
  if (yb !== ya) return yb - ya;
  if ((b.dateRead || "") !== (a.dateRead || "")) return (b.dateRead || "").localeCompare(a.dateRead || "");
  return a.title.localeCompare(b.title, "zh-CN");
}

function sortPapers(list, mode) {
  const arr = list.slice();
  if (mode === "priority") {
    return arr.sort((a, b) => {
      const pa = PRIO_SORT_WEIGHT[a.readingPriority] ?? 4;
      const pb = PRIO_SORT_WEIGHT[b.readingPriority] ?? 4;
      if (pa !== pb) return pa - pb;
      if ((b.rating || 0) !== (a.rating || 0)) return (b.rating || 0) - (a.rating || 0);
      return compareDefault(a, b);
    });
  }
  if (mode === "rating") {
    return arr.sort((a, b) => {
      if ((b.rating || 0) !== (a.rating || 0)) return (b.rating || 0) - (a.rating || 0);
      const pa = PRIO_SORT_WEIGHT[a.readingPriority] ?? 4;
      const pb = PRIO_SORT_WEIGHT[b.readingPriority] ?? 4;
      if (pa !== pb) return pa - pb;
      return compareDefault(a, b);
    });
  }
  if (mode === "year") {
    return arr.sort((a, b) => {
      const ya = Number(a.year || 0);
      const yb = Number(b.year || 0);
      if (yb !== ya) return yb - ya;
      const pa = PRIO_SORT_WEIGHT[a.readingPriority] ?? 4;
      const pb = PRIO_SORT_WEIGHT[b.readingPriority] ?? 4;
      if (pa !== pb) return pa - pb;
      if ((b.rating || 0) !== (a.rating || 0)) return (b.rating || 0) - (a.rating || 0);
      return compareDefault(a, b);
    });
  }
  return arr.sort(compareDefault);
}

const PAPER_ITEMS = Array.from(paperMap.values()).map(ent => {
  if (!ent.title) ent.title = ent.shortTitle || ent.stem;
  ent.status = inferStatus(ent);
  ent.secondaryDomains = ent.secondaryDomains.filter(d => d && d !== ent.domain);
  if (!ent.zoteroUri && ent.zoteroKey) ent.zoteroUri = `zotero://select/library/items/${ent.zoteroKey}`;
  if (!ent.zoteroPdfUri && ent.pdfKey) ent.zoteroPdfUri = `zotero://open-pdf/library/items/${ent.pdfKey}`;
  return ent;
}).sort(compareDefault);

// 3. Index Domains (MOC) and Concepts (Hover-Dictionary)
const KNOW_ITEMS = [];
for (const p of [...dv.pages(`"${DOMAINS_DIR}"`).array(), ...dv.pages(`"${CONCEPTS_DIR}"`).array()]) {
  if (p.file.name.toUpperCase().startsWith("README")) continue;
  if (String(p.type || "").trim().toLowerCase() === "folder-guide") continue;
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

// Union domains across PAPER_ITEMS and KNOW_ITEMS (so empty Stage-1 Domain MOCs are selectable too)
const domainSet = new Set();
for (const x of PAPER_ITEMS) {
  if (x.domain) domainSet.add(x.domain);
  for (const sd of x.secondaryDomains) domainSet.add(sd);
}
for (const x of KNOW_ITEMS) {
  if (x.domain) domainSet.add(x.domain);
}
const DOMAINS = Array.from(domainSet).sort((a, b) => {
  const ca = PAPER_ITEMS.filter(x => x.domain === a || x.secondaryDomains.includes(a)).length;
  const cb = PAPER_ITEMS.filter(x => x.domain === b || x.secondaryDomains.includes(b)).length;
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

const VALID_TABS = ["全部", "已精读", "仅速览", "含组会", "领域与概念"];

// 5. Persistent UI State
const STATE_KEY = "__rlgPaperConsoleState_v2";
const saved = window[STATE_KEY] || window.__rlgPaperConsoleState_v1 || {};
const state = {
  tab: VALID_TABS.includes(saved.tab) ? saved.tab : "全部",
  domain: DOMAINS.includes(saved.domain) ? saved.domain : "全部",
  priority: ["全部", "A", "B", "C", "NONE"].includes(saved.priority) ? saved.priority : "全部",
  year: YEARS.includes(saved.year) ? saved.year : "全部",
  sort: SORT_DEFS.some(s => s.value === saved.sort) ? saved.sort : "default",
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

// 6. Scoped Styles (Centered Wide Layout, Obsidian Native Tokens, Light & Dark WCAG AA)
const root = dv.container;
root.empty();

const styleEl = root.createEl("style");
styleEl.textContent = `
/* Strictly scoped centered wide-page overrides for Paper Console (Default / Minimal / Border / AnuPpuccin) */
.rlg-paper-console-wide {
  --file-line-width: min(1480px, 100%) !important;
  --line-width: min(1480px, 100%) !important;
  --line-width-adaptive: min(1480px, 100%) !important;
  --max-width: min(1480px, 100%) !important;
  --readable-line-width: min(1480px, 100%) !important;
}
.markdown-preview-view.rlg-paper-console-wide {
  padding-top: 12px !important;
  padding-bottom: 14px !important;
}
.markdown-preview-view.rlg-paper-console-wide.is-readable-line-width .markdown-preview-sizer,
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-sizer,
.markdown-source-view.rlg-paper-console-wide .cm-content,
.markdown-source-view.rlg-paper-console-wide .cm-contentContainer {
  max-width: min(1480px, 100%) !important;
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
.markdown-preview-view.rlg-paper-console-wide .markdown-preview-pusher {
  height: 0 !important;
  margin: 0 !important;
}
/* Reclaim Reading View chrome ONLY (frontmatter stays editable in Source / Live Preview) */
.markdown-preview-view.rlg-paper-console-wide .inline-title,
.markdown-preview-view.rlg-paper-console-wide .metadata-container,
.markdown-preview-view.rlg-paper-console-wide .mod-header {
  display: none !important;
}

.rlg-wrap {
  /* Light semantic palette (WCAG AA >= 4.5:1) */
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

  --rlg-st-deep-bg: rgba(124, 58, 237, 0.10);
  --rlg-st-deep-fg: #6d28d9;
  --rlg-st-cited-bg: rgba(22, 163, 74, 0.11);
  --rlg-st-cited-fg: #15803d;
  --rlg-st-skimmed-bg: rgba(13, 148, 136, 0.10);
  --rlg-st-skimmed-fg: #0f766e;
  --rlg-st-dropped-bg: rgba(225, 29, 72, 0.10);
  --rlg-st-dropped-fg: #be123c;
  --rlg-warn-bd: rgba(225, 29, 72, 0.32);

  --rlg-shadow-card: 0 1px 2px rgba(0, 0, 0, 0.04);

  container-type: inline-size;
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 14px;
  color: var(--text-normal);
  outline: none;
}
.theme-dark .rlg-wrap {
  /* Dark semantic palette (WCAG AA >= 8.5:1) */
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

  --rlg-st-deep-bg: rgba(139, 92, 246, 0.20);
  --rlg-st-deep-fg: #c4b5fd;
  --rlg-st-cited-bg: rgba(34, 197, 94, 0.18);
  --rlg-st-cited-fg: #86efac;
  --rlg-st-skimmed-bg: rgba(20, 184, 166, 0.18);
  --rlg-st-skimmed-fg: #5eead4;
  --rlg-st-dropped-bg: rgba(251, 113, 133, 0.18);
  --rlg-st-dropped-fg: #fda4af;
  --rlg-warn-bd: rgba(251, 113, 133, 0.34);

  --rlg-shadow-card: 0 1px 3px rgba(0, 0, 0, 0.26);
}
.rlg-wrap *, .rlg-wrap *::before, .rlg-wrap *::after {
  box-sizing: border-box;
}

/* Tier 1: Console Header (Title + Live 5-Tab Switch + Kbd Hint) */
.rlg-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  min-height: 38px;
  flex-wrap: wrap;
}
.rlg-topbar-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  min-width: 0;
}
.rlg-title-group {
  display: flex;
  align-items: baseline;
  gap: 10px;
  white-space: nowrap;
}
.rlg-wrap .rlg-title {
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
.rlg-wrap button.rlg-tab {
  border: none;
  border-radius: 0;
  background: transparent;
  color: var(--text-muted);
  padding: 0 13px;
  height: 100%;
  font-size: 13.5px;
  font-weight: 500;
  box-shadow: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  cursor: pointer;
  font-family: inherit;
  transition: background 0.1s ease, color 0.1s ease, opacity 0.1s ease;
}
.rlg-wrap button.rlg-tab + button.rlg-tab {
  border-left: 1px solid var(--background-modifier-border);
}
.rlg-wrap button.rlg-tab:hover:not(.is-active) {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-wrap button.rlg-tab.is-active {
  background: var(--interactive-accent);
  color: var(--text-on-accent);
  font-weight: 600;
}
.rlg-wrap button.rlg-tab.is-zero:not(.is-active) {
  opacity: 0.54;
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
.rlg-wrap button.rlg-tab.is-active .rlg-tab-cnt {
  background: rgba(255, 255, 255, 0.22);
  color: var(--text-on-accent, #ffffff);
}
.rlg-tabs.is-filtered .rlg-tab:not(.is-active) .rlg-tab-cnt {
  color: var(--text-accent);
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.11);
}
.rlg-tabs.is-filtered .rlg-tab.is-zero:not(.is-active) .rlg-tab-cnt {
  color: var(--text-faint);
  background: var(--background-modifier-hover);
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
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  border: 1px solid var(--background-modifier-border);
  border-radius: 10px;
  background: var(--background-secondary);
  min-height: 48px;
}
.rlg-select-wrap {
  position: relative;
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
}
.rlg-wrap select.rlg-select {
  appearance: none;
  -webkit-appearance: none;
  height: 34px;
  padding: 0 28px 0 11px;
  border-radius: 7px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-modifier-form-field, var(--background-primary));
  background-image: none !important;
  box-shadow: none !important;
  color: var(--text-normal);
  font-size: 13px;
  font-family: inherit;
  font-weight: 500;
  cursor: pointer;
  line-height: 32px;
  white-space: nowrap;
  max-width: 220px;
}
.rlg-wrap select.rlg-select:hover {
  border-color: var(--interactive-accent);
}
.rlg-wrap select.rlg-select.is-active-filter {
  border-color: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.55);
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.08);
  color: var(--text-accent);
  font-weight: 600;
}
.theme-dark .rlg-wrap select.rlg-select.is-active-filter {
  background: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.16);
  border-color: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.58);
}
.rlg-select-chev {
  position: absolute;
  right: 9px;
  pointer-events: none;
  color: var(--text-faint);
  display: inline-flex;
  align-items: center;
}
.rlg-wrap select.rlg-select.is-active-filter + .rlg-select-chev {
  color: var(--text-accent);
}

.rlg-bar-sep {
  width: 1px;
  height: 20px;
  background: var(--background-modifier-border);
  margin: 0 2px;
  flex: 0 0 1px;
}

/* Bulletproof Flex Search Box (Zero Icon Overlap Under Any Obsidian Theme) */
.rlg-wrap .rlg-search-box {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 34px;
  flex: 1 1 220px;
  min-width: 180px;
  max-width: 360px;
  padding: 0 8px 0 11px;
  border-radius: 7px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-modifier-form-field, var(--background-primary));
  transition: border-color 0.12s ease, box-shadow 0.12s ease;
}
.rlg-wrap .rlg-search-box:focus-within {
  border-color: var(--interactive-accent);
  box-shadow: 0 0 0 2px rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.16);
}
.rlg-wrap .rlg-search-ico {
  flex: 0 0 auto;
  color: var(--text-faint);
  display: inline-flex;
  align-items: center;
  pointer-events: none;
}
.rlg-wrap .rlg-search-box input.rlg-input {
  flex: 1 1 auto;
  min-width: 0;
  width: 100%;
  height: 100% !important;
  border: none !important;
  background: transparent !important;
  background-image: none !important;
  box-shadow: none !important;
  padding: 0 !important;
  margin: 0 !important;
  color: var(--text-normal);
  font-size: 13px;
  font-family: inherit;
  outline: none !important;
  -webkit-appearance: none;
  appearance: none;
}
.rlg-wrap .rlg-search-box input.rlg-input::placeholder {
  color: var(--text-faint);
}
.rlg-wrap button.rlg-search-clear {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0 !important;
  margin: 0 !important;
  border: none !important;
  border-radius: 50%;
  background: transparent !important;
  box-shadow: none !important;
  color: var(--text-faint);
  cursor: pointer;
}
.rlg-wrap button.rlg-search-clear:hover {
  background: var(--background-modifier-hover) !important;
  color: var(--text-normal);
}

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
}
.rlg-check input[type="checkbox"] {
  width: 15px;
  height: 15px;
  margin: 0;
  cursor: pointer;
  accent-color: var(--interactive-accent);
}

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
  border: 1px solid rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.30);
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.08);
  color: var(--text-accent);
  font-weight: 500;
}
.theme-dark .rlg-scope-pill {
  background: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.16);
  border-color: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.38);
}
.rlg-scope-pill strong {
  font-weight: 700;
}
.rlg-scope-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--interactive-accent);
  flex: 0 0 auto;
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

/* Main Split Workspace (Equal-Height Columns) */
.rlg-main {
  display: grid;
  grid-template-columns: minmax(340px, clamp(360px, 27%, 420px)) minmax(0, 1fr);
  gap: 14px;
  align-items: stretch;
}
.rlg-nav,
.rlg-reader {
  height: var(--rlg-pane-h, clamp(560px, calc(100vh - 188px), 1180px));
  min-height: 0;
}

@container (max-width: 1160px) {
  .rlg-kbd-hint { display: none; }
  .rlg-main { grid-template-columns: minmax(300px, 344px) minmax(0, 1fr); }
}
@container (max-width: 860px) {
  .rlg-main { grid-template-columns: 1fr; }
  .rlg-nav { height: auto; max-height: 44vh; }
  .rlg-reader { height: auto; min-height: 56vh; max-height: 78vh; }
  .rlg-bar-sep { display: none; }
  .rlg-wrap .rlg-search-box { max-width: none; flex: 1 1 220px; }
}
@media (max-width: 860px) {
  .rlg-main { grid-template-columns: 1fr; }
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
  border-bottom: 1px solid var(--background-modifier-border);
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
  align-items: center;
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
.rlg-item.is-indented {
  margin-left: 10px;
}
.rlg-item:hover {
  background: var(--background-modifier-hover);
}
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
  flex-wrap: wrap;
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
.rlg-doc-tags {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: 0 0 auto;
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

/* Semantic Pills (Priority, Star Rating, Status, Knowledge) */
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
.rlg-pill-prio-a {
  background: var(--rlg-prio-a-bg);
  border-color: var(--rlg-prio-a-bd);
  color: var(--rlg-prio-a-fg);
}
.rlg-pill-prio-b {
  background: var(--rlg-prio-b-bg);
  border-color: var(--rlg-prio-b-bd);
  color: var(--rlg-prio-b-fg);
}
.rlg-pill-prio-c {
  background: var(--rlg-prio-c-bg);
  border-color: var(--rlg-prio-c-bd);
  color: var(--rlg-prio-c-fg);
}
.rlg-pill-star {
  background: var(--rlg-star-bg);
  border-color: var(--rlg-star-bd);
  color: var(--rlg-star-fg);
  font-variant-numeric: tabular-nums;
  padding: 0 6px;
}
.rlg-pill-star svg {
  color: var(--rlg-star-fill);
  flex: 0 0 auto;
}
.rlg-pill-deep { background: var(--rlg-st-deep-bg); color: var(--rlg-st-deep-fg); }
.rlg-pill-cited { background: var(--rlg-st-cited-bg); color: var(--rlg-st-cited-fg); }
.rlg-pill-skimmed { background: var(--rlg-st-skimmed-bg); color: var(--rlg-st-skimmed-fg); }
.rlg-pill-dropped { background: var(--rlg-st-dropped-bg); color: var(--rlg-st-dropped-fg); }
.rlg-pill-domain { background: var(--rlg-st-cited-bg); color: var(--rlg-st-cited-fg); }
.rlg-pill-concept { background: var(--rlg-st-skimmed-bg); color: var(--rlg-st-skimmed-fg); }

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
  color: var(--rlg-st-dropped-fg);
  border-color: var(--rlg-warn-bd);
  background: var(--rlg-st-dropped-bg);
  font-weight: 500;
}

/* Right Reader Pane (Pinned 2-Row Header + Academic Note Body) */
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
.rlg-meta-chip.is-click {
  cursor: pointer;
}
.rlg-meta-chip.is-click:hover {
  background: var(--background-modifier-hover);
  color: var(--text-normal);
  border-color: var(--interactive-accent);
}
.rlg-meta-chip.is-domain {
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.08);
  border-color: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.28);
  color: var(--text-accent);
  font-weight: 500;
}
.theme-dark .rlg-meta-chip.is-domain {
  background: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.16);
  border-color: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.36);
}
.rlg-hd-sep {
  width: 1px;
  height: 18px;
  background: var(--background-modifier-border);
  margin: 0 2px;
}

.rlg-hd-row2 {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 18px;
  border-top: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
}
.rlg-role-tabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.rlg-wrap button.rlg-role-tab {
  height: 30px;
  padding: 0 13px;
  border-radius: 6px;
  border: 1px solid transparent;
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
  box-shadow: none;
}
.rlg-wrap button.rlg-role-tab:hover:not(:disabled) {
  color: var(--text-normal);
  background: var(--background-modifier-hover);
}
.rlg-wrap button.rlg-role-tab.is-active {
  color: var(--text-accent);
  font-weight: 600;
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.10);
  border-color: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.32);
}
.theme-dark .rlg-wrap button.rlg-role-tab.is-active {
  background: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.18);
  border-color: rgba(var(--interactive-accent-rgb, 127, 109, 242), 0.42);
}
.rlg-wrap button.rlg-role-tab:disabled,
.rlg-wrap button.rlg-role-tab.is-disabled {
  border: 1px dashed var(--background-modifier-border);
  color: var(--text-faint);
  opacity: 0.68;
  cursor: not-allowed;
  background: transparent;
}
.theme-dark .rlg-wrap button.rlg-role-tab:disabled,
.theme-dark .rlg-wrap button.rlg-role-tab.is-disabled {
  border-color: #4c4e55;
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
.rlg-role-hint.is-warn {
  color: var(--rlg-st-dropped-fg);
}

.rlg-wrap button.rlg-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid var(--background-modifier-border);
  background: var(--background-primary);
  color: var(--text-normal);
  font-size: 12.5px;
  font-weight: 500;
  font-family: inherit;
  cursor: pointer;
  box-shadow: none;
  white-space: nowrap;
}
.rlg-wrap button.rlg-btn-reset {
  height: 32px;
  padding: 0 11px;
  font-size: 13px;
}
.rlg-wrap button.rlg-btn-icon {
  width: 30px;
  padding: 0;
}
.rlg-wrap button.rlg-btn:hover:not(:disabled) {
  background: var(--background-modifier-hover);
}
.rlg-wrap button.rlg-btn:disabled {
  opacity: 0.42;
  cursor: not-allowed;
}
.rlg-wrap button.rlg-btn-back {
  background: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.10);
  border-color: rgba(var(--interactive-accent-rgb, 124, 92, 255), 0.32);
  color: var(--text-accent);
  font-weight: 600;
}

.rlg-reader-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-x: auto;
  font-size: var(--font-text-size, 15.5px);
  line-height: 1.72;
  padding: 22px 34px 36px;
}
.rlg-reader-body h1 {
  margin-top: 0.1em;
  font-size: 1.38em;
}
.rlg-reader-body h2 {
  margin-top: 1.2em;
  font-size: 1.12em;
  border-bottom: 1px solid var(--background-modifier-border);
  padding-bottom: 5px;
}
.rlg-reader-body table {
  max-width: 100%;
}
.rlg-reader-body img {
  max-width: 100%;
  height: auto;
  border-radius: 5px;
}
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
  line-height: 1.6;
}
`;

// 7. Build DOM Skeleton (Two-Tier Header matching approved mockup)
const wrap = root.createDiv({ cls: "rlg-wrap" });
wrap.tabIndex = 0;

// Tier 1: Title + Live 5-Tab Switch + Kbd Hint
const topbar = wrap.createDiv({ cls: "rlg-topbar" });
const topbarLeft = topbar.createDiv({ cls: "rlg-topbar-left" });

const titleGroup = topbarLeft.createDiv({ cls: "rlg-title-group" });
titleGroup.createEl("h1", { text: "论文控制台", cls: "rlg-title" });
titleGroup.createSpan({ text: "单篇三文档 · 页内切换", cls: "rlg-subtitle" });

const tabBox = topbarLeft.createDiv({ cls: "rlg-tabs" });
const TAB_SPEC = [
  { key: "全部", label: "全部" },
  { key: "已精读", label: "已精读" },
  { key: "仅速览", label: "仅速览" },
  { key: "含组会", label: "含组会" },
  { key: "领域与概念", label: "领域与概念" },
];
const tabButtons = {};
const tabCountEls = {};
for (const spec of TAB_SPEC) {
  const btn = tabBox.createEl("button", { cls: "rlg-tab" });
  btn.createSpan({ text: spec.label });
  const cntEl = btn.createSpan({ text: "0", cls: "rlg-tab-cnt" });
  btn.addEventListener("click", () => {
    state.tab = spec.key;
    saveState();
    refresh();
  });
  tabButtons[spec.key] = btn;
  tabCountEls[spec.key] = cntEl;
}

const kbdHint = topbar.createDiv({ cls: "rlg-kbd-hint" });
kbdHint.innerHTML = `<span class="rlg-kbd">↑</span><span class="rlg-kbd">↓</span><span>切篇</span><span style="opacity:.45">·</span><span class="rlg-kbd">Alt</span>+<span class="rlg-kbd">1-3</span><span>切视角</span>`;

// Tier 2: Unified Filter & Search Bar
const bar = wrap.createDiv({ cls: "rlg-bar" });

function makeSelectWrap(parent) {
  const w = parent.createDiv({ cls: "rlg-select-wrap" });
  const sel = w.createEl("select", { cls: "rlg-select" });
  const chev = w.createSpan({ cls: "rlg-select-chev" });
  chev.innerHTML = ICONS.chevDown;
  return { wrapEl: w, sel };
}

const { wrapEl: domainWrap, sel: domainSel } = makeSelectWrap(bar);
domainSel.createEl("option", { value: "全部", text: "全部方向" });
for (const d of DOMAINS) domainSel.createEl("option", { value: d, text: d });
domainSel.value = state.domain;
domainSel.addEventListener("change", () => {
  state.domain = domainSel.value;
  saveState();
  refresh();
});

const { wrapEl: prioWrap, sel: prioSel } = makeSelectWrap(bar);
prioSel.createEl("option", { value: "全部", text: "全部契合度" });
prioSel.createEl("option", { value: "A", text: "A 级核心" });
prioSel.createEl("option", { value: "B", text: "B 级参考" });
prioSel.createEl("option", { value: "C", text: "C 级了解" });
prioSel.createEl("option", { value: "NONE", text: "未评级" });
prioSel.value = state.priority;
prioSel.addEventListener("change", () => {
  state.priority = prioSel.value;
  saveState();
  refresh();
});

const { wrapEl: yearWrap, sel: yearSel } = makeSelectWrap(bar);
yearSel.createEl("option", { value: "全部", text: "全部年份" });
for (const y of YEARS) yearSel.createEl("option", { value: y, text: `${y} 年` });
yearSel.value = state.year;
yearSel.addEventListener("change", () => {
  state.year = yearSel.value;
  saveState();
  refresh();
});

const { wrapEl: sortWrap, sel: sortSel } = makeSelectWrap(bar);
for (const s of SORT_DEFS) sortSel.createEl("option", { value: s.value, text: s.label });
sortSel.value = state.sort;
sortSel.addEventListener("change", () => {
  state.sort = sortSel.value;
  saveState();
  refresh();
});

bar.createSpan({ cls: "rlg-bar-sep" });

const searchBox = bar.createDiv({ cls: "rlg-search-box" });
const searchIco = searchBox.createSpan({ cls: "rlg-search-ico" });
searchIco.innerHTML = ICONS.search;
const searchInput = searchBox.createEl("input", {
  cls: "rlg-input",
  type: "text",
  placeholder: "搜标题 / 引用键 / Key…",
  value: state.query,
});
searchInput.setAttribute("autocomplete", "off");
searchInput.setAttribute("spellcheck", "false");

const searchClearBtn = searchBox.createEl("button", { cls: "rlg-search-clear" });
searchClearBtn.type = "button";
searchClearBtn.innerHTML = ICONS.x;
searchClearBtn.title = "清空搜索";
searchClearBtn.setAttribute("aria-label", "清空搜索");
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
  } else if (e.key === "Escape") {
    clearTimeout(searchTimer);
    if (searchInput.value || state.query) {
      searchInput.value = "";
      searchClearBtn.style.display = "none";
      state.query = "";
      saveState();
      refresh();
    } else {
      searchInput.blur?.();
    }
  }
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

const barRight = bar.createDiv({ cls: "rlg-bar-right" });
const statsBox = barRight.createDiv({ cls: "rlg-stats" });

const resetBtn = barRight.createEl("button", { cls: "rlg-btn rlg-btn-reset" });
resetBtn.innerHTML = `${ICONS.reset}<span>重置</span>`;
resetBtn.style.display = "none";
resetBtn.addEventListener("click", () => {
  clearTimeout(searchTimer);
  state.tab = "全部";
  state.domain = "全部";
  state.priority = "全部";
  state.year = "全部";
  state.sort = "default";
  state.query = "";
  state.history = [];
  domainSel.value = "全部";
  prioSel.value = "全部";
  yearSel.value = "全部";
  sortSel.value = "default";
  searchInput.value = "";
  searchClearBtn.style.display = "none";
  saveState();
  refresh();
});

// Main 2-column grid
const main = wrap.createDiv({ cls: "rlg-main" });
const navEl = main.createDiv({ cls: "rlg-nav" });
const navSubHd = navEl.createDiv({ cls: "rlg-nav-subhd" });
const navListEl = navEl.createDiv({ cls: "rlg-nav-list" });

const readerEl = main.createDiv({ cls: "rlg-reader" });
const readerHd = readerEl.createDiv({ cls: "rlg-reader-hd" });
const readerBody = readerEl.createDiv({ cls: "rlg-reader-body" });

readerBody.addEventListener("scroll", () => {
  const ent = ENTITY_BY_ID.get(state.selectedId);
  const fpath = activeFilePath(ent, state.role);
  if (fpath) {
    state.scrollKey = fpath;
    state.scrollTop = readerBody.scrollTop;
    saveState();
  }
});

// Dynamic pane height synced to Obsidian's Reading View viewport (lazily binds ResizeObserver once Dataview mounts root)
let heightRoBound = false;
let windowResizeBound = false;
function ensureHeightObservers(pv) {
  if (!heightRoBound && pv && typeof ResizeObserver === "function") {
    heightRoBound = true;
    const ro = new ResizeObserver(() => updatePaneHeight());
    ro.observe(pv);
    ro.observe(topbar);
    ro.observe(bar);
    dv.component?.register?.(() => ro.disconnect());
  }
  if (!windowResizeBound && typeof window !== "undefined" && typeof window.addEventListener === "function") {
    windowResizeBound = true;
    window.addEventListener("resize", updatePaneHeight);
    dv.component?.register?.(() => window.removeEventListener("resize", updatePaneHeight));
  }
}
function updatePaneHeight() {
  const pv = root.closest?.(".markdown-preview-view");
  ensureHeightObservers(pv);
  if (!pv || !pv.clientHeight) return;
  const cs = typeof getComputedStyle === "function" ? getComputedStyle(pv) : null;
  const padTop = cs ? (parseFloat(cs.paddingTop) || 0) : 10;
  const padBot = cs ? (parseFloat(cs.paddingBottom) || 0) : 14;
  let avail = 0;
  if (typeof pv.getBoundingClientRect === "function" && typeof main.getBoundingClientRect === "function") {
    const pvRect = pv.getBoundingClientRect();
    const mainRect = main.getBoundingClientRect();
    const mainOffset = mainRect.top - pvRect.top + (pv.scrollTop || 0);
    if (pvRect.height > 0 && mainOffset > 0) {
      avail = Math.floor(pv.clientHeight - mainOffset - padBot - 4);
    }
  }
  if (!(avail > 0)) {
    const topH = topbar.offsetHeight || 38;
    const barH = bar.offsetHeight || 48;
    avail = Math.floor(pv.clientHeight - topH - barH - padTop - padBot - 24);
  }
  wrap.style.setProperty("--rlg-pane-h", `${Math.max(460, avail)}px`);
}
updatePaneHeight();

let currentList = [];
let snippetById = new Map();
let refreshSeq = 0;
let renderSeq = 0;
let activePartialComp = null;

// Rendered DOM + Component LRU cache (instant switching across recent notes & role tabs)
const MAX_RENDER_CACHE = 12;
const renderCache = new Map();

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

    if (!inBlock && bufLen >= target * 0.45 && /^#{1,3}\s+/.test(line)) {
      flush();
    }

    buf.push(line);
    bufLen += line.length + 1;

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

function makeItemCard(ent, indented = false) {
  const card = document.createElement("div");
  card.className = `rlg-item${indented ? " is-indented" : ""}${ent.id === state.selectedId ? " is-selected" : ""}`;
  card.dataset.id = ent.id;

  const row1 = card.createDiv({ cls: "rlg-item-row1" });
  const badges = row1.createDiv({ cls: "rlg-item-badges" });

  if (ent.entityKind === "paper") {
    if (ent.readingPriority && PRIORITY_META[ent.readingPriority]) {
      const pm = PRIORITY_META[ent.readingPriority];
      badges.createSpan({ text: pm.label, cls: `rlg-pill ${pm.pillCls}` });
    }
    makeStarPill(badges, ent.rating);
    const sm = STATUS_META[ent.status] || STATUS_META["skimmed"];
    badges.createSpan({ text: sm.label, cls: `rlg-pill ${sm.pillCls}` });
    if (ent.year) row1.createSpan({ text: ent.year, cls: "rlg-year" });

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    const row3 = card.createDiv({ cls: "rlg-item-row3" });
    const subParts = [];
    if (ent.venue) subParts.push(ent.venue);
    if (ent.citekey) subParts.push(ent.citekey);
    else if (ent.zoteroKey) subParts.push(ent.zoteroKey);
    if (!indented && ent.domain) subParts.push(ent.domain);
    const subDiv = row3.createDiv({ cls: "rlg-item-sub" });
    subDiv.innerHTML = highlightText(subParts.join(" · ") || ent.stem, state.query);

    const docTags = row3.createDiv({ cls: "rlg-doc-tags" });
    for (const b of paperRoleBadges(ent)) {
      docTags.createSpan({ text: b.text, cls: `rlg-res-tag${b.warn ? " is-warn" : ""}` });
    }
  } else {
    const km = KNOW_META[ent.knowType] || KNOW_META["domain-moc"];
    badges.createSpan({ text: km.label, cls: `rlg-pill ${km.pillCls}` });
    row1.createSpan({ text: ent.knowType === "domain-moc" ? "MOC" : "词卡", cls: "rlg-res-tag" });

    const titleDiv = card.createDiv({ cls: "rlg-item-title" });
    titleDiv.innerHTML = highlightText(ent.title, state.query);

    let subText = ent.domain;
    if (ent.knowType === "domain-moc") {
      const total = PAPER_ITEMS.filter(x => matchesDomain(x, ent.domain)).length;
      const deep = PAPER_ITEMS.filter(x => matchesDomain(x, ent.domain) && isDeepPaper(x)).length;
      subText = `共 ${total} 篇 · 已精读 ${deep}`;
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

function matchesDomain(item, dom) {
  if (dom === "全部") return true;
  if (item.domain === dom) return true;
  return Array.isArray(item.secondaryDomains) && item.secondaryDomains.includes(dom);
}

async function computeFacetPools() {
  const nextSnippets = new Map();
  const q = state.query.toLowerCase();

  // 1. Base paper pool passing all non-tab filters (domain, priority, year, query + searchBody)
  const basePapers = [];
  for (const item of PAPER_ITEMS) {
    if (!matchesDomain(item, state.domain)) continue;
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
        item.secondaryDomains.join(" "),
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
        nextSnippets.set(item.id, extractSnippet(hitBody, state.query));
      }
    }
    basePapers.push(item);
  }

  // 2. Base knowledge pool passing domain + query (+ searchBody)
  const baseKnowledge = [];
  for (const item of KNOW_ITEMS) {
    if (state.domain !== "全部" && item.domain !== state.domain) continue;
    if (q) {
      const hay = `${item.title} ${item.name} ${item.domain} ${item.aliases.join(" ")} ${item.priorBackground}`.toLowerCase();
      if (!hay.includes(q)) {
        if (!state.searchBody) continue;
        const body = await loadBody(item.path);
        if (!body.toLowerCase().includes(q)) continue;
        nextSnippets.set(item.id, extractSnippet(body, state.query));
      }
    }
    baseKnowledge.push(item);
  }

  return { basePapers, baseKnowledge, nextSnippets };
}

function renderNav(list) {
  navSubHd.empty();
  navSubHd.className = "rlg-nav-subhd";
  navListEl.empty();

  if (!list.length) {
    navSubHd.className = "rlg-nav-subhd rlg-flat-note";
    navSubHd.innerHTML = `<span>匹配 <strong>0</strong> 项</span><span>${escapeHtml(SORT_LABELS[state.sort] || "默认排序")}</span>`;
    const emptyMsg = ALL_ENTITIES.length === 0
      ? `当前 ${NOTES_DIR}/ 暂无笔记，先用 research-lets-go 速览或精读第一篇论文即可自动汇总到这里。`
      : "没有符合当前筛选条件的文献";
    navListEl.createDiv({ text: emptyMsg, cls: "rlg-empty" });
    return [];
  }

  // Knowledge tab: grouped by Domains / Concepts (flat when searching or filtering domain)
  if (state.tab === "领域与概念") {
    if (state.query || state.domain !== "全部") {
      navSubHd.className = "rlg-nav-subhd rlg-flat-note";
      navSubHd.innerHTML = `<span>命中 <strong>${list.length}</strong> 项</span><span>领域与概念</span>`;
      for (const item of list) navListEl.appendChild(makeItemCard(item, false));
      return list.slice();
    }
    navSubHd.innerHTML = `<span>知识地图与概念 · <strong>${list.length}</strong> 项</span><span>按类型分组</span>`;
    const visual = [];
    for (const kt of ["domain-moc", "concept"]) {
      const grp = list.filter(x => x.knowType === kt);
      if (!grp.length) continue;
      const km = KNOW_META[kt];
      const cKey = `K:${kt}`;
      const collapsed = Boolean(state.collapsed[cKey]);
      const hd = navListEl.createDiv({ cls: "rlg-domain-hd" });
      const hdL = hd.createSpan({ cls: "rlg-domain-hd-l" });
      hdL.innerHTML = `<span class="rlg-domain-chev">${collapsed ? ICONS.chevRight : ICONS.chevDown}</span><span>${escapeHtml(km.group)}</span>`;
      hd.createSpan({ text: String(grp.length), cls: "rlg-cnt-chip" });
      hd.addEventListener("click", () => {
        state.collapsed[cKey] = !collapsed;
        saveState();
        currentList = renderNav(list);
      });
      for (const item of grp) {
        visual.push(item);
        if (!collapsed) navListEl.appendChild(makeItemCard(item, false));
      }
    }
    return visual;
  }

  // Flat sorted/highlighted list whenever any tab/dropdown/sort/search is active
  const useTree = state.tab === "全部"
    && state.domain === "全部"
    && state.priority === "全部"
    && state.year === "全部"
    && state.sort === "default"
    && !state.query;

  if (!useTree) {
    navSubHd.className = "rlg-nav-subhd rlg-flat-note";
    const sortLabel = SORT_LABELS[state.sort] || "默认排序";
    navSubHd.innerHTML = `<span>匹配 <strong>${list.length}</strong> 篇</span><span>${escapeHtml(sortLabel)}</span>`;
    for (const item of list) navListEl.appendChild(makeItemCard(item, false));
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

  navSubHd.innerHTML = `<span>按方向分组 · <strong>${sortedDomains.length}</strong> 类</span><span>默认排序</span>`;

  for (const dom of sortedDomains) {
    const arr = domainBuckets.get(dom);
    const dKey = `D:${dom}`;
    const dCollapsed = Boolean(state.collapsed[dKey]);

    const dHd = navListEl.createDiv({ cls: "rlg-domain-hd" });
    const dHdL = dHd.createSpan({ cls: "rlg-domain-hd-l" });
    dHdL.innerHTML = `<span class="rlg-domain-chev">${dCollapsed ? ICONS.chevRight : ICONS.chevDown}</span><span>${escapeHtml(dom)}</span>`;
    dHd.createSpan({ text: String(arr.length), cls: "rlg-cnt-chip" });
    dHd.addEventListener("click", () => {
      state.collapsed[dKey] = !dCollapsed;
      saveState();
      currentList = renderNav(list);
    });

    for (const item of arr) {
      visual.push(item);
      if (!dCollapsed) navListEl.appendChild(makeItemCard(item, true));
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

  // Pinned Header Row 1: Meta + Global Actions
  const row1 = readerHd.createDiv({ cls: "rlg-hd-row1" });
  const meta = row1.createDiv({ cls: "rlg-hd-meta" });

  if (state.history.length > 0) {
    const prevRec = state.history[state.history.length - 1];
    const prevEnt = ENTITY_BY_ID.get(prevRec.id);
    const shortName = prevEnt ? prevEnt.title.slice(0, 10) + (prevEnt.title.length > 10 ? "…" : "") : "上一篇";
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
    makeStarPill(meta, ent.rating);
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
  const prevBtn = actions.createEl("button", { cls: "rlg-btn rlg-btn-icon" });
  prevBtn.innerHTML = ICONS.prev;
  prevBtn.title = "上一篇 (↑)";
  prevBtn.disabled = idx <= 0;
  prevBtn.addEventListener("click", () => {
    if (idx > 0) selectEntity(currentList[idx - 1].id, state.role, true, false);
  });

  const nextBtn = actions.createEl("button", { cls: "rlg-btn rlg-btn-icon" });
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

  // Pinned Header Row 2: 3-Slot Role Switcher (Brief / Notes / AdvisorQA; dashed when absent)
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
      hintEl.innerHTML = `${ICONS.warn}<span>仅摘要 · 审稿暂缓</span>`;
    } else if (effRole === "notes" && ent.reviewerDecision) {
      hintEl.innerHTML = `${ICONS.link}<span>审稿：${escapeHtml(ent.reviewerDecision)}</span>`;
    } else {
      hintEl.innerHTML = `${ICONS.link}<span>双链页内切 · Ctrl 新开</span>`;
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
    hintEl.innerHTML = `${ICONS.link}<span>双链点选 · 页内打开</span>`;
  }

  // Fast Path: LRU Rendered DOM Cache Hit (instant <2ms switch, zero MathJax/Mermaid re-parse)
  const curMtime = getFileMtime(fpath);
  const cachedDoc = renderCache.get(fpath);
  if (cachedDoc && cachedDoc.mtime === curMtime) {
    renderCache.delete(fpath);
    renderCache.set(fpath, cachedDoc);
    readerBody.appendChild(cachedDoc.wrapper);
    readerBody.scrollTop = sameScroll ? state.scrollTop : 0;
    return;
  }
  if (cachedDoc) evictRenderCacheEntry(fpath);

  // Paint-First Yield: paint card selection + reader header before heavy Markdown/MathJax/Mermaid work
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

  const firstChunkEl = await renderOneChunk(chunks[0] || "", 0);
  if (seq !== renderSeq) {
    unloadCompSafe(ownedComp);
    if (activePartialComp === ownedComp) activePartialComp = null;
    return;
  }
  detachChildren(readerBody);
  wrapper.appendChild(firstChunkEl);
  readerBody.appendChild(wrapper);
  readerBody.scrollTop = sameScroll ? state.scrollTop : 0;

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
  if (sameScroll && state.scrollTop > 0) readerBody.scrollTop = state.scrollTop;
  putRenderCache(fpath, { fpath, mtime: curMtime, wrapper, comp: ownedComp });
}

function resetFiltersForNavigation(targetEnt) {
  clearTimeout(searchTimer);
  state.tab = targetEnt.entityKind === "knowledge" ? "领域与概念" : "全部";
  state.domain = "全部";
  state.priority = "全部";
  state.year = "全部";
  state.sort = "default";
  state.query = "";
  domainSel.value = "全部";
  prioSel.value = "全部";
  yearSel.value = "全部";
  sortSel.value = "default";
  searchInput.value = "";
  searchClearBtn.style.display = "none";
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
    navListEl.querySelectorAll(".rlg-item").forEach(el => {
      el.classList.toggle("is-selected", el.dataset.id === id);
    });
  }
  const activeEl = navListEl.querySelector(".rlg-item.is-selected");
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
  prioWrap.style.display = isKnowledgeTab ? "none" : "";
  yearWrap.style.display = isKnowledgeTab ? "none" : "";
  sortWrap.style.display = isKnowledgeTab ? "none" : "";

  domainSel.classList.toggle("is-active-filter", state.domain !== "全部");
  prioSel.classList.toggle("is-active-filter", state.priority !== "全部");
  yearSel.classList.toggle("is-active-filter", state.year !== "全部");
  sortSel.classList.toggle("is-active-filter", state.sort !== "default");

  const hasNonTabFilter = state.domain !== "全部"
    || state.priority !== "全部"
    || state.year !== "全部"
    || Boolean(state.query);
  const hasKnowledgeFilter = state.domain !== "全部" || Boolean(state.query);
  const hasFilter = state.tab !== "全部" || hasNonTabFilter || state.sort !== "default";
  resetBtn.style.display = hasFilter ? "" : "none";

  const { basePapers, baseKnowledge, nextSnippets } = await computeFacetPools();
  if (myRefresh !== refreshSeq) return;
  snippetById = nextSnippets;

  // Dynamic faceted counts across all 5 tabs
  const liveCounts = {
    "全部": basePapers.length,
    "已精读": basePapers.filter(isDeepPaper).length,
    "仅速览": basePapers.filter(isBriefOnlyPaper).length,
    "含组会": basePapers.filter(x => Boolean(x.roles.advisorQa)).length,
    "领域与概念": baseKnowledge.length,
  };
  tabBox.classList.toggle("is-filtered", hasNonTabFilter);
  for (const spec of TAB_SPEC) {
    const cnt = liveCounts[spec.key] ?? 0;
    tabCountEls[spec.key].textContent = String(cnt);
    tabButtons[spec.key].classList.toggle("is-zero", cnt === 0);
  }

  let filtered;
  if (isKnowledgeTab) {
    filtered = baseKnowledge.slice();
  } else {
    let tabPool = basePapers;
    if (state.tab === "已精读") tabPool = basePapers.filter(isDeepPaper);
    else if (state.tab === "仅速览") tabPool = basePapers.filter(isBriefOnlyPaper);
    else if (state.tab === "含组会") tabPool = basePapers.filter(x => Boolean(x.roles.advisorQa));
    filtered = sortPapers(tabPool, state.sort);
  }

  // Dynamic summary / active-scope pill
  statsBox.empty();
  if (isKnowledgeTab) {
    if (hasKnowledgeFilter) {
      statsBox.innerHTML = `<span class="rlg-scope-pill" role="status" aria-atomic="true"><span class="rlg-scope-dot"></span><span>当前 <strong>${filtered.length}</strong> / 共 ${KNOW_ITEMS.length}</span></span>`;
    } else {
      const m = baseKnowledge.filter(x => x.knowType === "domain-moc").length;
      const c = baseKnowledge.filter(x => x.knowType === "concept").length;
      statsBox.innerHTML = `<span class="rlg-summary-quiet">地图 <strong>${m}</strong> · 概念 <strong>${c}</strong></span>`;
    }
  } else {
    if (hasNonTabFilter || state.tab !== "全部") {
      statsBox.innerHTML = `<span class="rlg-scope-pill" role="status" aria-atomic="true"><span class="rlg-scope-dot"></span><span>当前 <strong>${filtered.length}</strong> / 共 ${PAPER_ITEMS.length}</span></span>`;
    } else {
      statsBox.innerHTML = `<span class="rlg-summary-quiet">共 <strong>${liveCounts["全部"]}</strong> 篇 · 精读 <strong>${liveCounts["已精读"]}</strong></span>`;
    }
  }

  currentList = renderNav(filtered);
  if (currentList.length && !currentList.some(x => x.id === state.selectedId)) {
    state.selectedId = currentList[0].id;
    if (expandAncestors(currentList[0])) {
      currentList = renderNav(filtered);
    } else {
      navListEl.querySelectorAll(".rlg-item").forEach(el => {
        el.classList.toggle("is-selected", el.dataset.id === state.selectedId);
      });
    }
  }
  await renderReader(preserveScroll);
  updatePaneHeight();
  if (typeof requestAnimationFrame === "function") {
    requestAnimationFrame(() => updatePaneHeight());
  }
}

// Keyboard navigation: Up/Down switch paper, Alt+1..3 switch role tab
wrap.addEventListener("keydown", (e) => {
  if (e.target === searchInput || e.target?.tagName === "SELECT" || e.target?.tagName === "INPUT" || e.target?.tagName === "TEXTAREA") return;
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
