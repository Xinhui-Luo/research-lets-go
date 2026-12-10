---
title: "出发山海 · 科研启动台（Departure Home）"
type: "dashboard-launchpad"
cssclasses:
  - rlg-departure-home
tags:
  - dashboard
  - research-lets-go
---

```dataviewjs
// 可选配置：如果你在 obsidian.config.local.json 中自定义了目录名，修改下面配置即可
const DASHBOARD_DIR = "00_Dashboard";
const NOTES_DIR = "01_AI_Papers/Notes";
const IDEA_INBOX_DIR = "02_My_Ideas/Inbox";
const IDEA_SPARKS_DIR = "02_My_Ideas/Sparks";
const IDEA_QUESTIONS_DIR = "02_My_Ideas/Questions";
const DAILY_LOGS_DIR = "03_Daily_Logs";
const SELF_PATH = dv.current()?.file?.path || `${DASHBOARD_DIR}/Departure_Home.md`;

const obsidianApp = dv.app || app;
const VAULT_NAME_KEY = String(obsidianApp?.vault?.getName?.() || "default");
const PREFS_KEY = `rlg_departure_home_prefs_v3::${VAULT_NAME_KEY}::${SELF_PATH}`;

const DEFAULT_PREFS = {
  palette: "pastel",   // "pastel" | "sage" | "ink"
  grid: "fine",        // "fine" (细格) | "coarse" (疏格)
  paused: false,
  autoPin: true,
};

function loadPrefs() {
  let raw = null;
  try {
    if (typeof localStorage !== "undefined" && localStorage?.getItem) {
      const s = localStorage.getItem(PREFS_KEY);
      if (s) raw = JSON.parse(s);
    }
  } catch (_) {}
  const src = raw && typeof raw === "object" ? raw : {};
  return {
    palette: ["pastel", "sage", "ink"].includes(src.palette) ? src.palette : DEFAULT_PREFS.palette,
    grid: ["fine", "coarse"].includes(src.grid) ? src.grid : DEFAULT_PREFS.grid,
    paused: Boolean(src.paused),
    autoPin: src.autoPin !== undefined ? Boolean(src.autoPin) : DEFAULT_PREFS.autoPin,
  };
}

const prefs = loadPrefs();
function savePrefs() {
  try {
    if (typeof localStorage !== "undefined" && localStorage?.setItem) {
      localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
    }
  } catch (_) {}
}

// ---------------------------------------------------------------------------
// 1. Utilities & Vault Indexing
// ---------------------------------------------------------------------------
function fmtToday() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function fmtPageDate(p) {
  const raw = p?.created || p?.date || p?.date_read || "";
  if (raw && typeof raw === "object" && typeof raw.toFormat === "function") {
    return raw.toFormat("yyyy-MM-dd");
  }
  const m = String(raw || "").match(/^\d{4}-\d{2}-\d{2}/);
  if (m) return m[0];
  const ct = p?.file?.ctime;
  if (ct && typeof ct.toFormat === "function") return ct.toFormat("yyyy-MM-dd");
  return "";
}

function isGuidePage(p) {
  const name = String(p?.file?.name || "");
  const t = String(p?.type || "").trim().toLowerCase();
  return /^README/i.test(name) || t === "folder-guide";
}

function getTimeGreeting() {
  const h = new Date().getHours();
  if (h < 6) return "夜深了，记得早点休息";
  if (h < 11) return "早安，今天也从容出发";
  if (h < 14) return "午安，顺手记下灵光一现";
  if (h < 18) return "下午好，稳步推进每一步";
  return "晚上好，把今天的想法轻轻收好";
}

function sanitizeSlug(raw) {
  const cleaned = String(raw || "")
    .replace(/[\r\n\t]+/g, " ")
    .replace(/[\\/:*?"<>|#^[\]…]+/g, " ")
    .replace(/\s+/g, "-")
    .replace(/^[.\-]+|[.\-]+$/g, "")
    .slice(0, 32)
    .replace(/[.\-]+$/g, "");
  return cleaned || "quick-idea";
}

function deriveTitle(text) {
  const firstLine = String(text || "")
    .split(/\r?\n/)
    .map(s => s.replace(/^#+\s*/, "").trim())
    .find(Boolean) || "随手灵感";
  const compact = firstLine.replace(/\s+/g, " ");
  return compact.length > 36 ? compact.slice(0, 36).trim() + "…" : compact;
}

function vaultFileExists(path) {
  if (!path) return false;
  return Boolean(obsidianApp?.vault?.getAbstractFileByPath?.(path));
}

async function ensureFolder(folderPath) {
  const parts = String(folderPath || "").split("/").filter(Boolean);
  let cur = "";
  for (const part of parts) {
    cur = cur ? `${cur}/${part}` : part;
    if (!vaultFileExists(cur) && obsidianApp?.vault?.createFolder) {
      try {
        await obsidianApp.vault.createFolder(cur);
      } catch (_) {}
    }
  }
}

function nextUniqueMdPath(folder, stem) {
  const base = folder.replace(/\/+$/, "");
  let candidate = `${base}/${stem}.md`;
  let idx = 2;
  while (vaultFileExists(candidate) && idx < 999) {
    candidate = `${base}/${stem}-${idx}.md`;
    idx += 1;
  }
  return candidate;
}

function safePages(dirPath) {
  if (!dirPath || typeof dv?.pages !== "function") return [];
  try {
    const escaped = String(dirPath).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
    return dv.pages(`"${escaped}"`)?.array?.() || [];
  } catch (_) {
    return [];
  }
}

function openTarget(path, newLeaf = false, skipExistsCheck = false) {
  if (!path) return;
  if (!skipExistsCheck && !vaultFileExists(path)) {
    showToast(`未找到 ${path}，请确认目录配置或先初始化工作台`);
    return;
  }
  if (obsidianApp?.workspace?.openLinkText) {
    obsidianApp.workspace.openLinkText(path, SELF_PATH, newLeaf);
  }
}

function readVaultSnapshot() {
  const paperGroups = new Set();
  const linkableNotes = [];
  const notePages = safePages(NOTES_DIR);
  for (const p of notePages) {
    if (isGuidePage(p)) continue;
    const fpath = p.file.path;
    const folder = p.file.folder || fpath.split("/").slice(0, -1).join("/");
    const key = folder !== NOTES_DIR
      ? folder
      : p.file.name.replace(/_(Brief|Notes|AdvisorQA|Fulltext|Translation)$/i, "");
    paperGroups.add(key);
    const role = String(p.doc_role || "").toLowerCase();
    if (role === "notes" || role === "brief" || /_(Notes|Brief)$/i.test(p.file.name)) {
      linkableNotes.push({
        kind: "论文",
        name: p.file.name,
        title: String(p.title || p.file.name).trim(),
        path: fpath,
        date: fmtPageDate(p),
      });
    }
  }

  const inboxItems = [];
  const allIdeaPaths = new Set();
  const buckets = [
    { dir: IDEA_INBOX_DIR, label: "闪念" },
    { dir: IDEA_SPARKS_DIR, label: "立题" },
    { dir: IDEA_QUESTIONS_DIR, label: "问题" },
  ];
  for (const b of buckets) {
    const pages = safePages(b.dir);
    for (const p of pages) {
      if (isGuidePage(p)) continue;
      if (allIdeaPaths.has(p.file.path)) continue;
      allIdeaPaths.add(p.file.path);
      const item = {
        kind: b.label,
        name: p.file.name,
        title: String(p.title || p.file.name).trim(),
        path: p.file.path,
        date: fmtPageDate(p),
        mtime: Number(p.file?.mtime?.toMillis?.() || p.file?.mtime || 0),
      };
      if (b.dir === IDEA_INBOX_DIR) inboxItems.push(item);
      linkableNotes.push(item);
    }
  }
  inboxItems.sort((a, b) => (b.mtime - a.mtime) || b.date.localeCompare(a.date));

  const logPages = safePages(DAILY_LOGS_DIR).filter(p => !isGuidePage(p));

  const memPath = `${DASHBOARD_DIR}/Research_Memory.md`;
  let memPage = null;
  try { memPage = dv.page(memPath); } catch (_) {}
  const memStatus = String(memPage?.status || "").trim().toLowerCase();
  const memActive = memStatus === "active";
  const memField = String(memPage?.target_field || "").trim();

  const consoleCandidates = [
    `${DASHBOARD_DIR}/Paper_Console.md`,
    `${DASHBOARD_DIR}/论文控制台.md`,
  ];
  const consolePath = consoleCandidates.find(vaultFileExists) || "";

  const seenLink = new Set();
  const uniqueLinkables = [];
  for (const item of linkableNotes) {
    if (!seenLink.has(item.name)) {
      seenLink.add(item.name);
      uniqueLinkables.push(item);
    }
  }

  return {
    paperCount: paperGroups.size,
    ideaCount: allIdeaPaths.size,
    inboxItems,
    logCount: logPages.length,
    memPath,
    memActive,
    memField,
    consolePath,
    linkables: uniqueLinkables.slice(0, 120),
  };
}

// ---------------------------------------------------------------------------
// 2. Curated Translucent Paper-Pixel Palettes (Airy Paper + Glass Pixels)
// ---------------------------------------------------------------------------
const PALETTES = {
  pastel: {
    label: "浅彩粉",
    light: {
      paper: "#f6f6f5",
      paperTop: "#f1f4f7",
      paperBot: "#eff3f6",
      cloud: [188, 198, 210],
      sun: [232, 186, 108],
      mtn: [186, 198, 206],
      branch: [148, 124, 104],
      leafA: [130, 168, 142],
      leafB: [158, 192, 162],
      hillA: [148, 182, 158],
      hillB: [172, 198, 178],
      pineA: [118, 158, 138],
      pineB: [144, 180, 158],
      tentA: [212, 188, 162],
      tentB: [214, 142, 124],
      tentDoor: [118, 96, 82],
      tentGlow: [238, 188, 108],
      sand: [204, 190, 166],
      waveA: [132, 170, 198],
      waveB: [164, 194, 216],
      flowerA: [218, 148, 162],
      flowerB: [228, 190, 108],
      lantern: [228, 152, 104],
      cardBg: "rgba(255, 255, 255, 0.72)",
      cardBorder: "rgba(148, 152, 160, 0.22)",
      inputBg: "rgba(255, 255, 255, 0.66)",
      fg: "#2d333b",
      fgMuted: "#6f7782",
      accent: "#658ba8",
      accentStrong: "#486e8c",
      accentSoft: "rgba(101, 139, 168, 0.12)",
      pillBg: "rgba(255, 255, 255, 0.74)",
    },
    dark: {
      paper: "#141821",
      paperTop: "#18202e",
      paperBot: "#15202c",
      cloud: [118, 138, 162],
      sun: [238, 212, 146],
      mtn: [86, 106, 128],
      branch: [152, 128, 108],
      leafA: [110, 164, 134],
      leafB: [136, 188, 154],
      hillA: [96, 150, 124],
      hillB: [118, 170, 142],
      pineA: [92, 148, 128],
      pineB: [116, 174, 150],
      tentA: [176, 156, 136],
      tentB: [210, 138, 124],
      tentDoor: [88, 74, 66],
      tentGlow: [248, 202, 118],
      sand: [156, 144, 124],
      waveA: [112, 164, 202],
      waveB: [90, 136, 172],
      flowerA: [224, 148, 164],
      flowerB: [232, 198, 122],
      lantern: [244, 178, 118],
      cardBg: "rgba(22, 27, 38, 0.76)",
      cardBorder: "rgba(164, 180, 204, 0.18)",
      inputBg: "rgba(16, 20, 29, 0.68)",
      fg: "#e9eef5",
      fgMuted: "#98a4b6",
      accent: "#86b4d6",
      accentStrong: "#a4cdea",
      accentSoft: "rgba(134, 180, 214, 0.16)",
      pillBg: "rgba(25, 32, 45, 0.76)",
    },
  },
  sage: {
    label: "山海青",
    light: {
      paper: "#f4f7f6",
      paperTop: "#edf4f2",
      paperBot: "#eaf3f3",
      cloud: [168, 194, 192],
      sun: [226, 190, 116],
      mtn: [164, 192, 188],
      branch: [134, 120, 102],
      leafA: [108, 162, 142],
      leafB: [138, 188, 168],
      hillA: [122, 172, 154],
      hillB: [152, 194, 178],
      pineA: [96, 148, 134],
      pineB: [124, 174, 158],
      tentA: [204, 192, 170],
      tentB: [206, 142, 128],
      tentDoor: [108, 96, 86],
      tentGlow: [236, 192, 114],
      sand: [194, 188, 166],
      waveA: [106, 164, 180],
      waveB: [140, 188, 200],
      flowerA: [212, 148, 154],
      flowerB: [224, 192, 112],
      lantern: [222, 152, 108],
      cardBg: "rgba(252, 255, 254, 0.74)",
      cardBorder: "rgba(108, 140, 134, 0.22)",
      inputBg: "rgba(255, 255, 255, 0.68)",
      fg: "#243230",
      fgMuted: "#5d726f",
      accent: "#4b8981",
      accentStrong: "#356d66",
      accentSoft: "rgba(75, 137, 129, 0.13)",
      pillBg: "rgba(250, 254, 252, 0.76)",
    },
    dark: {
      paper: "#111a1b",
      paperTop: "#142426",
      paperBot: "#132226",
      cloud: [102, 144, 146],
      sun: [234, 214, 150],
      mtn: [76, 114, 114],
      branch: [142, 128, 108],
      leafA: [92, 156, 136],
      leafB: [118, 182, 160],
      hillA: [84, 146, 130],
      hillB: [108, 168, 150],
      pineA: [78, 142, 128],
      pineB: [102, 168, 150],
      tentA: [168, 158, 140],
      tentB: [204, 140, 128],
      tentDoor: [84, 76, 68],
      tentGlow: [246, 200, 120],
      sand: [148, 144, 124],
      waveA: [96, 164, 180],
      waveB: [76, 134, 150],
      flowerA: [216, 148, 156],
      flowerB: [228, 198, 122],
      lantern: [240, 178, 120],
      cardBg: "rgba(18, 29, 31, 0.78)",
      cardBorder: "rgba(136, 178, 172, 0.18)",
      inputBg: "rgba(13, 22, 24, 0.68)",
      fg: "#e4efee",
      fgMuted: "#8ca8a5",
      accent: "#70b4aa",
      accentStrong: "#8ecbc2",
      accentSoft: "rgba(112, 180, 170, 0.16)",
      pillBg: "rgba(20, 34, 36, 0.78)",
    },
  },
  ink: {
    label: "暖墨纸",
    light: {
      paper: "#f5f1e9",
      paperTop: "#f1ebe0",
      paperBot: "#eeeae2",
      cloud: [186, 176, 162],
      sun: [214, 168, 102],
      mtn: [182, 174, 160],
      branch: [132, 114, 94],
      leafA: [136, 148, 118],
      leafB: [162, 172, 142],
      hillA: [154, 158, 134],
      hillB: [176, 178, 154],
      pineA: [126, 138, 112],
      pineB: [150, 162, 136],
      tentA: [198, 182, 156],
      tentB: [198, 138, 112],
      tentDoor: [110, 94, 78],
      tentGlow: [228, 178, 102],
      sand: [196, 182, 158],
      waveA: [134, 154, 166],
      waveB: [162, 178, 188],
      flowerA: [204, 146, 136],
      flowerB: [214, 182, 114],
      lantern: [212, 146, 98],
      cardBg: "rgba(253, 250, 244, 0.76)",
      cardBorder: "rgba(132, 118, 98, 0.24)",
      inputBg: "rgba(255, 253, 248, 0.70)",
      fg: "#322d27",
      fgMuted: "#746a5e",
      accent: "#7c6954",
      accentStrong: "#5e4e3d",
      accentSoft: "rgba(124, 105, 84, 0.13)",
      pillBg: "rgba(251, 247, 239, 0.78)",
    },
    dark: {
      paper: "#191714",
      paperTop: "#201c17",
      paperBot: "#1a1c1d",
      cloud: [132, 122, 108],
      sun: [226, 198, 142],
      mtn: [108, 102, 92],
      branch: [146, 126, 104],
      leafA: [122, 134, 104],
      leafB: [148, 160, 128],
      hillA: [114, 122, 98],
      hillB: [136, 144, 118],
      pineA: [106, 118, 94],
      pineB: [130, 142, 116],
      tentA: [172, 156, 134],
      tentB: [198, 138, 114],
      tentDoor: [88, 76, 64],
      tentGlow: [238, 188, 112],
      sand: [152, 140, 120],
      waveA: [118, 142, 156],
      waveB: [94, 114, 126],
      flowerA: [206, 148, 138],
      flowerB: [218, 186, 118],
      lantern: [230, 168, 114],
      cardBg: "rgba(28, 25, 21, 0.80)",
      cardBorder: "rgba(190, 174, 148, 0.18)",
      inputBg: "rgba(21, 19, 16, 0.70)",
      fg: "#ede7dc",
      fgMuted: "#a49888",
      accent: "#c5a882",
      accentStrong: "#dbbf9b",
      accentSoft: "rgba(197, 168, 130, 0.16)",
      pillBg: "rgba(33, 29, 24, 0.80)",
    },
  },
};

// ---------------------------------------------------------------------------
// 3. The 8 《现在就出发》 Companion Animals Metadata (0 Real Names)
// ---------------------------------------------------------------------------
const ANIMALS = [
  { id: "sloth",   animalName: "悠悠懒", roleLabel: "🦊 老狐狸 · 课题定性与把关" },
  { id: "bird",    animalName: "呆呆鸟", roleLabel: "⚔️ 大将军 · 文献脉络与速览" },
  { id: "leopard", animalName: "闪闪豹", roleLabel: "🦸 superhero · 逻辑核验与归因审计" },
  { id: "bear",    animalName: "敦敦熊", roleLabel: "👨‍🍳 掌勺大厨 · 顶刊审稿与质量把关" },
  { id: "fox",     animalName: "忽忽狐", roleLabel: "🦊 小狐狸 · 概念映射与答辩策略" },
  { id: "rabbit",  animalName: "颠颠兔", roleLabel: "🥫 午餐肉 · 前置知识核查与破壁" },
  { id: "goose",   animalName: "喔喔鹅", roleLabel: "🎭 显眼包 · 五维拓展与反例排雷" },
  { id: "whale",   animalName: "懵懵鲸", roleLabel: "🐋 鲸鱼 · 概念辨析与答辩避坑" },
];

// ---------------------------------------------------------------------------
// 4. Scoped Full-Bleed Obsidian Styles (Light & Dark Ready)
// ---------------------------------------------------------------------------
const root = dv.container;
root.empty();

const styleEl = root.createEl("style");
styleEl.textContent = `
/* Strictly scoped full-bleed overrides for Departure Home ONLY (Reading View + Live Preview) */
.rlg-departure-home,
.markdown-preview-view.rlg-departure-home,
.markdown-source-view.is-live-preview.rlg-departure-home {
  --file-line-width: 100% !important;
  --line-width: 100% !important;
  --line-width-adaptive: 100% !important;
  --max-width: 100% !important;
  --readable-line-width: 100% !important;
  --file-margins: 0px !important;
}
.markdown-preview-view.rlg-departure-home,
.markdown-source-view.is-live-preview.rlg-departure-home,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-scroller {
  padding: 0 !important;
  margin: 0 !important;
  overflow: hidden !important;
  background: var(--dh-paper, #f6f6f5) !important;
}
.theme-dark .markdown-preview-view.rlg-departure-home,
.theme-dark .markdown-source-view.is-live-preview.rlg-departure-home,
.theme-dark .markdown-source-view.is-live-preview.rlg-departure-home .cm-scroller {
  background: var(--dh-paper, #141821) !important;
}
.markdown-preview-view.rlg-departure-home .markdown-preview-sizer,
.markdown-preview-view.rlg-departure-home.is-readable-line-width .markdown-preview-sizer,
.markdown-preview-view.rlg-departure-home .markdown-preview-sizer > div,
.markdown-preview-view.rlg-departure-home .markdown-preview-section,
.markdown-preview-view.rlg-departure-home .block-language-dataviewjs,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-sizer,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-contentContainer,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-content,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-embed-block {
  max-width: 100% !important;
  width: 100% !important;
  height: 100% !important;
  margin: 0 !important;
  padding: 0 !important;
  min-height: 0 !important;
}
.markdown-preview-view.rlg-departure-home .el-pre,
.markdown-source-view.is-live-preview.rlg-departure-home .cm-line {
  margin: 0 !important;
  padding: 0 !important;
}
/* Hide note title, YAML properties box & Live-Preview edit handle (raw Source Mode remains untouched) */
.markdown-preview-view.rlg-departure-home .inline-title,
.markdown-preview-view.rlg-departure-home .metadata-container,
.markdown-preview-view.rlg-departure-home .frontmatter-container,
.markdown-preview-view.rlg-departure-home .mod-header,
.markdown-source-view.is-live-preview.rlg-departure-home .inline-title,
.markdown-source-view.is-live-preview.rlg-departure-home .metadata-container,
.markdown-source-view.is-live-preview.rlg-departure-home .frontmatter-container,
.markdown-source-view.is-live-preview.rlg-departure-home .mod-header,
.markdown-source-view.is-live-preview.rlg-departure-home .edit-block-button {
  display: none !important;
}
/* Hide redundant breadcrumb view-header so the entire Obsidian pane is 100% launchpad */
.workspace-leaf-content:has(.markdown-preview-view.rlg-departure-home) .view-header,
.workspace-leaf-content:has(.markdown-source-view.is-live-preview.rlg-departure-home) .view-header {
  display: none !important;
}

/* Main Stage */
.rlg-dh-stage {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  border-radius: 0;
  font-family: var(--font-interface, -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif);
  color: var(--dh-fg, #2d333b);
  background: var(--dh-paper, #f6f6f5);
  user-select: none;
  box-sizing: border-box;
}
.rlg-dh-stage * { box-sizing: border-box; }
.rlg-dh-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}

/* Ironclad Obsidian button/input/heading resets strictly scoped inside Departure Home */
.rlg-dh-stage button {
  appearance: none !important;
  -webkit-appearance: none !important;
  box-shadow: none !important;
  background-image: none !important;
  background-color: transparent !important;
  border: none !important;
  height: auto !important;
  min-height: 0 !important;
  margin: 0 !important;
  padding: 0 !important;
  font-family: inherit !important;
  font-weight: 450 !important;
  letter-spacing: normal !important;
  text-transform: none !important;
  color: inherit !important;
  cursor: pointer !important;
}

/* Subtle top bar */
.rlg-dh-topbar {
  position: absolute;
  top: 16px;
  left: 20px;
  right: 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  z-index: 6;
  pointer-events: none;
}
.rlg-dh-bar-group {
  display: flex;
  align-items: center;
  gap: 8px;
  pointer-events: auto;
  flex-wrap: wrap;
}
.rlg-dh-stage .rlg-dh-pill,
.rlg-dh-stage button.rlg-dh-pill {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 6px !important;
  height: 30px !important;
  padding: 0 12px !important;
  border-radius: 999px !important;
  border: 1px solid var(--dh-card-border) !important;
  background-color: var(--dh-pill-bg) !important;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  color: var(--dh-fg-muted) !important;
  font-size: 12px !important;
  line-height: 1 !important;
  white-space: nowrap !important;
  transition: background-color 0.16s ease, color 0.16s ease, border-color 0.16s ease;
}
.rlg-dh-stage button.rlg-dh-pill:hover {
  color: var(--dh-fg) !important;
  border-color: var(--dh-accent) !important;
}
.rlg-dh-stage .rlg-dh-pill.is-static {
  cursor: default !important;
  color: var(--dh-fg) !important;
  font-weight: 500 !important;
}
.rlg-dh-stage .rlg-dh-pill.is-static:hover { border-color: var(--dh-card-border) !important; }
.rlg-dh-pill-count {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: var(--dh-accent-strong);
}

/* Centered Hero & Card */
.rlg-dh-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 58px 20px 92px;
  z-index: 4;
  pointer-events: none;
}
.rlg-dh-header {
  text-align: center;
  margin-bottom: 18px;
  pointer-events: auto;
}
.rlg-dh-kicker {
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--dh-fg-muted);
  margin-bottom: 6px;
  font-weight: 450;
}
.rlg-dh-stage h1.rlg-dh-title {
  margin: 0 !important;
  padding: 0 !important;
  font-size: clamp(25px, 3vw, 33px) !important;
  font-weight: 350 !important;
  letter-spacing: 0.02em !important;
  color: var(--dh-fg) !important;
  line-height: 1.24 !important;
}
.rlg-dh-stage button.rlg-dh-compass {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 6px !important;
  margin-top: 10px !important;
  padding: 5px 13px !important;
  height: auto !important;
  border-radius: 999px !important;
  border: 1px solid var(--dh-card-border) !important;
  background-color: var(--dh-pill-bg) !important;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  font-size: 12px !important;
  line-height: 1.3 !important;
  color: var(--dh-fg-muted) !important;
  transition: color 0.16s ease, border-color 0.16s ease;
  max-width: min(520px, 86vw);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap !important;
}
.rlg-dh-stage button.rlg-dh-compass:hover {
  color: var(--dh-fg) !important;
  border-color: var(--dh-accent) !important;
}
.rlg-dh-compass-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--dh-accent);
  flex: 0 0 auto;
}

/* Main Frosted Card */
.rlg-dh-card {
  width: min(628px, 92vw);
  border-radius: 22px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-card-bg);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  box-shadow: 0 14px 40px rgba(32, 42, 54, 0.06), 0 1px 0 rgba(255, 255, 255, 0.45) inset;
  padding: 16px 18px 14px;
  pointer-events: auto;
  user-select: text;
}
.theme-dark .rlg-dh-card {
  box-shadow: 0 18px 50px rgba(0, 0, 0, 0.40), 0 1px 0 rgba(255, 255, 255, 0.07) inset;
}
.rlg-dh-input-shell {
  position: relative;
  border-radius: 15px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-input-bg);
  padding: 12px 14px 10px;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}
.rlg-dh-input-shell:focus-within {
  border-color: var(--dh-accent);
  box-shadow: 0 0 0 3px var(--dh-accent-soft);
}
.rlg-dh-input-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}
.rlg-dh-input-label {
  font-size: 11.5px;
  color: var(--dh-fg-muted);
  letter-spacing: 0.02em;
}
.rlg-dh-stage button.rlg-dh-longwrite {
  display: inline-flex !important;
  align-items: center !important;
  padding: 3px 7px !important;
  border-radius: 6px !important;
  font-size: 11.5px !important;
  line-height: 1.3 !important;
  color: var(--dh-fg-muted) !important;
  background-color: transparent !important;
  transition: color 0.15s ease, background-color 0.15s ease;
}
.rlg-dh-stage button.rlg-dh-longwrite:hover {
  color: var(--dh-accent-strong) !important;
  background-color: var(--dh-accent-soft) !important;
}
.rlg-dh-stage textarea.rlg-dh-textarea {
  width: 100% !important;
  min-height: 66px !important;
  max-height: 180px !important;
  overflow-y: auto !important;
  border: 0 !important;
  outline: none !important;
  box-shadow: none !important;
  background: transparent !important;
  background-color: transparent !important;
  resize: none !important;
  font-family: inherit !important;
  font-size: 14px !important;
  line-height: 1.65 !important;
  color: var(--dh-fg) !important;
  padding: 0 !important;
  margin: 0 !important;
}
.rlg-dh-stage textarea.rlg-dh-textarea::placeholder {
  color: var(--dh-fg-muted) !important;
  opacity: 0.72;
}

.rlg-dh-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}
.rlg-dh-chips:empty { display: none; }
.rlg-dh-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--dh-accent-soft);
  color: var(--dh-accent-strong);
  font-size: 11.5px;
  max-width: 240px;
}
.rlg-dh-chip-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rlg-dh-stage button.rlg-dh-chip-x {
  display: inline-flex !important;
  align-items: center !important;
  color: inherit !important;
  padding: 0 2px !important;
  font-size: 13px !important;
  line-height: 1 !important;
  opacity: 0.75;
}
.rlg-dh-stage button.rlg-dh-chip-x:hover { opacity: 1; }

.rlg-dh-input-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px dashed var(--dh-card-border);
  flex-wrap: wrap;
}
.rlg-dh-foot-left,
.rlg-dh-foot-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.rlg-dh-stage button.rlg-dh-link-btn {
  display: inline-flex !important;
  align-items: center !important;
  color: var(--dh-fg-muted) !important;
  background-color: transparent !important;
  font-size: 12px !important;
  line-height: 1.3 !important;
  padding: 4px 8px !important;
  border-radius: 7px !important;
  transition: color 0.15s ease, background-color 0.15s ease;
}
.rlg-dh-stage button.rlg-dh-link-btn:hover {
  color: var(--dh-fg) !important;
  background-color: var(--dh-accent-soft) !important;
}
.rlg-dh-kbd {
  font-size: 11px;
  color: var(--dh-fg-muted);
  opacity: 0.78;
}
.rlg-dh-stage button.rlg-dh-save-btn {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  border: 1px solid var(--dh-accent) !important;
  background-color: var(--dh-accent) !important;
  color: var(--dh-btn-fg, #ffffff) !important;
  font-size: 12.5px !important;
  font-weight: 550 !important;
  line-height: 1.2 !important;
  padding: 6px 15px !important;
  border-radius: 9px !important;
  transition: filter 0.15s ease, transform 0.12s ease, opacity 0.15s ease;
}
.rlg-dh-stage button.rlg-dh-save-btn:hover { filter: brightness(1.06); }
.rlg-dh-stage button.rlg-dh-save-btn:active { transform: translateY(1px); }
.rlg-dh-stage button.rlg-dh-save-btn:disabled { opacity: 0.48; cursor: default !important; }

.rlg-dh-picker {
  position: absolute;
  left: 12px;
  bottom: 44px;
  width: min(320px, 84vw);
  max-height: 220px;
  display: none;
  flex-direction: column;
  border-radius: 12px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-paper);
  box-shadow: 0 12px 30px rgba(24, 30, 42, 0.16);
  padding: 8px;
  z-index: 10;
}
.rlg-dh-picker.is-open { display: flex; }
.rlg-dh-stage input.rlg-dh-picker-input {
  width: 100% !important;
  height: 30px !important;
  padding: 0 9px !important;
  border-radius: 8px !important;
  border: 1px solid var(--dh-card-border) !important;
  background-color: var(--dh-input-bg) !important;
  box-shadow: none !important;
  color: var(--dh-fg) !important;
  font-size: 12px !important;
  margin-bottom: 6px !important;
}
.rlg-dh-picker-list {
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.rlg-dh-stage button.rlg-dh-picker-item {
  display: flex !important;
  align-items: center !important;
  justify-content: flex-start !important;
  gap: 7px !important;
  width: 100% !important;
  text-align: left !important;
  padding: 6px 8px !important;
  border-radius: 7px !important;
  color: var(--dh-fg) !important;
  font-size: 12px !important;
  line-height: 1.3 !important;
}
.rlg-dh-stage button.rlg-dh-picker-item:hover { background-color: var(--dh-accent-soft) !important; }
.rlg-dh-picker-tag {
  font-size: 10.5px;
  padding: 1px 5px;
  border-radius: 5px;
  background: var(--dh-accent-soft);
  color: var(--dh-accent-strong);
  flex: 0 0 auto;
}
.rlg-dh-picker-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Quick Launchpad Dock */
.rlg-dh-dock {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(104px, 1fr));
  gap: 8px;
  margin-top: 12px;
}
.rlg-dh-stage button.rlg-dh-dock-btn {
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  justify-content: center !important;
  gap: 4px !important;
  width: 100% !important;
  height: auto !important;
  min-height: 54px !important;
  padding: 10px 12px !important;
  border-radius: 12px !important;
  border: 1px solid var(--dh-card-border) !important;
  background-color: var(--dh-input-bg) !important;
  color: var(--dh-fg) !important;
  text-align: left !important;
  min-width: 0;
  line-height: 1.3 !important;
  transition: border-color 0.16s ease, background-color 0.16s ease, transform 0.14s ease;
}
.rlg-dh-stage button.rlg-dh-dock-btn:hover {
  border-color: var(--dh-accent) !important;
  background-color: var(--dh-accent-soft) !important;
  transform: translateY(-1px);
}
.rlg-dh-dock-head {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--dh-fg);
  white-space: nowrap;
  line-height: 1.25;
}
.rlg-dh-dock-sub {
  font-size: 11px;
  color: var(--dh-fg-muted);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  line-height: 1.25;
}

.rlg-dh-card-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  padding: 0 2px;
  font-size: 11.5px;
  color: var(--dh-fg-muted);
}
.rlg-dh-stage button.rlg-dh-sublink {
  display: inline-flex !important;
  align-items: center !important;
  color: var(--dh-fg-muted) !important;
  background-color: transparent !important;
  font-size: 11.5px !important;
  line-height: 1.3 !important;
  padding: 3px 6px !important;
  border-radius: 6px !important;
  transition: color 0.15s ease, background-color 0.15s ease;
}
.rlg-dh-stage button.rlg-dh-sublink:hover {
  color: var(--dh-accent-strong) !important;
  background-color: var(--dh-accent-soft) !important;
}

.rlg-dh-bottom-hint {
  position: absolute;
  left: 18px;
  bottom: 14px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--dh-pill-bg);
  border: 1px solid var(--dh-card-border);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  font-size: 11px;
  color: var(--dh-fg-muted);
  z-index: 4;
  pointer-events: none;
}

.rlg-dh-tooltip {
  position: absolute;
  padding: 5px 11px;
  border-radius: 999px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-pill-bg);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  color: var(--dh-fg);
  font-size: 11.5px;
  white-space: nowrap;
  pointer-events: none;
  opacity: 0;
  transform: translate(-50%, -100%) translateY(-8px);
  transition: opacity 0.16s ease;
  z-index: 7;
  box-shadow: 0 6px 18px rgba(24, 30, 42, 0.08);
}
.rlg-dh-tooltip.is-visible { opacity: 1; }

.rlg-dh-drawer {
  position: absolute;
  top: 56px;
  left: 20px;
  bottom: 46px;
  width: min(300px, 84vw);
  border-radius: 16px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-card-bg);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  box-shadow: 0 14px 36px rgba(24, 30, 42, 0.12);
  padding: 12px;
  display: flex;
  flex-direction: column;
  z-index: 8;
  opacity: 0;
  pointer-events: none;
  transform: translateX(-10px);
  transition: opacity 0.18s ease, transform 0.18s ease;
}
.rlg-dh-drawer.is-open {
  opacity: 1;
  pointer-events: auto;
  transform: translateX(0);
}
.rlg-dh-drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 4px 8px;
  border-bottom: 1px solid var(--dh-card-border);
  font-size: 12.5px;
  font-weight: 500;
}
.rlg-dh-drawer-list {
  flex: 1 1 auto;
  overflow-y: auto;
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.rlg-dh-stage button.rlg-dh-drawer-item {
  display: flex !important;
  flex-direction: column !important;
  align-items: flex-start !important;
  width: 100% !important;
  height: auto !important;
  border: 1px solid transparent !important;
  background-color: transparent !important;
  border-radius: 10px !important;
  padding: 8px 10px !important;
  text-align: left !important;
  color: var(--dh-fg) !important;
  line-height: 1.4 !important;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}
.rlg-dh-stage button.rlg-dh-drawer-item:hover {
  background-color: var(--dh-accent-soft) !important;
  border-color: var(--dh-card-border) !important;
}
.rlg-dh-drawer-title {
  font-size: 12.5px;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.rlg-dh-drawer-date {
  font-size: 11px;
  color: var(--dh-fg-muted);
  margin-top: 2px;
}

.rlg-dh-toast {
  position: absolute;
  left: 50%;
  bottom: 22px;
  transform: translateX(-50%) translateY(10px);
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--dh-card-border);
  background: var(--dh-card-bg);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  color: var(--dh-fg);
  font-size: 12px;
  box-shadow: 0 8px 24px rgba(24, 30, 42, 0.12);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease, transform 0.2s ease;
  z-index: 9;
}
.rlg-dh-toast.is-show {
  opacity: 1;
  pointer-events: auto;
  transform: translateX(-50%) translateY(0);
}
.rlg-dh-stage button.rlg-dh-toast-open {
  display: inline-flex !important;
  align-items: center !important;
  background-color: var(--dh-accent-soft) !important;
  color: var(--dh-accent-strong) !important;
  font-size: 11.5px !important;
  padding: 3px 9px !important;
  border-radius: 999px !important;
}

@media (max-width: 700px) {
  .rlg-dh-topbar { top: 10px; left: 10px; right: 10px; }
  .rlg-dh-card { padding: 13px 13px 12px; border-radius: 16px; }
  .rlg-dh-dock { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .rlg-dh-kbd { display: none; }
}
@media (max-height: 640px) {
  .rlg-dh-center { padding: 48px 16px 42px; }
  .rlg-dh-header { margin-bottom: 10px; }
  .rlg-dh-bottom-hint { display: none; }
}
`;

// ---------------------------------------------------------------------------
// 5. Build DOM Structure
// ---------------------------------------------------------------------------
let snapshot = readVaultSnapshot();
let selectedLinks = [];
let drawerOpen = false;
let pickerOpen = false;
let isSaving = false;
let toastTimer = null;

const stage = root.createDiv({ cls: "rlg-dh-stage" });
const canvas = stage.createEl("canvas", { cls: "rlg-dh-canvas" });
const tooltipEl = stage.createDiv({ cls: "rlg-dh-tooltip" });

const topbar = stage.createDiv({ cls: "rlg-dh-topbar" });
const leftGroup = topbar.createDiv({ cls: "rlg-dh-bar-group" });
const rightGroup = topbar.createDiv({ cls: "rlg-dh-bar-group" });

const brandPill = leftGroup.createEl("div", { cls: "rlg-dh-pill is-static" });
brandPill.createSpan({ text: "出发山海" });

const historyBtn = leftGroup.createEl("button", { cls: "rlg-dh-pill", attr: { type: "button", "data-action": "toggle-history" } });
const historyCountSpan = historyBtn.createSpan({ cls: "rlg-dh-pill-count" });
historyBtn.insertBefore(document.createTextNode("灵感 "), historyCountSpan);

const pinBtn = leftGroup.createEl("button", { cls: "rlg-dh-pill", attr: { type: "button", "data-action": "toggle-pin" } });

const paletteBtn = rightGroup.createEl("button", { cls: "rlg-dh-pill", attr: { type: "button", "data-action": "cycle-palette" } });
const gridBtn = rightGroup.createEl("button", { cls: "rlg-dh-pill", attr: { type: "button", "data-action": "toggle-grid" } });
const pauseBtn = rightGroup.createEl("button", { cls: "rlg-dh-pill", attr: { type: "button", "data-action": "toggle-pause" } });

const center = stage.createDiv({ cls: "rlg-dh-center" });
const header = center.createDiv({ cls: "rlg-dh-header" });
const kickerEl = header.createDiv({ cls: "rlg-dh-kicker", text: `科研-现在就出发 · ${getTimeGreeting()}` });
header.createEl("h1", { cls: "rlg-dh-title", text: "what's on your mind?" });

const compassBtn = header.createEl("button", { cls: "rlg-dh-compass", attr: { type: "button", "data-action": "open-memory" } });
compassBtn.createSpan({ cls: "rlg-dh-compass-dot" });
const compassText = compassBtn.createSpan();

const card = center.createDiv({ cls: "rlg-dh-card" });
const inputShell = card.createDiv({ cls: "rlg-dh-input-shell" });
const inputTop = inputShell.createDiv({ cls: "rlg-dh-input-top" });
inputTop.createSpan({ cls: "rlg-dh-input-label", text: "随手记一句小灵感" });
const longWriteBtn = inputTop.createEl("button", {
  cls: "rlg-dh-longwrite",
  text: "长文写作 ↗",
  attr: { type: "button", "data-action": "long-write" },
});

const textarea = inputShell.createEl("textarea", {
  cls: "rlg-dh-textarea",
  attr: {
    rows: "3",
    placeholder: "随手记一句科研闪念、半个公式思路或待查问题，保存后自动归入 02_My_Ideas/Inbox …",
  },
});

const chipsEl = inputShell.createDiv({ cls: "rlg-dh-chips" });

const pickerEl = inputShell.createDiv({ cls: "rlg-dh-picker" });
const pickerInput = pickerEl.createEl("input", {
  cls: "rlg-dh-picker-input",
  attr: { type: "text", placeholder: "搜索论文或旧想法标题…" },
});
const pickerList = pickerEl.createDiv({ cls: "rlg-dh-picker-list" });

const inputFoot = inputShell.createDiv({ cls: "rlg-dh-input-foot" });
const footLeft = inputFoot.createDiv({ cls: "rlg-dh-foot-left" });
const footRight = inputFoot.createDiv({ cls: "rlg-dh-foot-right" });

const linkBtn = footLeft.createEl("button", {
  cls: "rlg-dh-link-btn",
  text: "+ 关联论文/想法",
  attr: { type: "button", "data-action": "toggle-picker" },
});
footLeft.createSpan({ cls: "rlg-dh-kbd", text: "⌘ / Ctrl + Enter 保存" });

const saveBtn = footRight.createEl("button", {
  cls: "rlg-dh-save-btn",
  text: "保存灵感",
  attr: { type: "button", "data-action": "save-idea" },
});

const dockEl = card.createDiv({ cls: "rlg-dh-dock" });

const cardFoot = card.createDiv({ cls: "rlg-dh-card-foot" });
const statsSummaryEl = cardFoot.createSpan();
const welcomeLinkBtn = cardFoot.createEl("button", {
  cls: "rlg-dh-sublink",
  text: "新手引导与口令速查 · Welcome_Home ↗",
  attr: { type: "button", "data-action": "open-welcome" },
});

stage.createDiv({ cls: "rlg-dh-bottom-hint", text: "纸上山海 · 8 位出发伙伴在线陪伴" });

const drawer = stage.createDiv({ cls: "rlg-dh-drawer" });
const drawerHead = drawer.createDiv({ cls: "rlg-dh-drawer-head" });
const drawerTitleEl = drawerHead.createSpan({ text: "最近闪念（Inbox）" });
const drawerCloseBtn = drawerHead.createEl("button", {
  cls: "rlg-dh-sublink",
  text: "收起",
  attr: { type: "button", "data-action": "close-history" },
});
const drawerList = drawer.createDiv({ cls: "rlg-dh-drawer-list" });

const toastEl = stage.createDiv({ cls: "rlg-dh-toast" });

// ---------------------------------------------------------------------------
// 6. Theme & UI Sync
// ---------------------------------------------------------------------------
function isDarkTheme() {
  return Boolean(typeof document !== "undefined" && document.body?.classList?.contains("theme-dark"));
}

function getColors() {
  const set = PALETTES[prefs.palette] || PALETTES.pastel;
  return isDarkTheme() ? set.dark : set.light;
}

function findOwnLeaf() {
  const leaves = obsidianApp?.workspace?.getLeavesOfType?.("markdown") || [];
  return leaves.find(lf => lf?.view?.containerEl?.contains?.(root))
    || leaves.find(lf => lf?.view?.file?.path === SELF_PATH)
    || null;
}

function isLeafPinned(leaf) {
  if (!leaf) return Boolean(prefs.autoPin);
  return Boolean(leaf.pinned || leaf.getViewState?.()?.pinned);
}

function syncPinLabel() {
  const leaf = findOwnLeaf();
  const pinned = isLeafPinned(leaf);
  pinBtn.textContent = pinned ? "📌 已固定" : "固定标签";
}

function ensureLaunchpadLeafMode() {
  const leaf = findOwnLeaf();
  if (!leaf) {
    syncPinLabel();
    return;
  }
  // Auto-pin at most once per leaf so we never fight a manual native right-click unpin
  let pinnedSet = null;
  if (typeof window !== "undefined" && typeof WeakSet === "function") {
    pinnedSet = window.__rlgDhAutoPinnedLeaves || (window.__rlgDhAutoPinnedLeaves = new WeakSet());
  }
  const alreadyAutoPinned = Boolean(pinnedSet && pinnedSet.has(leaf));
  if (prefs.autoPin && !alreadyAutoPinned && typeof leaf.setPinned === "function") {
    if (pinnedSet) pinnedSet.add(leaf);
    if (!isLeafPinned(leaf)) {
      try { leaf.setPinned(true); } catch (_) {}
    }
  }
  syncPinLabel();

  if (typeof leaf.getViewState === "function" && typeof leaf.setViewState === "function") {
    const vs = leaf.getViewState();
    if (vs && vs.state && vs.state.mode === "source" && !vs.state.source) {
      const guardKey = `__rlg_dh_preview_ts::${SELF_PATH}`;
      const now = Date.now();
      const prevTs = (typeof window !== "undefined" && window[guardKey]) || 0;
      if (now - prevTs > 1200) {
        if (typeof window !== "undefined") window[guardKey] = now;
        try {
          const p = leaf.setViewState({
            ...vs,
            pinned: prefs.autoPin && !alreadyAutoPinned ? true : vs.pinned,
            state: { ...vs.state, mode: "preview" },
          });
          if (p && typeof p.catch === "function") p.catch(() => {});
        } catch (_) {}
      }
    }
  }
}

function applyThemeVars() {
  const c = getColors();
  stage.style.setProperty("--dh-paper", c.paper);
  const hostView = typeof root.closest === "function"
    ? (root.closest(".markdown-preview-view") || root.closest(".markdown-source-view"))
    : null;
  if (hostView && hostView.style) hostView.style.setProperty("--dh-paper", c.paper);
  stage.style.setProperty("--dh-card-bg", c.cardBg);
  stage.style.setProperty("--dh-card-border", c.cardBorder);
  stage.style.setProperty("--dh-input-bg", c.inputBg);
  stage.style.setProperty("--dh-fg", c.fg);
  stage.style.setProperty("--dh-fg-muted", c.fgMuted);
  stage.style.setProperty("--dh-accent", c.accent);
  stage.style.setProperty("--dh-accent-strong", c.accentStrong);
  stage.style.setProperty("--dh-accent-soft", c.accentSoft);
  stage.style.setProperty("--dh-pill-bg", c.pillBg);
  stage.style.setProperty("--dh-btn-fg", isDarkTheme() ? "#121822" : "#ffffff");

  paletteBtn.textContent = `配色 · ${(PALETTES[prefs.palette] || PALETTES.pastel).label}`;
  gridBtn.textContent = prefs.grid === "fine" ? "细格" : "疏格";
  pauseBtn.textContent = prefs.paused ? "继续动画" : "暂停动画";
  syncPinLabel();
}

function renderChips() {
  chipsEl.empty();
  for (const name of selectedLinks) {
    const chip = chipsEl.createSpan({ cls: "rlg-dh-chip" });
    chip.createSpan({ cls: "rlg-dh-chip-text", text: name });
    const xBtn = chip.createEl("button", { cls: "rlg-dh-chip-x", text: "×", attr: { type: "button" } });
    xBtn.addEventListener("click", () => {
      selectedLinks = selectedLinks.filter(x => x !== name);
      renderChips();
    });
  }
}

function renderPickerList(query = "") {
  pickerList.empty();
  const q = String(query || "").trim().toLowerCase();
  const hits = snapshot.linkables.filter(item => {
    if (selectedLinks.includes(item.name)) return false;
    if (!q) return true;
    return item.title.toLowerCase().includes(q) || item.name.toLowerCase().includes(q);
  }).slice(0, 18);

  if (!hits.length) {
    pickerList.createDiv({
      text: "暂无可关联笔记",
      attr: { style: "padding:10px 8px;font-size:12px;color:var(--dh-fg-muted);text-align:center;" },
    });
    return;
  }
  for (const item of hits) {
    const btn = pickerList.createEl("button", { cls: "rlg-dh-picker-item", attr: { type: "button" } });
    btn.createSpan({ cls: "rlg-dh-picker-tag", text: item.kind });
    btn.createSpan({ cls: "rlg-dh-picker-name", text: item.title });
    btn.addEventListener("click", () => {
      if (!selectedLinks.includes(item.name)) {
        selectedLinks.push(item.name);
        renderChips();
      }
      pickerOpen = false;
      pickerEl.classList.remove("is-open");
      textarea.focus();
    });
  }
}

function renderSnapshotUI() {
  historyCountSpan.textContent = String(snapshot.inboxItems.length);
  drawerTitleEl.textContent = `最近闪念 · Inbox（${snapshot.inboxItems.length}）`;

  if (snapshot.memActive && snapshot.memField) {
    compassText.textContent = `课题主线 · ${snapshot.memField}`;
  } else if (snapshot.memActive) {
    compassText.textContent = "课题记忆已激活 · 点击查看";
  } else {
    compassText.textContent = "课题记忆待填写 · 30 秒激活 A/B/C 自动评级 ↗";
  }

  statsSummaryEl.textContent = `论文 ${snapshot.paperCount} · 想法 ${snapshot.ideaCount} · 日结 ${snapshot.logCount}`;

  dockEl.empty();
  const dockItems = [
    { icon: "📚", label: "论文看板", sub: `${snapshot.paperCount} 篇文献`, path: `${DASHBOARD_DIR}/Paper_Dashboard.base` },
  ];
  if (snapshot.consolePath) {
    dockItems.push({ icon: "🖥️", label: "论文控制台", sub: "双栏原地精读", path: snapshot.consolePath });
  }
  dockItems.push(
    { icon: "💡", label: "想法看板", sub: `${snapshot.ideaCount} 条灵感`, path: `${DASHBOARD_DIR}/Ideas_Dashboard.base` },
    { icon: "🗓️", label: "科研日结", sub: `${snapshot.logCount} 篇推进`, path: `${DASHBOARD_DIR}/WorkLog_Dashboard.base` },
    { icon: "🧭", label: "课题记忆", sub: snapshot.memActive ? "已激活" : "待填写", path: snapshot.memPath }
  );

  for (const item of dockItems) {
    const btn = dockEl.createEl("button", { cls: "rlg-dh-dock-btn", attr: { type: "button" } });
    const head = btn.createDiv({ cls: "rlg-dh-dock-head" });
    head.createSpan({ text: item.icon });
    head.createSpan({ text: item.label });
    btn.createDiv({ cls: "rlg-dh-dock-sub", text: item.sub });
    btn.addEventListener("click", (e) => openTarget(item.path, Boolean(e.metaKey || e.ctrlKey)));
  }

  drawerList.empty();
  if (!snapshot.inboxItems.length) {
    drawerList.createDiv({
      text: "还没有随手记下的闪念，在中间输入框写一句试试吧。",
      attr: { style: "padding:18px 10px;font-size:12px;color:var(--dh-fg-muted);line-height:1.6;" },
    });
  } else {
    for (const item of snapshot.inboxItems.slice(0, 30)) {
      const row = drawerList.createEl("button", { cls: "rlg-dh-drawer-item", attr: { type: "button" } });
      row.createDiv({ cls: "rlg-dh-drawer-title", text: item.title });
      row.createDiv({ cls: "rlg-dh-drawer-date", text: item.date || "Inbox" });
      row.addEventListener("click", (e) => openTarget(item.path, Boolean(e.metaKey || e.ctrlKey)));
    }
  }
}

function showToast(msg, openPath = "") {
  toastEl.empty();
  toastEl.createSpan({ text: msg });
  if (openPath) {
    const btn = toastEl.createEl("button", { cls: "rlg-dh-toast-open", text: "打开 ↗", attr: { type: "button" } });
    btn.addEventListener("click", () => openTarget(openPath, false, true));
  }
  toastEl.classList.add("is-show");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("is-show"), 4200);
}

// ---------------------------------------------------------------------------
// 7. Save Quick Idea to 02_My_Ideas/Inbox/ (100% save_to_obsidian.py YAML Schema)
// ---------------------------------------------------------------------------
function buildInboxMarkdown(rawText, links, explicitTitle = "") {
  const today = fmtToday();
  const title = explicitTitle ? String(explicitTitle).trim() : deriveTitle(rawText);
  const body = String(rawText || "").trim();
  const lines = [
    "---",
    `title: ${JSON.stringify(title)}`,
    `idea_type: "inbox"`,
    `status: "seed"`,
  ];
  if (Array.isArray(links) && links.length) {
    lines.push("inspired_by:");
    for (const name of links) {
      lines.push(`  - ${JSON.stringify(`[[${name}]]`)}`);
    }
  }
  lines.push(
    `created: ${today}`,
    "tags:",
    "  - my-idea",
    "  - inbox",
    "---",
    "",
    `# ${title}`,
    "",
    body,
    ""
  );
  return { title, today, content: lines.join("\n") };
}

async function handleSaveIdea(openAfter = false) {
  if (isSaving) return;
  const text = textarea.value.trim();
  if (!text && !openAfter) return;

  isSaving = true;
  saveBtn.disabled = true;
  longWriteBtn.disabled = true;
  try {
    await ensureFolder(IDEA_INBOX_DIR);
    const isBlankLong = !text && openAfter;
    const { title, today, content } = isBlankLong
      ? buildInboxMarkdown("（在这里继续展开你的科研思路）", selectedLinks, "随手长文灵感")
      : buildInboxMarkdown(text, selectedLinks);
    const stem = `${today}-${sanitizeSlug(title)}`;
    const targetPath = nextUniqueMdPath(IDEA_INBOX_DIR, stem);
    await obsidianApp.vault.create(targetPath, content);

    textarea.value = "";
    textarea.style.height = "66px";
    selectedLinks = [];
    renderChips();
    pickerOpen = false;
    pickerEl.classList.remove("is-open");

    snapshot.ideaCount += 1;
    snapshot.inboxItems.unshift({
      kind: "闪念",
      name: targetPath.split("/").pop().replace(/\.md$/i, ""),
      title,
      path: targetPath,
      date: today,
      mtime: Date.now(),
    });
    renderSnapshotUI();
    releaseIdeaLantern();

    if (openAfter) {
      openTarget(targetPath, false, true);
    } else {
      showToast("已记入 02_My_Ideas/Inbox，放飞了一盏像素灵感灯", targetPath);
    }
  } catch (err) {
    showToast(`保存失败：${err?.message || "请检查 Vault 写入权限"}`);
  } finally {
    isSaving = false;
    saveBtn.disabled = false;
    longWriteBtn.disabled = false;
  }
}

// ---------------------------------------------------------------------------
// 8. Translucent Glass-Pixel Engine (透明像素风 — Clean Paper + Shaded Glass Cells)
//    Architecture:
//      1) Draw clean, LINELESS, softly shaded silhouettes onto an integer pixel-grid
//         offscreen buffer (1 pixel = 1 crisp on-screen translucent mosaic cell).
//      2) Composite every occupied pixel onto the luminous paper canvas as a crisp
//         translucent glass tile with 1px paper gap, subtle inner highlight sheen,
//         and gentle organic micro-variation — matching the airy paper-pixel aesthetic.
// ---------------------------------------------------------------------------
const ctx = canvas.getContext ? canvas.getContext("2d") : null;
let stageW = 1200;
let stageH = 740;
let dpr = 1;
let animId = 0;
let elapsedSec = 0;
let lastFrameTs = 0;
let hoveredAnimal = null;
let animalHitboxes = [];

// Offscreen integer grid buffer (1px = 1 translucent pixel tile)
let gridCanvas = null;
let gridCtx = null;
function ensureGridBuffer(gw, gh) {
  if (typeof document === "undefined" || !document.createElement) return null;
  if (!gridCanvas) {
    gridCanvas = document.createElement("canvas");
    gridCtx = gridCanvas.getContext ? gridCanvas.getContext("2d", { willReadFrequently: true }) : null;
  }
  if (gridCanvas && (gridCanvas.width !== gw || gridCanvas.height !== gh)) {
    gridCanvas.width = gw;
    gridCanvas.height = gh;
  }
  return gridCtx;
}

const lanterns = [];
function seedLanterns() {
  lanterns.length = 0;
  const count = Math.min(7, Math.max(3, snapshot.inboxItems.length));
  for (let i = 0; i < count; i++) {
    lanterns.push({
      xRatio: 0.14 + ((i * 0.149 + 0.08) % 0.72),
      yRatio: 0.10 + ((i * 0.071) % 0.13),
      speed: 0.0032 + (i % 3) * 0.0014,
      phase: i * 1.5,
      birth: -10,
      rising: false,
    });
  }
}
seedLanterns();

function releaseIdeaLantern() {
  lanterns.push({
    xRatio: 0.46 + Math.random() * 0.08,
    yRatio: 0.48,
    targetY: 0.11 + Math.random() * 0.11,
    speed: 0.005,
    phase: Math.random() * 6.28,
    birth: elapsedSec,
    rising: true,
  });
  if (lanterns.length > 12) lanterns.shift();
}

const clouds = [
  { x: 0.22, y: 0.16, s: 0.95, speed: 0.0040 },
  { x: 0.66, y: 0.085, s: 1.12, speed: 0.0033 },
  { x: 0.88, y: 0.22, s: 0.76, speed: 0.0046 },
];

function rgbaStr(rgb, a) {
  return `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a})`;
}

// Helper for crisp integer pixel dot on the grid buffer
function pxDot(g, x, y, col, w = 1, h = 1) {
  g.fillStyle = col;
  g.fillRect(Math.round(x), Math.round(y), w, h);
}

// ---------------------------------------------------------------------------
// 8a. Lineless Shaded Animal Painters (drawn directly in grid-cell coordinates!)
//     Zero dark cartoon outlines -> crisp translucent watercolor-pixel silhouettes!
//     Each animal spans ~24..42 grid cells cleanly with distinct readable anatomy.
// ---------------------------------------------------------------------------

// 1. 悠悠懒 (Sloth hanging lazily from top-left leafy pixel branch)
function paintSlothGrid(g, t, dark) {
  const fur = dark ? "rgba(196,166,140,0.82)" : "rgba(164,134,108,0.78)";
  const furDeep = dark ? "rgba(154,124,98,0.86)" : "rgba(126,98,76,0.84)";
  const face = dark ? "rgba(238,226,208,0.88)" : "rgba(222,208,188,0.82)";
  const mask = dark ? "rgba(116,90,72,0.90)" : "rgba(98,74,58,0.88)";
  const eye = dark ? "rgba(28,22,18,0.96)" : "rgba(44,34,28,0.94)";
  const blush = "rgba(226,144,154,0.72)";

  // Two curved arms gripping upward to the pixel branch (y = 0)
  g.fillStyle = furDeep;
  g.beginPath(); g.ellipse(-7, 3.5, 2.2, 4.5, 0.2, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.ellipse(6, 3.5, 2.2, 4.5, -0.2, 0, Math.PI * 2); g.fill();

  // Plump hammock body
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(-1, 9.5, 9.5, 5.8, -0.05, 0, Math.PI * 2); g.fill();
  // Soft cream tummy shade
  g.fillStyle = face;
  g.beginPath(); g.ellipse(-2, 9.0, 5.5, 3.0, 0, 0, Math.PI * 2); g.fill();

  // Front hugging limbs
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(-5, 4.5, 2.1, 4.8, 0.12, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.ellipse(4, 4.5, 2.1, 4.8, -0.15, 0, Math.PI * 2); g.fill();
  // Pale hooked claws atop branch
  pxDot(g, -8, -1, face, 2, 1);
  pxDot(g, -6, -1, face, 2, 1);
  pxDot(g, 3, -1, face, 2, 1);
  pxDot(g, 6, -1, face, 2, 1);

  // Cute round tilted head on right
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(7.5, 8.2, 5.8, 5.0, 0.1, 0, Math.PI * 2); g.fill();
  g.fillStyle = face;
  g.beginPath(); g.ellipse(8.2, 8.6, 4.4, 3.6, 0.1, 0, Math.PI * 2); g.fill();

  // Classic sloth cocoa eye patches + sleepy eyes + button nose
  pxDot(g, 5, 7, mask, 2, 2);
  pxDot(g, 10, 7, mask, 2, 2);
  pxDot(g, 6, 8, eye, 1, 1);
  pxDot(g, 10, 8, eye, 1, 1);
  pxDot(g, 8, 9, eye, 1, 1);
  pxDot(g, 5, 10, blush, 1, 1);
  pxDot(g, 11, 10, blush, 1, 1);

  // Subtle floating translucent sleep pixel
  const zp = (t * 0.5) % 1;
  if (zp < 0.8) {
    pxDot(g, 14 + zp * 3, 5 - zp * 4, dark ? "rgba(182,208,228,0.58)" : "rgba(130,156,178,0.52)", 1, 1);
    pxDot(g, 16 + zp * 3, 3 - zp * 4, dark ? "rgba(182,208,228,0.38)" : "rgba(130,156,178,0.34)", 1, 1);
  }
}

// 2. 呆呆鸟 (Translucent sky-blue tufted bird gliding across the upper sky)
function paintBirdGrid(g, t, dark) {
  const sky = dark ? "rgba(128,186,230,0.82)" : "rgba(104,158,202,0.78)";
  const skyDeep = dark ? "rgba(92,150,198,0.86)" : "rgba(76,128,172,0.84)";
  const belly = dark ? "rgba(238,234,222,0.82)" : "rgba(222,216,204,0.72)";
  const beak = dark ? "rgba(242,168,96,0.90)" : "rgba(228,146,72,0.88)";
  const eye = dark ? "rgba(20,28,36,0.96)" : "rgba(34,44,54,0.95)";
  const blush = "rgba(232,148,158,0.70)";
  const flap = Math.sin(t * 4.2);

  // Raised/gliding wing (smoothly articulated on pixel grid!)
  g.save();
  g.translate(-1, -1);
  g.rotate(-0.22 - flap * 0.55);
  g.fillStyle = skyDeep;
  g.beginPath();
  g.moveTo(2, 0);
  g.quadraticCurveTo(-3, -9, -10, -6);
  g.quadraticCurveTo(-7, 0, -1, 3);
  g.closePath();
  g.fill();
  g.restore();

  // Fanned tail
  g.fillStyle = skyDeep;
  g.beginPath();
  g.moveTo(-6, 1);
  g.lineTo(-12, -2);
  g.lineTo(-11, 4);
  g.lineTo(-6, 3);
  g.closePath();
  g.fill();

  // Plump rounded bird body
  g.fillStyle = sky;
  g.beginPath(); g.ellipse(0, 1, 7.6, 5.6, -0.06, 0, Math.PI * 2); g.fill();
  g.fillStyle = belly;
  g.beginPath(); g.ellipse(1.5, 3.2, 5.2, 3.2, 0, 0, Math.PI * 2); g.fill();

  // Adorable signature head crest tuft ("呆毛")
  pxDot(g, 3, -6, skyDeep, 1, 2);
  pxDot(g, 4, -7, sky, 1, 2);
  pxDot(g, 5, -5, sky, 1, 1);

  // Crisp dark eye, rosy cheek, bright tangerine beak & tucked feet
  pxDot(g, 4, -1, eye, 1, 1);
  pxDot(g, 3, 1, blush, 1, 1);
  pxDot(g, 7, 0, beak, 3, 1);
  pxDot(g, 7, 1, beak, 2, 1);
  pxDot(g, -1, 7, beak, 1, 1);
  pxDot(g, 1, 7, beak, 1, 1);
}

// 3. 闪闪豹 (Sleek translucent pearl-lavender snow leopard with spotted tail on right ridge)
function paintLeopardGrid(g, t, dark) {
  const coat = dark ? "rgba(198,194,218,0.82)" : "rgba(154,150,176,0.74)";
  const belly = dark ? "rgba(236,234,244,0.82)" : "rgba(208,204,222,0.70)";
  const spot = dark ? "rgba(116,110,144,0.88)" : "rgba(92,86,118,0.84)";
  const pink = "rgba(218,148,162,0.80)";
  const eye = dark ? "rgba(24,20,34,0.96)" : "rgba(38,34,52,0.95)";
  const sway = Math.sin(t * 1.4) * 2.4;

  // Extra-long sweeping fluffy spotted tail
  g.strokeStyle = coat;
  g.lineWidth = 3.0;
  g.lineCap = "round";
  g.beginPath();
  g.moveTo(7, 3);
  g.bezierCurveTo(16, 4, 19, -2 + sway, 15, -6 + sway);
  g.stroke();
  pxDot(g, 12, 3, spot, 1, 1);
  pxDot(g, 16, 0 + sway * 0.6, spot, 1, 1);
  pxDot(g, 16, -4 + sway, spot, 1, 1);

  // Slender legs
  g.fillStyle = coat;
  g.fillRect(-8, 3, 2.6, 6);
  g.fillRect(-5, 4, 2.4, 5);
  g.fillRect(4, 3, 2.6, 6);
  g.fillRect(7, 4, 2.4, 5);

  // Supple body & pale belly
  g.fillStyle = coat;
  g.beginPath(); g.ellipse(0, 2, 9.2, 4.8, -0.04, 0, Math.PI * 2); g.fill();
  g.fillStyle = belly;
  g.beginPath(); g.ellipse(-2, 3.8, 5.5, 2.5, 0, 0, Math.PI * 2); g.fill();

  // Snow-leopard rosette pixels
  pxDot(g, -2, 0, spot, 1, 1);
  pxDot(g, 2, -1, spot, 2, 1);
  pxDot(g, 5, 2, spot, 1, 1);
  pxDot(g, 1, 3, spot, 1, 1);

  // Cute round leopard head + ears (facing left)
  const hx = -8;
  const hy = -2.5;
  g.fillStyle = coat;
  g.beginPath(); g.ellipse(hx, hy, 5.6, 4.8, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(hx - 3.5, hy - 4.2, 2.1, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(hx + 3.0, hy - 4.2, 2.1, 0, Math.PI * 2); g.fill();
  pxDot(g, hx - 4, hy - 5, spot, 1, 1);
  pxDot(g, hx + 3, hy - 5, spot, 1, 1);

  // Muzzle, alert eyes & pink nose
  g.fillStyle = belly;
  g.beginPath(); g.ellipse(hx - 1, hy + 1.8, 2.8, 1.8, 0, 0, Math.PI * 2); g.fill();
  pxDot(g, hx - 3, hy - 1, eye, 1, 1);
  pxDot(g, hx + 1, hy - 1, eye, 1, 1);
  pxDot(g, hx - 1, hy + 1, pink, 1, 1);
}

// 4. 敦敦熊 (Cozy warm honey bear in chef hat beside glowing steaming camp kettle)
function paintBearGrid(g, t, dark) {
  const fur = dark ? "rgba(202,150,104,0.84)" : "rgba(178,126,82,0.78)";
  const furDeep = dark ? "rgba(160,112,74,0.88)" : "rgba(138,94,58,0.84)";
  const cream = dark ? "rgba(244,232,210,0.88)" : "rgba(228,214,192,0.80)";
  const hat = dark ? "rgba(244,242,236,0.88)" : "rgba(214,218,224,0.76)";
  const band = dark ? "rgba(230,174,104,0.90)" : "rgba(216,154,84,0.86)";
  const pot = dark ? "rgba(104,114,128,0.88)" : "rgba(88,96,108,0.84)";
  const ember = dark ? "rgba(248,162,86,0.92)" : "rgba(236,138,68,0.88)";
  const steam = dark ? "rgba(196,218,234,0.52)" : "rgba(142,164,182,0.46)";
  const eye = dark ? "rgba(28,20,14,0.96)" : "rgba(42,30,22,0.95)";
  const blush = "rgba(228,136,128,0.70)";

  // Cozy bear centered around x = -4
  g.save();
  g.translate(-4, 0);
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(0, 4.5, 8.2, 7.2, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = cream;
  g.beginPath(); g.ellipse(0, 5.5, 5.0, 4.2, 0, 0, Math.PI * 2); g.fill();

  // Sitting paws
  g.fillStyle = furDeep;
  g.beginPath(); g.ellipse(-4.8, 10, 3.0, 2.2, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.ellipse(4.8, 10, 3.0, 2.2, 0, 0, Math.PI * 2); g.fill();

  // Round ears & head
  g.fillStyle = furDeep;
  g.beginPath(); g.arc(-5.2, -7.2, 2.5, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(5.2, -7.2, 2.5, 0, Math.PI * 2); g.fill();
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(0, -3.5, 6.8, 5.6, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = cream;
  g.beginPath(); g.ellipse(0, -1.8, 3.0, 2.2, 0, 0, Math.PI * 2); g.fill();

  // Puffy chef hat atop head
  g.fillStyle = hat;
  g.beginPath(); g.ellipse(0, -10.8, 4.2, 2.6, 0, 0, Math.PI * 2); g.fill();
  g.fillRect(-3.6, -10.2, 7.2, 2.2);
  g.fillStyle = band;
  g.fillRect(-3.8, -8.5, 7.6, 1.5);

  pxDot(g, -3, -4, eye, 1, 1);
  pxDot(g, 2, -4, eye, 1, 1);
  pxDot(g, 0, -2, eye, 1, 1);
  pxDot(g, -5, -2, blush, 1, 1);
  pxDot(g, 4, -2, blush, 1, 1);
  g.restore();

  // Miniature iron camp pot + flickering warm ember + rising steam pixels on right
  g.fillStyle = pot;
  g.beginPath(); g.arc(11, 5.5, 3.6, 0, Math.PI * 2); g.fill();
  g.fillRect(7, 2, 8, 1.5);
  pxDot(g, 10, 10, ember, 3, 1);
  pxDot(g, 11, 9, Math.sin(t * 6) > 0 ? "rgba(250,214,116,0.92)" : ember, 1, 1);
  const st = (t * 0.9) % 1;
  pxDot(g, 10 + Math.round(Math.sin(t * 3)), -1 - st * 4, steam, 1, 1);
  pxDot(g, 12 - Math.round(Math.sin(t * 3)), -3 - ((st + 0.5) % 1) * 4, steam, 1, 1);
}

// 5. 忽忽狐 (Clever apricot-terracotta fox with huge snow-white-tipped tail)
function paintFoxGrid(g, t, dark) {
  const coat = dark ? "rgba(228,142,88,0.84)" : "rgba(212,122,68,0.80)";
  const coatDeep = dark ? "rgba(182,102,58,0.86)" : "rgba(168,88,46,0.84)";
  const cream = dark ? "rgba(248,240,226,0.88)" : "rgba(232,222,206,0.82)";
  const paw = dark ? "rgba(96,64,48,0.90)" : "rgba(92,60,44,0.88)";
  const eye = dark ? "rgba(24,16,12,0.96)" : "rgba(38,24,18,0.95)";
  const sway = Math.sin(t * 2.0) * 0.14;

  // HUGE lush curving tail with snow-white tip
  g.save();
  g.translate(5, 3);
  g.rotate(-0.2 + sway);
  g.fillStyle = coat;
  g.beginPath();
  g.ellipse(6.5, -1, 6.8, 3.6, -0.25, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = cream;
  g.beginPath();
  g.ellipse(11.0, -2.5, 3.0, 2.3, -0.2, 0, Math.PI * 2);
  g.fill();
  g.restore();

  // Dark stocking paws
  g.fillStyle = paw;
  g.fillRect(-5, 4, 2, 5);
  g.fillRect(-2, 4, 2, 5);
  g.fillRect(3, 4, 2, 5);
  g.fillRect(6, 4, 2, 5);

  // Sleek torso & cream chest
  g.fillStyle = coat;
  g.beginPath(); g.ellipse(0.5, 2.2, 7.2, 4.2, -0.05, 0, Math.PI * 2); g.fill();
  g.fillStyle = cream;
  g.beginPath(); g.ellipse(-3.5, 3.2, 3.2, 2.8, 0.2, 0, Math.PI * 2); g.fill();

  // Pointed fox head + dark-tipped tall ears (facing left)
  const hx = -6;
  const hy = -2.2;
  g.fillStyle = coat;
  g.beginPath();
  g.moveTo(hx - 6.5, hy + 0.8);
  g.quadraticCurveTo(hx - 3, hy - 4.5, hx + 1, hy - 4.2);
  g.quadraticCurveTo(hx + 5, hy - 3.5, hx + 4.8, hy + 0.8);
  g.quadraticCurveTo(hx + 3.5, hy + 4.0, hx - 1, hy + 3.8);
  g.closePath();
  g.fill();

  // Tall ears
  g.fillStyle = coatDeep;
  g.beginPath(); g.moveTo(hx - 3, hy - 3); g.lineTo(hx - 4.5, hy - 8.5); g.lineTo(hx - 0.5, hy - 4); g.closePath(); g.fill();
  g.beginPath(); g.moveTo(hx + 0.5, hy - 3.5); g.lineTo(hx + 3.2, hy - 8.5); g.lineTo(hx + 4, hy - 3); g.closePath(); g.fill();
  pxDot(g, hx - 5, hy - 9, paw, 1, 2);
  pxDot(g, hx + 3, hy - 9, paw, 1, 2);

  // Cream cheeks, dark snout tip & clever eyes
  g.fillStyle = cream;
  g.fillRect(hx - 5, hy + 1, 9, 2.4);
  pxDot(g, hx - 7, hy + 1, eye, 1, 1);
  pxDot(g, hx - 3, hy - 1, eye, 1, 1);
  pxDot(g, hx + 1, hy - 1, eye, 1, 1);
}

// 6. 颠颠兔 (Soft blush-oatmeal bunny hopping in playful arcs)
function paintRabbitGrid(g, t, dark) {
  const fur = dark ? "rgba(232,222,216,0.86)" : "rgba(182,166,160,0.74)";
  const furSoft = dark ? "rgba(246,240,236,0.88)" : "rgba(214,200,194,0.78)";
  const earPink = dark ? "rgba(238,164,178,0.86)" : "rgba(222,138,154,0.82)";
  const eye = dark ? "rgba(28,22,22,0.96)" : "rgba(46,36,36,0.95)";
  const hopCycle = (t * 0.72) % 2;
  const hopArc = Math.max(0, Math.sin(hopCycle * Math.PI));

  g.save();
  g.translate(0, -hopArc * 4.5);

  // Fluffy cotton tail
  g.fillStyle = furSoft;
  g.beginPath(); g.arc(-6.5, 2.5, 2.6, 0, Math.PI * 2); g.fill();

  // Plump round body & paws
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(-0.5, 3.2, 6.4, 4.8, -0.06, 0, Math.PI * 2); g.fill();
  g.fillStyle = furSoft;
  g.beginPath(); g.ellipse(0.5, 4.5, 4.0, 2.6, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = fur;
  g.fillRect(-5, 6.5, 3, 2);
  g.fillRect(2, 6.5, 2.8, 2);

  // Tall bunny ears with soft sakura-pink inner ear
  const tilt = -0.15 - hopArc * 0.25;
  for (const [ex, rot] of [[2, tilt - 0.14], [4.6, tilt + 0.12]]) {
    g.save();
    g.translate(ex, -5);
    g.rotate(rot);
    g.fillStyle = fur;
    g.beginPath(); g.ellipse(0, -4.5, 2.0, 5.4, 0, 0, Math.PI * 2); g.fill();
    g.fillStyle = earPink;
    g.beginPath(); g.ellipse(0, -4.2, 0.9, 3.8, 0, 0, Math.PI * 2); g.fill();
    g.restore();
  }

  // Round head, eye, rosy cheek & tiny pink nose
  g.fillStyle = fur;
  g.beginPath(); g.ellipse(3.6, -1.8, 4.8, 4.3, 0, 0, Math.PI * 2); g.fill();
  pxDot(g, 5, -3, eye, 1, 1);
  pxDot(g, 4, -1, earPink, 1, 1);
  pxDot(g, 8, -2, earPink, 1, 1);
  g.restore();
}

// 7. 喔喔鹅 (Proud tall-necked warm-ivory goose with bright orange beak by shore)
function paintGooseGrid(g, t, dark) {
  const feather = dark ? "rgba(238,232,220,0.86)" : "rgba(182,174,160,0.74)";
  const wing = dark ? "rgba(208,200,186,0.88)" : "rgba(150,142,130,0.78)";
  const orange = dark ? "rgba(244,152,78,0.92)" : "rgba(228,130,54,0.88)";
  const eye = dark ? "rgba(24,20,16,0.96)" : "rgba(38,34,28,0.95)";
  const step = Math.sin(t * 3.4);

  // Orange webbed legs
  g.fillStyle = orange;
  g.fillRect(-2 + Math.round(step), 4, 1.5, 5);
  g.fillRect(2 - Math.round(step), 4, 1.5, 5);
  pxDot(g, -4 + Math.round(step), 9, orange, 3, 1);
  pxDot(g, 1 - Math.round(step), 9, orange, 3, 1);

  // Plump goose body & layered wing
  g.fillStyle = feather;
  g.beginPath(); g.ellipse(1.5, 1.2, 7.6, 4.6, -0.05, 0, Math.PI * 2); g.fill();
  // Perky tail
  g.beginPath(); g.moveTo(7, -1); g.lineTo(11, -3); g.lineTo(9, 2); g.closePath(); g.fill();
  g.fillStyle = wing;
  g.beginPath(); g.ellipse(2.5, 1.4, 4.6, 2.5, -0.1, 0, Math.PI * 2); g.fill();

  // Tall proud S-curved neck + head (facing left)
  const lean = Math.sin(t * 3.4) * 0.7;
  g.strokeStyle = feather;
  g.lineWidth = 3.2;
  g.lineCap = "round";
  g.beginPath();
  g.moveTo(-4, 1);
  g.bezierCurveTo(-5.5, -3, -4.5 + lean, -7, -5.5 + lean, -10);
  g.stroke();

  const hx = -5.8 + lean;
  const hy = -10.4;
  g.fillStyle = feather;
  g.beginPath(); g.ellipse(hx, hy, 3.4, 2.8, 0, 0, Math.PI * 2); g.fill();

  // Bright tangerine bill & crisp eye
  g.fillStyle = orange;
  g.fillRect(Math.round(hx - 7), Math.round(hy - 1), 4, 2);
  pxDot(g, hx - 1, hy - 1, eye, 1, 1);
}

// 8. 懵懵鲸 (Serene translucent pastel-blue whale gliding across calm bottom bay)
function paintWhaleGrid(g, t, dark) {
  const topCol = dark ? "rgba(98,154,198,0.88)" : "rgba(78,128,168,0.84)";
  const midCol = dark ? "rgba(132,184,224,0.82)" : "rgba(112,158,196,0.74)";
  const belly = dark ? "rgba(222,236,248,0.84)" : "rgba(196,214,228,0.72)";
  const spout = dark ? "rgba(164,212,242,0.72)" : "rgba(108,162,202,0.68)";
  const eye = dark ? "rgba(18,28,38,0.96)" : "rgba(30,44,58,0.95)";
  const blush = "rgba(226,144,158,0.68)";
  const tailW = Math.sin(t * 2.0) * 1.6;

  // Periodic delicate pixel water-spout mist above blowhole
  const sc = (t * 0.42) % 1;
  if (sc < 0.72) {
    const p = sc / 0.72;
    const h = 4 + p * 6;
    pxDot(g, 3, -9 - h * 0.3, spout, 1, 2);
    pxDot(g, 2 - p * 2, -9 - h * 0.75, spout, 1, 1);
    pxDot(g, 4 + p * 2, -9 - h * 0.75, spout, 1, 1);
    pxDot(g, 0 - p * 3, -8 - h * 0.6, spout, 1, 1);
    pxDot(g, 6 + p * 3, -8 - h * 0.6, spout, 1, 1);
  }

  // Sweeping crescent tail fluke
  g.fillStyle = topCol;
  g.beginPath();
  g.moveTo(-14, 1);
  g.lineTo(-22, -5 + tailW);
  g.lineTo(-18, 1 + tailW * 0.4);
  g.lineTo(-21, 6 + tailW);
  g.lineTo(-14, 2);
  g.closePath();
  g.fill();

  // Big sleek rounded whale body with dorsal-to-belly gradient
  const grad = g.createLinearGradient(0, -9, 0, 8);
  grad.addColorStop(0, topCol);
  grad.addColorStop(0.58, midCol);
  grad.addColorStop(1, belly);
  g.fillStyle = grad;
  g.beginPath();
  g.moveTo(-14, 1);
  g.bezierCurveTo(-8, -7, 2, -10, 10, -8);
  g.bezierCurveTo(17, -6, 19, -1, 17.5, 4);
  g.bezierCurveTo(16, 8, 6, 9, -3, 7);
  g.bezierCurveTo(-8, 6, -12, 3, -14, 1);
  g.closePath();
  g.fill();

  // Gentle side pectoral flipper
  g.fillStyle = topCol;
  g.beginPath(); g.ellipse(2, 6, 3.6, 1.8, 0.3, 0, Math.PI * 2); g.fill();

  // Crisp dark eye & soft blush pixel
  pxDot(g, 11, -1, eye, 1, 1);
  pxDot(g, 9, 1, blush, 2, 1);
}

// ---------------------------------------------------------------------------
// 8b. Unified Airy Translucent Pixel Landscape ("纸上山海" — 90% Clean Paper!)
// ---------------------------------------------------------------------------
function renderSceneToGrid(g, t, gw, gh) {
  const c = getColors();
  const dark = isDarkTheme();
  g.clearRect(0, 0, gw, gh);

  const seaTopG = Math.round(gh * 0.77);

  // 1. Luminous translucent pixel sun (Light) or crescent moon & stars (Dark)
  const sunX = Math.round(gw * 0.86);
  const sunY = Math.round(gh * 0.14);
  const sunR = Math.max(4, Math.min(7, Math.round(gw * 0.024)));
  for (let dy = -sunR - 2; dy <= sunR + 2; dy++) {
    for (let dx = -sunR - 2; dx <= sunR + 2; dx++) {
      const d = Math.hypot(dx, dy);
      if (d > sunR + 2) continue;
      if (dark && Math.hypot(dx - sunR * 0.45, dy + sunR * 0.15) < sunR * 0.85) continue;
      const al = d <= sunR * 0.7 ? 0.62 : (d <= sunR ? 0.36 : 0.12);
      pxDot(g, sunX + dx, sunY + dy, rgbaStr(c.sun, al));
    }
  }
  if (dark) {
    for (let i = 0; i < 16; i++) {
      const sx = Math.round(((i * 197.3 + 47) % 94 + 3) * 0.01 * gw);
      const sy = Math.round(((i * 59.1 + 19) % 30 + 4) * 0.01 * gh);
      const tw = 0.22 + 0.50 * (0.5 + 0.5 * Math.sin(t * 1.4 + i * 2.1));
      pxDot(g, sx, sy, rgbaStr(c.sun, tw));
    }
  }

  // 2. Airy translucent pixel clouds drifting gently across upper sky
  for (const cl of clouds) {
    const cx = (((cl.x + t * cl.speed) % 1.24) - 0.12) * gw;
    const cy = cl.y * gh;
    const s = cl.s;
    g.fillStyle = rgbaStr(c.cloud, 0.28);
    g.beginPath();
    g.ellipse(cx, cy, 8 * s, 2.4 * s, 0, 0, Math.PI * 2);
    g.ellipse(cx - 4 * s, cy + 1 * s, 5 * s, 2.0 * s, 0, 0, Math.PI * 2);
    g.ellipse(cx + 4 * s, cy + 1 * s, 5 * s, 1.9 * s, 0, 0, Math.PI * 2);
    g.fill();
  }

  // 3. Whisper-soft translucent mountain ridge silhouettes (airy pastel mist, NOT solid blocks!)
  for (let gx = 0; gx < gw; gx++) {
    const nx = gx / gw;
    const peakY = Math.round(
      gh * (0.58 - 0.13 * Math.exp(-Math.pow((nx - 0.14) / 0.15, 2)) - 0.18 * Math.exp(-Math.pow((nx - 0.87) / 0.17, 2)))
    );
    // Only draw a gentle 5-cell fading crest ribbon so paper stays bright and breathable!
    for (let k = 0; k < 6; k++) {
      const al = Math.max(0.05, 0.22 - k * 0.032);
      if ((gx + k) % 2 === 0 || k < 2) {
        pxDot(g, gx, peakY + k, rgbaStr(c.mtn, al));
      }
    }
  }

  // 4. Airy translucent meadow slope ribbons on left & right banks (framing the center card!)
  for (let gx = 0; gx < gw; gx++) {
    const nx = gx / gw;
    if (nx < 0.33) {
      const fall = Math.pow(Math.max(0, 1 - nx / 0.33), 0.72);
      const hy = Math.round(gh * (0.76 - 0.28 * fall));
      for (let k = 0; k < Math.min(18, seaTopG - hy); k++) {
        const fade = Math.max(0.06, 0.34 - k * 0.017);
        if (k < 2 || (gx * 7 + k * 13) % 3 !== 0) {
          pxDot(g, gx, hy + k, rgbaStr(k < 4 ? c.hillA : c.hillB, fade));
        }
      }
    }
    if (nx > 0.66) {
      const u = (nx - 0.66) / 0.34;
      const rise = Math.pow(u, 0.74);
      const hy = Math.round(gh * (0.76 - 0.38 * rise));
      for (let k = 0; k < Math.min(20, seaTopG - hy); k++) {
        const fade = Math.max(0.06, 0.34 - k * 0.015);
        if (k < 2 || (gx * 7 + k * 11) % 3 !== 0) {
          pxDot(g, gx, hy + k, rgbaStr(k < 4 ? c.hillA : c.hillB, fade));
        }
      }
    }
  }

  // 5. Delicate translucent pixel camp tent (left slope) & pixel pine trees (right ridge)
  const tentX = Math.round(gw * 0.20);
  const tentY = Math.round(gh * 0.48);
  for (let r = 0; r < 10; r++) {
    const half = Math.round(r * 0.9);
    for (let dx = -half; dx <= half; dx++) {
      const isRoof = r < 4;
      const isDoor = r >= 5 && Math.abs(dx) <= Math.max(0, r - 6);
      const col = isDoor
        ? rgbaStr(r >= 7 && Math.abs(dx) <= 1 ? c.tentGlow : c.tentDoor, isDoor && r >= 7 ? 0.72 : 0.56)
        : rgbaStr(isRoof ? c.tentB : c.tentA, isRoof ? 0.66 : 0.48);
      pxDot(g, tentX + dx, tentY + r, col);
    }
  }
  // Tiny fluttering pixel pennant atop camp tent
  pxDot(g, tentX, tentY - 2, rgbaStr(c.branch, 0.66), 1, 2);
  pxDot(g, tentX + 1, tentY - 2 + (Math.sin(t * 2.5) > 0 ? 0 : 1), rgbaStr(c.tentB, 0.72), 2, 1);

  // Subtle translucent pixel pine trees framing the right ridge
  const pines = [
    [Math.round(gw * 0.965), Math.round(gh * 0.35), 10],
    [Math.round(gw * 0.935), Math.round(gh * 0.45), 8],
    [Math.round(gw * 0.73), Math.round(gh * 0.56), 6],
    [Math.round(gw * 0.038), Math.round(gh * 0.46), 7],
  ];
  for (const [px, py, ph] of pines) {
    for (let r = 0; r < ph; r++) {
      const half = Math.floor(r * 0.55);
      for (let dx = -half; dx <= half; dx++) {
        pxDot(g, px + dx, py - ph + r, rgbaStr(r % 2 === 0 ? c.pineA : c.pineB, 0.42 + (r / ph) * 0.16));
      }
    }
    pxDot(g, px, py, rgbaStr(c.branch, 0.52), 1, 2);
  }

  // Tiny scattered pastel pixel wildflower dots on both banks
  const fls = [
    [0.06, 0.67, 0], [0.11, 0.73, 1], [0.23, 0.71, 0], [0.27, 0.74, 1],
    [0.74, 0.70, 1], [0.89, 0.66, 0], [0.93, 0.56, 1], [0.78, 0.60, 0],
  ];
  for (const [fxR, fyR, kind] of fls) {
    const fx = Math.round(fxR * gw);
    const fy = Math.round(fyR * gh);
    pxDot(g, fx, fy, rgbaStr(c.leafA, 0.52), 1, 2);
    pxDot(g, fx, fy - 1, rgbaStr(kind === 0 ? c.flowerA : c.flowerB, 0.72), 1, 1);
  }

  // 6. Overhanging translucent pixel tree branch on top-left (holds 🦥 悠悠懒!)
  const branchEndG = Math.round(gw * 0.25);
  const branchYAtG = (gx) => {
    const u = Math.max(0, Math.min(1, gx / Math.max(1, branchEndG)));
    return gh * (0.065 + 0.072 * Math.sin(u * 1.78) + 0.012 * u);
  };
  // Soft corner canopy pixel leaves
  for (let gy = 1; gy < Math.round(gh * 0.12); gy++) {
    const span = Math.round((1 - gy / (gh * 0.13)) * gw * 0.14);
    for (let gx = 0; gx < span; gx++) {
      if ((gx * 5 + gy * 7) % 3 === 0) {
        pxDot(g, gx, gy, rgbaStr((gx + gy) % 2 === 0 ? c.leafA : c.leafB, 0.24));
      }
    }
  }
  for (let gx = 0; gx <= branchEndG; gx++) {
    const by = Math.round(branchYAtG(gx));
    const thick = gx < branchEndG * 0.45 ? 2 : 1;
    pxDot(g, gx, by, rgbaStr(c.branch, 0.74), 1, thick);
    if (gx % 4 === 1 && gx > 3) {
      const sw = Math.sin(t * 1.5 + gx * 0.2) > 0 ? 0 : 1;
      pxDot(g, gx, by - 2 + sw, rgbaStr(c.leafA, 0.56), 2, 1);
      pxDot(g, gx + 1, by - 3 + sw, rgbaStr(c.leafB, 0.40), 2, 1);
    }
  }

  // 7. Airy translucent coastal shoreline & calm shimmering pixel waves across bottom bay
  for (let gx = 0; gx < gw; gx++) {
    const nx = gx / gw;
    if (nx < 0.30 || nx > 0.67) {
      pxDot(g, gx, seaTopG - 1, rgbaStr(c.sand, 0.34));
      if (gx % 2 === 0) pxDot(g, gx, seaTopG, rgbaStr(c.sand, 0.20));
    }
  }
  for (let r = 0; r < 8; r++) {
    const wy = seaTopG + 2 + Math.round((r / 8) * (gh - seaTopG - 3));
    const dir = r % 2 === 0 ? 1 : -0.7;
    const shift = t * (2.6 + r * 0.4) * dir;
    for (let gx = 0; gx < gw; gx++) {
      const waveVal = Math.sin((gx - shift) * 0.22 + r * 1.7);
      if (waveVal > 0.52) {
        const al = (waveVal - 0.52) * 0.68 + 0.08;
        pxDot(g, gx, wy, rgbaStr(r % 2 === 0 ? c.waveA : c.waveB, Math.min(0.42, al)));
      }
    }
  }

  // 8. Floating translucent pixel inspiration lanterns
  for (const lt of lanterns) {
    if (lt.rising) {
      const age = elapsedSec - lt.birth;
      const prog = Math.min(1, age / 3.4);
      const ease = 1 - Math.pow(1 - prog, 3);
      lt.yRatio = 0.48 + ((lt.targetY || 0.13) - 0.48) * ease;
      if (prog >= 1) lt.rising = false;
    }
    const lx = Math.round((((lt.xRatio + t * lt.speed) % 0.88) + 0.06) * gw);
    const ly = Math.round(lt.yRatio * gh + Math.sin(t * 1.5 + lt.phase) * 0.9);
    const pulse = 0.65 + 0.35 * Math.sin(t * 2.1 + lt.phase);
    pxDot(g, lx - 1, ly - 1, rgbaStr(c.lantern, 0.16 * pulse), 3, 3);
    pxDot(g, lx, ly, rgbaStr(c.lantern, 0.78 * pulse), 1, 1);
  }

  // 9. Paint all 8 《现在就出发》 Companion Animals directly onto the unified pixel grid!
  animalHitboxes = [];
  const sc = Math.min(1.15, Math.max(0.78, gw / 215));

  const placeGridAnimal = (id, cxG, cyG, aSc, flipX, rot, drawFn, hwG, hhG) => {
    const meta = ANIMALS.find(x => x.id === id);
    g.save();
    g.translate(cxG, cyG);
    if (rot) g.rotate(rot);
    if (flipX) g.scale(-aSc, aSc);
    else g.scale(aSc, aSc);
    drawFn();
    g.restore();
    if (meta) {
      animalHitboxes.push({
        animal: meta,
        xG: cxG - hwG * aSc,
        yG: cyG - hhG * aSc,
        wG: hwG * 2 * aSc,
        hG: hhG * 2 * aSc,
      });
    }
  };

  // (1) 悠悠懒 hanging from top-left pixel tree branch
  const slothXG = Math.min(branchEndG * 0.56, gw * 0.135);
  const slothYG = branchYAtG(slothXG) + 0.5;
  placeGridAnimal("sloth", slothXG, slothYG, sc * 1.05, false, Math.sin(t * 0.9) * 0.055,
    () => paintSlothGrid(g, t, dark), 14, 14);

  // (2) 呆呆鸟 gliding calmly across upper open sky
  const bCycle = (t * 0.042 + 0.24) % 1;
  const bRight = bCycle < 0.5;
  const bU = bRight ? bCycle * 2 : (1 - bCycle) * 2;
  const birdXG = gw * (0.28 + bU * 0.44);
  const birdYG = gh * 0.12 + Math.sin(t * 1.7) * 1.6;
  placeGridAnimal("bird", birdXG, birdYG, sc * 1.02, !bRight, 0,
    () => paintBirdGrid(g, t, dark), 12, 9);

  // (3) 闪闪豹 poised on upper-right ridge looking inward
  const leoPhase = t * 0.36 + 1.9;
  const leoXG = gw * 0.84 + Math.sin(leoPhase) * gw * 0.018;
  const leoYG = gh * 0.35;
  placeGridAnimal("leopard", leoXG, leoYG, sc * 1.04, Math.cos(leoPhase) > 0, 0,
    () => paintLeopardGrid(g, t, dark), 16, 11);

  // (4) 敦敦熊 sitting cozily beside glowing camp pot on left clearing
  const bearXG = gw * 0.095;
  const bearYG = gh * 0.515;
  placeGridAnimal("bear", bearXG, bearYG, sc * 1.04, false, 0,
    () => paintBearGrid(g, t, dark), 16, 13);

  // (5) 忽忽狐 trotting gently on mid-right sunlit meadow slope
  const foxPhase = t * 0.45 + 2.1;
  const foxXG = gw * 0.855 + Math.sin(foxPhase) * gw * 0.025;
  const foxYG = gh * 0.565;
  placeGridAnimal("fox", foxXG, foxYG, sc * 1.04, Math.cos(foxPhase) > 0, 0,
    () => paintFoxGrid(g, t, dark), 16, 10);

  // (6) 颠颠兔 hopping playfully on lower-left clover patch
  const rabPhase = t * 0.34;
  const rabXG = gw * 0.185 + Math.sin(rabPhase) * gw * 0.028;
  const rabYG = gh * 0.708;
  placeGridAnimal("rabbit", rabXG, rabYG, sc * 1.02, Math.cos(rabPhase) < 0, 0,
    () => paintRabbitGrid(g, t, dark), 11, 11);

  // (7) 喔喔鹅 strutting proudly along lower-right cove shore
  const gPhase = t * 0.44 + 2.2;
  const gooseXG = gw * 0.81 + Math.sin(gPhase) * gw * 0.028;
  const gooseYG = seaTopG - 4;
  placeGridAnimal("goose", gooseXG, gooseYG, sc * 1.02, Math.cos(gPhase) > 0, 0,
    () => paintGooseGrid(g, t, dark), 12, 12);

  // (8) 懵懵鲸 gliding peacefully across bottom calm cove directly below card
  const wPhase = t * 0.21;
  const whaleXG = gw * (0.50 + Math.sin(wPhase) * 0.20);
  const whaleYG = seaTopG + Math.max(9, (gh - seaTopG) * 0.48) + Math.sin(t * 1.1) * 0.9;
  placeGridAnimal("whale", whaleXG, whaleYG, sc * 1.16, Math.cos(wPhase) < 0, 0,
    () => paintWhaleGrid(g, t, dark), 22, 12);
}

// Composite the offscreen grid onto the luminous paper canvas as CRISP TRANSLUCENT GLASS PIXELS!
function drawSceneFrame(t) {
  if (!ctx) return;
  const c = getColors();
  const dark = isDarkTheme();
  const W = stageW;
  const H = stageH;

  // 1. Pure, breathable, ultra-clean gallery paper wash
  const bg = ctx.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, c.paperTop);
  bg.addColorStop(0.55, c.paper);
  bg.addColorStop(1, c.paperBot);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  // 2. Render entire unified scene onto integer pixel grid
  const cell = prefs.grid === "fine"
    ? Math.max(5, Math.min(6, Math.round(W / 230)))
    : Math.max(7, Math.min(9, Math.round(W / 170)));
  const gw = Math.max(80, Math.ceil(W / cell));
  const gh = Math.max(56, Math.ceil(H / cell));

  const gc = ensureGridBuffer(gw, gh);
  if (!gc || !gc.getImageData) {
    // Headless Node mock fallback (no getImageData)
    ctx.save();
    ctx.scale(cell, cell);
    renderSceneToGrid(ctx, t, gw, gh);
    ctx.restore();
    animalHitboxes = animalHitboxes.map(hb => ({
      animal: hb.animal,
      x: hb.xG * cell,
      y: hb.yG * cell,
      w: hb.wG * cell,
      h: hb.hG * cell,
    }));
    return;
  }

  renderSceneToGrid(gc, t, gw, gh);
  const data = gc.getImageData(0, 0, gw, gh).data;

  // 3. Draw each occupied cell as a luminous translucent frosted-glass pixel tile
  //    with 1px clean paper gap + batched subtle inner specular highlight pass
  const tile = Math.max(2, cell - 1);
  const hiColor = dark ? "rgba(255,255,255,0.10)" : "rgba(255,255,255,0.28)";
  const hiSpan = Math.max(1, tile - 3);
  const hiCoords = tile >= 4 ? [] : null;

  for (let gy = 0; gy < gh; gy++) {
    const py = gy * cell;
    for (let gx = 0; gx < gw; gx++) {
      const idx = (gy * gw + gx) * 4;
      const aByte = data[idx + 3];
      if (aByte < 14) continue;

      const r = data[idx];
      const gCol = data[idx + 1];
      const b = data[idx + 2];

      // Subtle deterministic glass-mosaic tonal sparkle across neighboring pixels
      const hash = ((gx * 73 + gy * 151) & 15) / 15;
      const baseA = aByte / 255;
      const alpha = Math.round(Math.min(0.95, Math.max(0.08, baseA * (0.86 + hash * 0.22))) * 50) / 50;

      const px = gx * cell;
      ctx.fillStyle = `rgba(${r},${gCol},${b},${alpha})`;
      ctx.fillRect(px, py, tile, tile);

      if (hiCoords && baseA > 0.34) {
        hiCoords.push(px + 1, py + 1);
      }
    }
  }

  if (hiCoords && hiCoords.length) {
    ctx.fillStyle = hiColor;
    for (let i = 0; i < hiCoords.length; i += 2) {
      ctx.fillRect(hiCoords[i], hiCoords[i + 1], hiSpan, 1);
    }
  }

  // Convert grid hitboxes to screen coordinates for gentle animal hover tooltip
  animalHitboxes = animalHitboxes.map(hb => ({
    animal: hb.animal,
    x: hb.xG * cell,
    y: hb.yG * cell,
    w: hb.wG * cell,
    h: hb.hG * cell,
  }));
}

function resizeCanvas() {
  const host = typeof root.closest === "function"
    ? (root.closest(".workspace-leaf-content") || root.closest(".markdown-preview-view") || root.closest(".markdown-source-view"))
    : null;
  const targetH = host && host.clientHeight > 240
    ? host.clientHeight
    : (typeof window !== "undefined" && window.innerHeight > 240 ? window.innerHeight : 740);
  stage.style.height = `${targetH}px`;
  const rect = stage.getBoundingClientRect ? stage.getBoundingClientRect() : { width: 1200, height: targetH };
  stageW = Math.max(320, Math.round(rect.width || 1200));
  stageH = Math.max(240, Math.round(rect.height || targetH));
  dpr = Math.min(2, (typeof window !== "undefined" && window.devicePixelRatio) || 1);
  canvas.width = Math.round(stageW * dpr);
  canvas.height = Math.round(stageH * dpr);
  if (ctx) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  drawSceneFrame(elapsedSec);
}

let cleanedUp = false;
function stopAnim() {
  if (animId && typeof cancelAnimationFrame === "function") cancelAnimationFrame(animId);
  animId = 0;
}

function startAnim() {
  if (cleanedUp || prefs.paused || animId) return;
  if (typeof document !== "undefined" && document.hidden) return;
  if (typeof requestAnimationFrame !== "function") return;
  lastFrameTs = 0;
  animId = requestAnimationFrame(tick);
}

function tick(ts) {
  animId = 0;
  if (cleanedUp || !root.isConnected) {
    cleanup();
    return;
  }
  if (prefs.paused || (typeof document !== "undefined" && document.hidden)) {
    return;
  }
  if (!lastFrameTs) lastFrameTs = ts;
  const dtMs = ts - lastFrameTs;

  // Gentle ~24 fps smooth translucent pixel motion (zero idle wakeups when paused/hidden)
  if (dtMs >= 42) {
    elapsedSec += Math.min(0.1, dtMs / 1000);
    lastFrameTs = ts;
    drawSceneFrame(elapsedSec);
  }
  if (typeof requestAnimationFrame === "function") {
    animId = requestAnimationFrame(tick);
  }
}

// ---------------------------------------------------------------------------
// 9. Events & Zero-Leak Lifecycle Cleanup
// ---------------------------------------------------------------------------
function updateTooltipFromEvent(e) {
  const rect = stage.getBoundingClientRect ? stage.getBoundingClientRect() : null;
  if (!rect) return;
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  let found = null;
  for (const hb of animalHitboxes) {
    if (mx >= hb.x - 6 && mx <= hb.x + hb.w + 6 && my >= hb.y - 6 && my <= hb.y + hb.h + 6) {
      found = hb;
      break;
    }
  }
  if (found) {
    hoveredAnimal = found.animal.id;
    tooltipEl.textContent = `${found.animal.animalName} · ${found.animal.roleLabel}`;
    tooltipEl.style.left = `${Math.max(96, Math.min(stageW - 96, found.x + found.w * 0.5))}px`;
    tooltipEl.style.top = `${Math.max(52, found.y)}px`;
    tooltipEl.classList.add("is-visible");
  } else if (hoveredAnimal) {
    hoveredAnimal = null;
    tooltipEl.classList.remove("is-visible");
  }
}

canvas.addEventListener("mousemove", updateTooltipFromEvent);
canvas.addEventListener("mouseleave", () => {
  hoveredAnimal = null;
  tooltipEl.classList.remove("is-visible");
});

historyBtn.addEventListener("click", () => {
  drawerOpen = !drawerOpen;
  drawer.classList.toggle("is-open", drawerOpen);
});
drawerCloseBtn.addEventListener("click", () => {
  drawerOpen = false;
  drawer.classList.remove("is-open");
});

pinBtn.addEventListener("click", () => {
  const leaf = findOwnLeaf();
  const nextPinned = !isLeafPinned(leaf);
  prefs.autoPin = nextPinned;
  savePrefs();
  if (leaf && typeof leaf.setPinned === "function") {
    try { leaf.setPinned(nextPinned); } catch (_) {}
  }
  syncPinLabel();
});

const PALETTE_ORDER = ["pastel", "sage", "ink"];
paletteBtn.addEventListener("click", () => {
  const idx = PALETTE_ORDER.indexOf(prefs.palette);
  prefs.palette = PALETTE_ORDER[(idx + 1) % PALETTE_ORDER.length];
  savePrefs();
  applyThemeVars();
  drawSceneFrame(elapsedSec);
});

gridBtn.addEventListener("click", () => {
  prefs.grid = prefs.grid === "fine" ? "coarse" : "fine";
  savePrefs();
  applyThemeVars();
  drawSceneFrame(elapsedSec);
});

pauseBtn.addEventListener("click", () => {
  prefs.paused = !prefs.paused;
  savePrefs();
  applyThemeVars();
  if (prefs.paused) {
    stopAnim();
    drawSceneFrame(elapsedSec);
  } else {
    drawSceneFrame(elapsedSec);
    startAnim();
  }
});

compassBtn.addEventListener("click", (e) => openTarget(snapshot.memPath, Boolean(e.metaKey || e.ctrlKey)));
welcomeLinkBtn.addEventListener("click", (e) => openTarget(`${DASHBOARD_DIR}/Welcome_Home.md`, Boolean(e.metaKey || e.ctrlKey)));

linkBtn.addEventListener("click", () => {
  pickerOpen = !pickerOpen;
  pickerEl.classList.toggle("is-open", pickerOpen);
  if (pickerOpen) {
    pickerInput.value = "";
    renderPickerList("");
    pickerInput.focus();
  }
});

pickerInput.addEventListener("input", () => renderPickerList(pickerInput.value));
pickerInput.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    pickerOpen = false;
    pickerEl.classList.remove("is-open");
    textarea.focus();
  }
});

textarea.addEventListener("input", () => {
  textarea.style.height = "66px";
  textarea.style.height = `${Math.min(180, Math.max(66, textarea.scrollHeight))}px`;
});

textarea.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    handleSaveIdea(false);
  }
});

saveBtn.addEventListener("click", () => handleSaveIdea(false));
longWriteBtn.addEventListener("click", () => handleSaveIdea(true));

const onDocClick = (e) => {
  const target = e?.target;
  if (pickerOpen && !pickerEl.contains(target) && !linkBtn.contains(target)) {
    pickerOpen = false;
    pickerEl.classList.remove("is-open");
  }
  if (drawerOpen && !drawer.contains(target) && !historyBtn.contains(target)) {
    drawerOpen = false;
    drawer.classList.remove("is-open");
  }
};
const onVisChange = () => {
  if (typeof document !== "undefined" && document.hidden) {
    stopAnim();
  } else {
    startAnim();
  }
};
const onWinResize = () => resizeCanvas();
let resizeObs = null;
let themeObs = null;
let activeLeafRef = null;
let layoutChangeRef = null;

function refreshOnFocus() {
  if (cleanedUp || !root.isConnected) return;
  kickerEl.textContent = `科研-现在就出发 · ${getTimeGreeting()}`;
  snapshot = readVaultSnapshot();
  renderSnapshotUI();
  syncPinLabel();
}

if (typeof window !== "undefined") {
  window.addEventListener("resize", onWinResize);
}
if (typeof document !== "undefined") {
  document.addEventListener("click", onDocClick);
  document.addEventListener("visibilitychange", onVisChange);
  if (typeof MutationObserver === "function" && document.body) {
    themeObs = new MutationObserver(() => {
      applyThemeVars();
      drawSceneFrame(elapsedSec);
    });
    themeObs.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  }
}
if (typeof ResizeObserver === "function") {
  resizeObs = new ResizeObserver(() => resizeCanvas());
  resizeObs.observe(stage);
  const hostView = typeof root.closest === "function"
    ? (root.closest(".workspace-leaf-content") || root.closest(".markdown-preview-view") || root.closest(".markdown-source-view"))
    : null;
  if (hostView) resizeObs.observe(hostView);
}
if (obsidianApp?.workspace?.on) {
  activeLeafRef = obsidianApp.workspace.on("active-leaf-change", (leaf) => {
    const own = findOwnLeaf();
    if (own && leaf === own) refreshOnFocus();
  });
  layoutChangeRef = obsidianApp.workspace.on("layout-change", () => {
    if (!cleanedUp && root.isConnected) syncPinLabel();
  });
}

function cleanup() {
  if (cleanedUp) return;
  cleanedUp = true;
  stopAnim();
  if (resizeObs) { resizeObs.disconnect(); resizeObs = null; }
  if (themeObs) { themeObs.disconnect(); themeObs = null; }
  if (toastTimer) { clearTimeout(toastTimer); toastTimer = null; }
  if (obsidianApp?.workspace?.offref) {
    if (activeLeafRef) { obsidianApp.workspace.offref(activeLeafRef); activeLeafRef = null; }
    if (layoutChangeRef) { obsidianApp.workspace.offref(layoutChangeRef); layoutChangeRef = null; }
  }
  if (typeof window !== "undefined") {
    window.removeEventListener("resize", onWinResize);
  }
  if (typeof document !== "undefined") {
    document.removeEventListener("click", onDocClick);
    document.removeEventListener("visibilitychange", onVisChange);
  }
}

// Deterministic teardown via Dataview's Obsidian MarkdownRenderChild lifecycle
if (dv?.component && typeof dv.component.register === "function") {
  dv.component.register(cleanup);
}

// Initial mount: switch to full-bleed Reading View & pin tab automatically
ensureLaunchpadLeafMode();
applyThemeVars();
renderSnapshotUI();
resizeCanvas();
if (typeof requestAnimationFrame === "function") {
  requestAnimationFrame(() => {
    if (!cleanedUp) resizeCanvas();
  });
}
startAnim();
```
