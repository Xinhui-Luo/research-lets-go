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

const SCENE_ORDER = ["camp", "cafe", "lab", "study"];
const SCENE_LABELS = {
  camp: "山海营地",
  cafe: "海边咖啡馆",
  lab: "科研实验室",
  study: "静谧书房",
};
const DEFAULT_PREFS = {
  scene: "camp",       // "camp" | "cafe" | "lab" | "study"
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
    scene: SCENE_ORDER.includes(src.scene) ? src.scene : DEFAULT_PREFS.scene,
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
      paper: "#f7f8fa",
      paperTop: "#f7f8fa",
      paperBot: "#f4f6f9",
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
      paper: "#131720",
      paperTop: "#131720",
      paperBot: "#141923",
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

const sceneBtn = rightGroup.createEl("button", {
  cls: "rlg-dh-pill",
  attr: { type: "button", "data-action": "cycle-scene", title: "点击切换场景：山海营地 / 海边咖啡馆 / 科研实验室 / 静谧书房" },
});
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

const bottomHintEl = stage.createDiv({ cls: "rlg-dh-bottom-hint", text: "山海营地 · 8 位出发伙伴在线陪伴" });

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

  const activeSceneLabel = SCENE_LABELS[prefs.scene] || SCENE_LABELS.camp;
  sceneBtn.textContent = `场景 · ${activeSceneLabel}`;
  bottomHintEl.textContent = `${activeSceneLabel} · 8 位出发伙伴在线陪伴`;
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
// 8. Multi-Scene Translucent Glass-Pixel Engine (4 套可切换日夜透明像素场景)
//    Scenes: 山海营地 (camp) | 海边咖啡馆 (cafe) | 科研实验室 (lab) | 静谧书房 (study)
//    Architecture:
//      1) Lazy-decode embedded 240x135 day/night WebP sprites on demand (zero external
//         files, 100% offline, instant scene switching).
//      2) Pre-bake the entire translucent glass-pixel mosaic onto an offscreen canvas
//         whenever scene, Light/Dark theme, palette wash, fine/coarse grid, or size changes.
//      3) Composite tailored per-scene ambient pixel micro-animations (campfire/coffee/
//         flask/tea steam, embers & lamp shimmer, whale mist, fireflies/stars/leaves,
//         and floating pixel inspiration lanterns) on the exact same crisp pixel grid.
// ---------------------------------------------------------------------------
const SPRITE_W = 240;
const SPRITE_H = 135;
const SCENES = {
  camp: {
    id: "camp",
    label: "山海营地",
    lightBg: [245, 246, 248],
    darkBg: [21, 25, 34],
    light: "data:image/webp;base64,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",
    dark: "data:image/webp;base64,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",
    boxes: [
      { id: "sloth",   x: 0.06, y: 0.08, w: 0.15, h: 0.25 },
      { id: "bird",    x: 0.21, y: 0.12, w: 0.08, h: 0.14 },
      { id: "bear",    x: 0.12, y: 0.63, w: 0.10, h: 0.27 },
      { id: "rabbit",  x: 0.24, y: 0.69, w: 0.09, h: 0.20 },
      { id: "whale",   x: 0.53, y: 0.77, w: 0.19, h: 0.19 },
      { id: "goose",   x: 0.71, y: 0.74, w: 0.13, h: 0.21 },
      { id: "leopard", x: 0.79, y: 0.56, w: 0.12, h: 0.22 },
      { id: "fox",     x: 0.86, y: 0.58, w: 0.12, h: 0.21 },
    ],
  },
  cafe: {
    id: "cafe",
    label: "海边咖啡馆",
    lightBg: [246, 246, 248],
    darkBg: [21, 24, 36],
    light: "data:image/webp;base64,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",
    dark: "data:image/webp;base64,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",
    boxes: [
      { id: "sloth",   x: 0.06, y: 0.09, w: 0.15, h: 0.24 },
      { id: "bird",    x: 0.21, y: 0.13, w: 0.08, h: 0.13 },
      { id: "bear",    x: 0.06, y: 0.47, w: 0.11, h: 0.26 },
      { id: "rabbit",  x: 0.19, y: 0.56, w: 0.09, h: 0.24 },
      { id: "whale",   x: 0.54, y: 0.80, w: 0.18, h: 0.17 },
      { id: "goose",   x: 0.71, y: 0.76, w: 0.12, h: 0.19 },
      { id: "leopard", x: 0.80, y: 0.54, w: 0.09, h: 0.27 },
      { id: "fox",     x: 0.89, y: 0.55, w: 0.10, h: 0.26 },
    ],
  },
  lab: {
    id: "lab",
    label: "科研实验室",
    lightBg: [246, 246, 248],
    darkBg: [21, 27, 39],
    light: "data:image/webp;base64,UklGRhYbAABXRUJQVlA4IAobAADwWQCdASrwAIcAPj0aikQiIaEhKZebGEAHiWUcRg6osgZh9g5tfZ7lvFh2LxkraX/B9Xn6P3n/mQ83n/nesf/N+oB/T+pJ9AvpbP7553eDtcl/0PhP42/ZXuhyj+sfMn+Xffj+P/gPP//g+G/xh1CPyH+a/7HxN9sttn+j9Av2Y+u9+//ueif2D/63uAfz7+wf9Lys/Cu8t9gH+gf3j/2f5/3bP7f/6f6vz3foP+a/aT4CP55/bv+/68Hsu9IH9wxrHAPjOCy9+kHjoa7002PDqXLrdw76fXjZDf8cc2mpUK1hTn+G+RskV4M6h39nU2X2zWcZJQxqcjB3kAfsevjh/2VKzOh9I79qsbPVbmmAe/aigW5kMb7n9lVB19Sf77mK8tv3FmeSafjpdAiVHspSLTZhdMCOU0WWzU7eSjEezk2qaKBjv4o3FbecEnSfWUHbz4sY10KPzmFHhmbdgG/6wJBa7uU/qEQc9zFawDfdO4Zrc08LLux+si7+EbQJX+9rkjSk8bljeI4VoWQHrFct86yT4g48tlRqHVTwE5WTS8spFHa2iuYDCICbaTXH+p6TgZzlPoHN/mQjkw8893Hct1tw8Br/lsXjdqnBgkDAUaR5+2tv1LJdasPPMOyoKZondWiQAvDEZhSpYFiemyhSi8QAAZ9pU7RaGqqlnMgpOZ8igcTTEgc53VrXljMPFQKwo1PdsEWKgJ+PfwPtnxp4a24s5O66SpaswvSMPTWE1C6753nlqC1pNDvh6qxZ2r7SlfJ5IbYZ55SsjNr4g5JCAM3V5ATHc0Lp30ctHn4gEQjcxMCpeCFg9emZ2UmUXfiZY8xW3XymJT478t0ouIrm2fDKdl9Db1+JtjHQAZH7rhHOAysYpbi5W52oEC4Q82pRaWGIoEiP1DUILKm9M+p2f5xtlNiiWoyMGR2Zu/h3/x+95Wx+Yokp+xuBJZtEzAovNmXBdw6EAAD+/0FSd6s290CzT43hTLENXprsdC12jQxgtj+Ppj8yA5LtSQlbm9ww84jxKpBhvemu34qIWfvMGXl7uKb7eSXjSYpjPcKNTkGq5AT/Nrui48ykVDR+Vgo72u5M51NfVGN8pli6cZSM90cS2KOgjc/1PxyFejdvI2/fXRONFRm3VDgdF7iCw7vgNmXwqVwtY/7ufJghtifEo0/fzaxvgyUDFNoSK+dIfBCi7KNk8hi5irTvCCXrvDDJMdoq/xPGHrlsf5sHlLcNdhpRFSPaBLM+OV6JgHqUIFLtQXP3SYKNxtTxB6bnNOFXOa2xjkUN1iRMI0KzJuVytVws6buDoeF+mWjYnDn++YMJFdwSdLjbZT4GpYy0qY3nj5YpT3aaH+W+8VDjHHYPShLJsenbBjPbDM1Nv4RjNo7OzGynpHiJzJExvRuan+ja7yxW1fAN3lLzdJgvMJmeAOM9GAnYu9oIsjiZ5B1LfvUtYWUJJUUiakX57hUB3ZLzwn1WONsfbHkALheHUqjIcKgtEFOHS3/iAdicnEXUyyyUBhSo6qBU93ykWVZ/ofBze0PJriab5MzKCDBLiq4AZuOYP7Ke5BNg2I9LqWmDbcRC43HZXIX9UYrVhKlgYvq9G8zj/Jw/1ZbZ27RzPLAUv5ZWZmrcQ9RKTxlqdnbFLzzg9uYctnG7k+NGDTnrd+Tq4Advz6OFQVV9Cw3I8etqKF9u4Ed0gGHiPIAeXYP7yx17eCW6TJUCOSSq8trn/1beonfkdCPB9aqklOLkDkIYYJ9feKMt7qnSUDY71me3RFbkXth7y3j5aXxTKqAs+QRkFGG1z3sMgfD/R5bgwrqv/zWYoXCD6AFRAYzTPLajddLTYDbEZ10GiJz1czIBXDzqXkfLKPTEQx1JfxT/Fo98hV4LkLw9DBcawhpfCs8/ewaDUNWJC80JBtg7G9h+pKhoWsDyE6vH4lSkFQhcLj35fmBlEn2bfJNXH+Mhdp1kO2JaHacsC8Z3ANMndIc7zhSiYYi2uSPkKMUVygHzIK1TgGG3XKC/3D9zNk+Mal374Ff6pwKZ45l3N3ect0afq7+n2X1RIT40c3uN9qDKUN+359htamcW5MnfBCKCdfJ6VcgfSMrVSps7VW90/Vuez/hiQGOxdKs5NpmZFa2Uw97cOD8NnBdLMnZgTgtWW/Hl76He1vw0ccjUIUc1VSYXaDnfCb2eM9J7l9Eg7pXIZuM3+zrfJnANdrIA7tP4plfs2k4NcNBHXkNnpF8rPvkn7UPzTzgH2QoZXiKbvWdmFr+x4F2eQaBN9jXhumlv4xMhom6EJrXna5ewXiydlRyPpIzI2PMw8Z3oArA1dIY1oO0XKSxS1DaECpcvNdxp9lcANNR8TxHnq/EXiwCaIjNaHYsvdbnXNmeUBG588oK7Qe4qwV5ih31KOfBxGlm8YH1abuIiCT5C/QDvkNbfsJI0LUKifnwYNcBSl8Mag/vOQMeq+7eOUSpSg6rUCZQI+JyMdxUrMHWxrUACbZFKQTpe3oVbvM8jNfADfbpicsbGiDVuayfcwl6hFChXOMwREReQEme/Ud+NU+6eMZqujjKculomxIAdJuX/J/eARnp7H63iXk2OkN8zBte7+0phOO+1r9Ya8ZPL3pC3x9NKKqQX+57bvisvMz/gNp8qW5HZh4oxHa3wdcQ214Vc1DsR/bO1gx0Xp4e1eY8u0l5M7Hvk3BDxguWm8ZLphXM7Gw0wubupDaQg3OYGEQVeLmniZi5GkVcNbYuZvaFblSwpjaXbFjrIkySw/ffJlwBkXgaRJOoUgVuplgkddB+ITGmDZWagxYwE7KYrvKuxFCbHv+N4P7w1ePu1rnb3NvAao5/MfYhXTVG8JYXO2UFl88JfGUnWE1QRibrfklY6R5xrC3tWZQCuEypmXlXPBctbXpbY3XQtV0LPBMIN0xuwOp+esVRph4Se92lL6EmHIPx20DwIYL9LcfHGsq35S87YQe+ajl5NxWAAAJggCYuwz3c3rOoMiXPnC+ru0IKLyG3OQP3tQkNmujTPD6yO/BUOrJS3DpSqf1QwPXccbn+Hh4h5E4OCY532Qhko2PKero3RlcK1FtZL3D3HqGQdVsYNl2pmpMQjiI9TgtSzyYyJCHOHQrQvR5J2dLaufBbTe/FZ27xJftwLMrbMD9V+bBS0/CwIyQLy6sfexEwpd+/LWq+hwa1FYv4gnEPOoEXboV9SdtUeBzY9aO3HbDjNgTrMFIEnFEcNLbWpnwAw3N9itMrxmr2sZQABcLZACfFi1igG6sCqUqfjNx16dIlNoXkPyo2l7pxpM9ZfyWd6Dwp7VzT9hZUlLUwe0sKwdsnX1v/OWE/TL15KBP05/3MegVfDxi8/24yDmyd96+J8Mv5YDBq1bxn8uCNUXpLresenSTv5MINO5LJA5hhbTl9VbBcg2BteSj8oRc7nffmfj9DtfsdaRmir/Ig1CNc5TX+pkTxvU3/4tig71hHD7DDR6FTHWJoGsRt70ZKdzGsfrK+m5m66pMFCtVcr1dZRVnH4U4fgsrWDEwrqcPObFiNkQ8z4bkkG/4fC1MOXH3/KgEaNYHTBA715XvYtXV+hqc5e3d+4/0ArSFXYr9Dz6YYr62PcE0jqCZXrvob8Og8xKIv7KhrHSil0ngiZ5JFxuG1MRfqlREkvtpC4X3ARih3c8ql4c2eNr+defOZ85e+mlV7u6i7I/nmq6oMLhs/l97HFbO4De/H8qv8ijdU7sln2jqAU/GPTsv+y8NJzO9Y5eqe+yPOfVOmDkmO/O5n79mJMR9oYlGAlcdE/6s1oXjz7a3eTdyO+QQHec0+56Y8qbNSM2M5RgJ28DE2BrmuWxSmN9SpDtWs6tuw2962zXoK3fY3LBTwodyx6nFEQiuXjeMBEl/FJeB61ZqhB2+XXU/QiJyeaKbGmZrEUy25lWuQdrgzw0RSTyr6tFdYWvcmox6OSUU5Rq8djmYn3c8bLOZaTazW6oRFqpSE2NeMs9MaRaD6ZtHnidVT2/R7IsmqV2sjc75t3P1T7+Q8D1Az/OXM8phpV8O8fJopkMnG6Kz36CJ7NJFkHokntA4tFsrURFzGvwOZNnbqLv6B+O1CYNwAn8/+wqisaqIt0ZDMFagpCg4JncBj/UlHwAnSZWfuJ8uS9Ux8be28W3WTFWSxfHKqFtqHgYr1uW6ld+RSHkvFPy+AnEtUyW0HomlYZnHGpYTJsL1Zznoj9DCGYS3bvhnHtBNIEo0ITlYCkKSzHHRxwgyn1IMjVvdaTwPiBWFTH2lSdoVSUPtmPxIrFoRRoxfdRFfnL5FAdpDBNb/AWXZ2lS2pw8oLi3cgiqoJJ9gZFMWdnERxTVemrlWSHeISU+Iff2NQc6rP56Uu2Qm3/bMDylJO/Y0W4Qi1e3CIJ2qDkYJFSqqXFBqbWjQbemfVCyePalf8QqNqYVbhiilZiTIa8wtRZATT7afY3cuHDEfEOA84HUKSbXJZopwDM56Iu/r+eYEnAUWnM/sC5PDB0spbvJRAJ9l5ShHtB81eZ0aGgQ37ulCzWWP86SX5NbqmOKsoj1lmDRSykU4CWB9UFg77nuNG6r8/OanOuF0cRnLYLoLaaFguvS+tKAYkBgXASbaN4+G6U00yJ7sicIl1arz+Sq2EKusQ/nb2ayq9796nJeaRe5uSc4PN9Xl7qXk08RHDkUMCEjtj7fGKz9g/FfDGK6Wh3rjj162J6reJBLup7i9HEXWXVooskO0/hU08WJ2dHL0KMZJmPCNEHXvjzXqTTglRKThX/XaFubu58uZLI2VBCyYQoPzcs2Oms5odAzdnlE5sL5TMNnCaCm/JkCZLXmC0twBhyrRCxZqeRT+nJRaQjFpZJr7p2maEw6sftw7PAqIMWgHple/3COlWzx0doY9v/42s+SJIN5xSovsIdLoyMqFcDGeraws/mlyr89O2FlYhemujz8OoWND2QDvvC/beM/gmVX+mfEeasKQMkdDE9tyZp8YmHUYAMxp2wG5+EZKavXrIK3saP+HgBvYn1NxBKOW6M6+rf1f2RgnaYe+n7ntMXMVf1r5i9vvy0dCVEdlnpl/d9QZrzn3ZLoK+coZYDKV9nWIEI6GwAhu5LHLBPlELd+oGpwEysNRJ2yuWFoTX9ddLf3a61HCFboG+F9v/Mc1fDBNe15Nez3w4/cfzsR+ajnkfFPN+UALoLv+jAROpCjgsCJuuwNMzYj8jhJzm0iytYGxifsIFdatHJPol85dftusugfcYNsj0CKc4FthN0T+1pCeIqRFmAsjcqiKy4d5cWNhknWxXD0sYrYlDFQxVoa6J95tHTtDmf1Wo2mDR3xWKiI5JCHmScBsHU+ZsShxlWlmkz+VOkcfRCZ5BKMmfo/z43jZMULZB/4/jJZLlqduhf4GeJy9kUVVRp5b0F9bKiZpknuY7071InDX/6xaJyF/6p3i4RPwTUs9iVVx8wCA+F2pbGedBcHYIpO4L3Wz+x4tTNo99zG5CEVQ/TmSYWZ9NXFSuxYiMWqsKDR906nKHTvLNr8npOsCtmZfWQ9tmzbNrvGATaG+J6oBc1XXtjXplADpQc+1+97JgtQLQsDDMhQu6xlA/mhSqmeMutreQFI+UXxSfg/Zz+P98a/r5nw2dD5Z0RBq8rlS83vm+AHsHtr1ZqdYjY3JtBSZqizld1yyOOqW7Z3EnRq3++Zh6m/CtcnuD96NzXrZrbtrr81AJc0CMMbgh0ySBAJZdNIqkEHmxVW02KBns2c7aMpg9nfz0z+ItsO2dKFojlD3ezu5t+5Uld1aDVsIeX5yePiyngGXcqFOLNTRJIi/xiT1+1yFipjDfDt6n8KY/pIi/ldXIMeRhlrCh79GUWH0eHBzXUewTzHY4vezxcezbNmBvH8gUvTzw4OhgZFDhOUFVJrbUYiPJgmnECVQEJZpv0XmGOcw4z/glAhNBu/nfcxIrA9vmWxHgzubtZ7H1tsiAokaU3dVr16NTqkrGphGDljjcn+3RYfA+miPTwo7IyCBTeOfuz3Oh09l3VoWxgKaeCoxMAgkQjtofnL6zQjUyWeDlhef4zY/CJA02N7ElVU2959aa+Qc7u1Z8QieJDqlFKi7GrAOp/G4KJx0tgbC8j+hj4UY5Fww1s4aEp70vYbRWk5YfWe8eXmWnOjKZYHcI5DoX/MohSKzo7T3sik3UhJZINfFAgNUddlAH/nsxXY9zryD6+z4ZD3c4sNoPSkAY4m8XBY0rCl2jbp5SodltFjkCe2u+7dXyw3eGnndlEXiFWLa772BZkTa1JnjjFP5s9RhMpInoQPJKcqVZOfRkUn82NJtzSnzEk9gOi0b9HEMmG8hG9Ls96K7sSb/ZzhClLmRJgeHHaUJsF+8gxHRDkxnqzJkrcAZglKl3K8kuxIv4kGERRLjgO99Xcymuvr6YmuPS+8wdDm2vselCCaFA/V9Pkwx5UpuuVskEUJjD02gEq9qMuxWYkF5U2UmwfFEkHv/OyZ7x6nDFhWsZnMGYIUycxt/stq6d77uFX2g9A4YgjHvF7DpCrzc4mR2NxXcdaqIKcg0mE95xO6rNhWUUbNLjuASK0XSuA2axHecynUOJ62JMbwZMmHxtZlYwbPXaS3ZTPQgGMTvUn2y3HPHlsQTsmwphG0n5slnT4eHTVVO6AWhhOklPtZ7zJP9Qc59H30Nt/Pl6ffngrWdewTMP89uHtMJbePPW/r7UCyMTyyCc1rLaTyZ1jJsliPZ9b1MSeRegPH3sChLTI1vCWnJsX3Z2tEhbCHtVkwoYZBElU1hNfly3mnvCWi/6AJlzsYN+We1E4csdlkUSuEO+EHWX7mk9ESoXyr5EirwswhTh0kRCOAp6/QCLbQpq+prMzQsEGu7wEn6q/7Ni/hLbJA0CiJOn39J67AvjhswmfTaoX3tQCAVfzHb7tiEEuBr78AwoFoN06vV5Yu/5r+jy5qGPw9e4e8mPmjBfLElkMS9L/FNCntGlMcVq7sD1SGRoYspUc30S7zUU/e9ibB0YetXbM8g12/Ovla9Sv/Kcfw1MpPdg6CqtVfY4b2l/vwN5jf+hQ2kFLcIhVUb5Xo7Y0M3P50DInEbkypt6YMCa5rP/2cjq4B/LSowL7m0aEPSaytxInf9T76Vn2Kd2WdIAWhlJZTZY0BDzTGsfKNzycj5O2O2Ii7mL8BYbTcsqv3LxcZFfL/xktX7YJy13g73A50EkwiE1dXlofYOSiVqUQzGnon6JmKyDHD5PedqicD1VytvGo90RarfD/sgiV6Qn+lGOj5vUSXMjs3Lne3bxuOjyXQpgQoIjrjZ9m4MSBj9gMDewLHEAFs6MZx7z8lrk6v2uJLsT8un0pbTGUkdFHRH7qXpXJ3quvtAuTsbMd7n69cR8oVeg44NqrWmcN0kP2TPPeYh8rydjFlSqmNTGWT2ELq6DzIOYeSSM2redIX6HSmqwoE7XOTxlcOMoA41HMGG76VyANzWY5ZMlL93n1PeZZGrM0meAVDCbtb35ZpD0mPQ+aOT+m8r21byuNLa1239/B3VqUr982QuaHMAj2JOFn49SpB433yeYFg5nVdrDpLts5WIgSuUD42cdUkkssTDA2dSEm6DuoyIx3Izjq2WUuUYtXkxa7P1wmGH7aHs+eTQ6W7JNuSQ8tWUC8v16mBEn3VnyciS4go/bvRjTNS80QV1rE+SlAnDhteN+gM+I3h+rzKPunXeczUWN/6Zg40FFDSuvFeIptmcxOUBDvPEDLdnACwPkz0zBWlm0X46OmSw9/oBP1VaF9YyoF/MvXcxmDQxChEYTCi0jeZO4PY1saiT4AurbmTK2cKss0GVzJYvUdgjwx2omMpAgrwzhbCbx6ammm9iMmWr++Hr5ruYxzfZphw79prTX4v8Ce7lueZRQHf2kBH8IGWSVLE7WjJfSD9iY6FySbRMAyAGtPwWxSc8tNn6yvcBjrQ0YCkoUQsm9ovhDHBar2VYAKRAE7jXmVwDnkbn8N4b+1yAATzptCmBPU2uvhok46gp2j+mWhNViRU3T9yiPtK/bqOko2BZvB4daA7VHIJAlPDKzurS7McR0AumS/IwGdHnzT8o2LS5usH4AI220nPPdEYI75LkIBEFRY+dVXiDuIpnhnCMcy1yk15mPb6tZC+KwlweQs65CbBzQn5yt4IAyhJK0nVlbsaFqLGxSfnq9kEgwV+6FFcFb6WlpiTB4uxo1kSNsw+npyRkJpdepHoVh6wlIQMqYQB6AKrUIzg+GvpsracI6JrwlYY5ciN40a1byJ2bRBrmT9q7bxy8QhTNpvuKQ1R17h0/gr6ghZpirfzyYR27VlTngZaLFrrA81scA0aCAhXmwydN15mdK5Fe1atTW/YeKCA4b1J3ciJDDsMA8802RjwGyDY6u97dlVQle0jW8YDnb1zfBxz/cFZbvMYkkZJT7LWxa8EyLLq4V4w06eeOohpsPSJhn75H9u2U47w6PWqud+hmHmq62u1O4rYyUpl43xd8Jbjkqy2NtcsV4+ktmSKAz15iaemNaxx7C3e3LXEgUyQDGOxT6vOyhnbbyvWxKrG6lZK08LlTZdbU5CoyrxU5Sj+qzLU5kdhjXOiVZ3MonRBBknFaouy6UqXj6wfIiPyp6p2M0hFpCzprb0WX9BsAuuFEFnr+bEVMurZdV2RzlxKNw30iR2LWapRoRL/Kz58Jj1q1y9XeHSxaxIKPhjRRA9kXthb6HjlLjAd1RuyCOCv6Rvb+dOew6t1wXO4NtemWVWWblP++8PNvoqbpoYM4Ix5cqD9mpPS1tJgS3yCzQQ8bw8YUoIunzEFb4KV/0Rx+udBuNecDA0Z7Kt8wLBEsQ/yY3eINklbJYqd5zU2hARMvdV3FCVhcrbaoWoLZHgIWayS4LDZWzQsO56Xl1nNrCQG9dSAnkJuQpazZNHOeaikGu9+zf+czr2ORVAQwxc+1pDH62B4PI7Vbc8gG70PNmGLplygM0rjWFajHwPSVRBBP8FgF/ksjJ7gS8sdznBi1Mu2AEgCxeNgzAo5E4kf6+UN4uhBeeD1ghWPUNEEYyiy3QrCW4oQYjHCUKq8uuXCFMrxTSysIRAb3Nj27E6Ga2zLlHSzzXKwjReIBw52ElXVAs0oQJsQolrxt1bW6IMbQO+LJZm/JU3gzCDkntW2tw377gVvx4jBb7SkpYO4zxTEeYTWd4OvKFBxPFj1x/YrljEQcFEBrJQKwJQ3E9kFwZdqrGZjUQYT5OINCTn+H7qzq6eQtji9UAwKR7KgwAA",
    dark: "data:image/webp;base64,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",
    boxes: [
      { id: "sloth",   x: 0.08, y: 0.16, w: 0.15, h: 0.23 },
      { id: "bird",    x: 0.18, y: 0.08, w: 0.07, h: 0.12 },
      { id: "bear",    x: 0.05, y: 0.45, w: 0.13, h: 0.30 },
      { id: "rabbit",  x: 0.22, y: 0.57, w: 0.10, h: 0.25 },
      { id: "whale",   x: 0.50, y: 0.81, w: 0.19, h: 0.17 },
      { id: "goose",   x: 0.66, y: 0.70, w: 0.12, h: 0.22 },
      { id: "leopard", x: 0.71, y: 0.50, w: 0.12, h: 0.24 },
      { id: "fox",     x: 0.85, y: 0.50, w: 0.10, h: 0.23 },
    ],
  },
  study: {
    id: "study",
    label: "静谧书房",
    lightBg: [246, 246, 248],
    darkBg: [22, 26, 37],
    light: "data:image/webp;base64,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",
    dark: "data:image/webp;base64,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",
    boxes: [
      { id: "sloth",   x: 0.08, y: 0.14, w: 0.14, h: 0.18 },
      { id: "bird",    x: 0.21, y: 0.14, w: 0.07, h: 0.12 },
      { id: "bear",    x: 0.07, y: 0.60, w: 0.10, h: 0.28 },
      { id: "rabbit",  x: 0.22, y: 0.66, w: 0.08, h: 0.22 },
      { id: "whale",   x: 0.54, y: 0.81, w: 0.18, h: 0.16 },
      { id: "goose",   x: 0.71, y: 0.76, w: 0.12, h: 0.19 },
      { id: "leopard", x: 0.79, y: 0.53, w: 0.08, h: 0.26 },
      { id: "fox",     x: 0.86, y: 0.55, w: 0.10, h: 0.24 },
    ],
  },
};

const PALETTE_TINTS = {
  pastel: { light: null,            dark: null,          strength: 0.00 },
  sage:   { light: [214, 234, 229], dark: [24, 52, 54],  strength: 0.15 },
  ink:    { light: [236, 226, 206], dark: [46, 39, 30],  strength: 0.19 },
};

const ctx = canvas.getContext ? canvas.getContext("2d") : null;
let stageW = 1200;
let stageH = 740;
let dpr = 1;
let animId = 0;
let elapsedSec = 0;
let lastFrameTs = 0;
let hoveredAnimal = null;
let animalHitboxes = [];

// Lazy-decoded sprite pixel buffers keyed by "<sceneId>:<mode>"
const spritePixels = Object.create(null);
const spriteLoading = Object.create(null);

function decodeSprite(sceneId, mode) {
  const key = `${sceneId}:${mode}`;
  if (spritePixels[key] || spriteLoading[key]) return;
  if (typeof Image === "undefined" || typeof document === "undefined" || !document.createElement) return;
  const scDef = SCENES[sceneId] || SCENES.camp;
  const uri = scDef[mode];
  if (!uri) return;
  spriteLoading[key] = true;
  const img = new Image();
  img.onload = () => {
    try {
      const sc = document.createElement("canvas");
      sc.width = SPRITE_W;
      sc.height = SPRITE_H;
      const sctx = sc.getContext ? sc.getContext("2d", { willReadFrequently: true }) : null;
      if (sctx && sctx.getImageData) {
        sctx.drawImage(img, 0, 0, SPRITE_W, SPRITE_H);
        spritePixels[key] = sctx.getImageData(0, 0, SPRITE_W, SPRITE_H).data;
        baseLayerKey = "";
        if (!cleanedUp) drawSceneFrame(elapsedSec);
      }
    } catch (_) {}
  };
  img.onerror = () => { spriteLoading[key] = false; };
  img.src = uri;
}

// Pre-baked offscreen glass-pixel mosaic cache
let baseLayerCanvas = null;
let baseLayerCtx = null;
let baseLayerKey = "";
let sceneRect = { x: 0, y: 0, w: 1200, h: 740, cell: 6 };

function hexToRgb(hex) {
  const h = String(hex || "#f7f8fa").replace("#", "");
  if (h.length !== 6) return [247, 248, 250];
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

function clamp255(v) {
  return v < 0 ? 0 : (v > 255 ? 255 : Math.round(v));
}

function computeSceneLayout(W, H) {
  const targetRatio = SPRITE_W / SPRITE_H;
  const viewRatio = W / Math.max(1, H);
  let drawW = W;
  let drawH = H;
  let offX = 0;
  let offY = 0;

  if (viewRatio < targetRatio) {
    const idealH = W / targetRatio;
    const maxFillH = idealH * 1.16;
    if (H <= maxFillH) {
      drawW = W;
      drawH = H;
    } else {
      drawW = W;
      drawH = maxFillH;
      offY = H - drawH;
    }
  } else {
    const idealW = H * targetRatio;
    const maxFillW = idealW * 1.14;
    if (W <= maxFillW) {
      drawW = W;
      drawH = H;
    } else {
      drawW = maxFillW;
      drawH = H;
      offX = (W - drawW) * 0.5;
    }
  }

  const cell = prefs.grid === "fine"
    ? Math.max(5, Math.min(6, Math.round(drawW / 240)))
    : Math.max(7, Math.min(9, Math.round(drawW / 168)));
  return { x: offX, y: offY, w: drawW, h: drawH, cell };
}

function rebuildAnimalHitboxes(sceneDef, layout) {
  const mapById = new Map(ANIMALS.map(a => [a.id, a]));
  animalHitboxes = (sceneDef.boxes || []).map(b => ({
    animal: mapById.get(b.id) || ANIMALS[0],
    x: layout.x + b.x * layout.w,
    y: layout.y + b.y * layout.h,
    w: b.w * layout.w,
    h: b.h * layout.h,
  }));
}

function ensureBaseLayer(W, H, dark, c) {
  const sceneId = SCENES[prefs.scene] ? prefs.scene : "camp";
  const sceneDef = SCENES[sceneId];
  const mode = dark ? "dark" : "light";
  const spKey = `${sceneId}:${mode}`;
  decodeSprite(sceneId, mode);

  const layout = computeSceneLayout(W, H);
  sceneRect = layout;
  rebuildAnimalHitboxes(sceneDef, layout);

  const pxData = spritePixels[spKey];
  const key = `${W}x${H}@${dpr}|${spKey}|${prefs.palette}|${prefs.grid}|${pxData ? 1 : 0}`;
  if (baseLayerCanvas && baseLayerKey === key) return baseLayerCanvas;

  if (typeof document === "undefined" || !document.createElement) return null;
  if (!baseLayerCanvas) {
    baseLayerCanvas = document.createElement("canvas");
    baseLayerCtx = baseLayerCanvas.getContext ? baseLayerCanvas.getContext("2d") : null;
  }
  if (!baseLayerCtx) return null;

  baseLayerCanvas.width = Math.round(W * dpr);
  baseLayerCanvas.height = Math.round(H * dpr);
  baseLayerCtx.setTransform(dpr, 0, 0, dpr, 0, 0);

  // 1. Clean breathable paper / midnight canvas backdrop
  const bgGrad = baseLayerCtx.createLinearGradient(0, 0, 0, H);
  bgGrad.addColorStop(0, c.paperTop);
  bgGrad.addColorStop(0.58, c.paper);
  bgGrad.addColorStop(1, c.paperBot);
  baseLayerCtx.fillStyle = bgGrad;
  baseLayerCtx.fillRect(0, 0, W, H);

  if (!pxData) {
    baseLayerKey = key;
    return baseLayerCanvas;
  }

  // 2. Rasterize the active 240x135 artwork as crisp translucent glass-pixel tiles
  const cell = layout.cell;
  const tile = Math.max(2, cell - 1);
  const bgRgb = hexToRgb(c.paper);
  const srcBg = dark ? sceneDef.darkBg : sceneDef.lightBg;
  const tintCfg = PALETTE_TINTS[prefs.palette] || PALETTE_TINTS.pastel;
  const tintRgb = tintCfg ? (dark ? tintCfg.dark : tintCfg.light) : null;
  const tintK = tintRgb ? tintCfg.strength : 0;

  const cols = Math.ceil(layout.w / cell);
  const rows = Math.ceil(layout.h / cell);
  const isCoarse = prefs.grid === "coarse";
  const hiColor = dark ? "rgba(255,255,255,0.08)" : "rgba(255,255,255,0.22)";
  const hiCoords = tile >= 4 ? [] : null;
  const fadeEdgeCols = layout.x > 4 ? Math.max(6, Math.round(cols * 0.05)) : 0;
  const fadeTopRows = layout.y > 4 ? Math.max(5, Math.round(rows * 0.06)) : 0;

  for (let gy = 0; gy < rows; gy++) {
    const py = Math.floor(layout.y + gy * cell);
    if (py >= H || py + tile <= 0) continue;
    const syF = ((gy + 0.5) / rows) * SPRITE_H;
    const sy0 = Math.min(SPRITE_H - 1, Math.max(0, Math.floor(syF)));
    const sy1 = isCoarse ? Math.min(SPRITE_H - 1, sy0 + 1) : sy0;

    let edgeFadeY = 1;
    if (fadeTopRows > 0 && gy < fadeTopRows) edgeFadeY = gy / fadeTopRows;

    for (let gx = 0; gx < cols; gx++) {
      const px = Math.floor(layout.x + gx * cell);
      if (px >= W || px + tile <= 0) continue;
      const sxF = ((gx + 0.5) / cols) * SPRITE_W;
      const sx0 = Math.min(SPRITE_W - 1, Math.max(0, Math.floor(sxF)));
      const sx1 = isCoarse ? Math.min(SPRITE_W - 1, sx0 + 1) : sx0;

      let R, G, B;
      if (isCoarse && (sx1 !== sx0 || sy1 !== sy0)) {
        const i00 = (sy0 * SPRITE_W + sx0) * 4;
        const i10 = (sy0 * SPRITE_W + sx1) * 4;
        const i01 = (sy1 * SPRITE_W + sx0) * 4;
        const i11 = (sy1 * SPRITE_W + sx1) * 4;
        R = (pxData[i00] + pxData[i10] + pxData[i01] + pxData[i11]) * 0.25;
        G = (pxData[i00 + 1] + pxData[i10 + 1] + pxData[i01 + 1] + pxData[i11 + 1]) * 0.25;
        B = (pxData[i00 + 2] + pxData[i10 + 2] + pxData[i01 + 2] + pxData[i11 + 2]) * 0.25;
      } else {
        const idx = (sy0 * SPRITE_W + sx0) * 4;
        R = pxData[idx];
        G = pxData[idx + 1];
        B = pxData[idx + 2];
      }

      const dr = R - srcBg[0];
      const dg = G - srcBg[1];
      const db = B - srcBg[2];
      const diff = Math.sqrt(dr * dr + dg * dg + db * db);

      let a = 0;
      let r1, g1, b1;
      if (!dark) {
        if (diff < 8.5) continue;
        const mask = Math.min(1.0, (diff - 8.5) / 14.0);
        const lum = 0.299 * R + 0.587 * G + 0.114 * B;
        const dR = R * 0.84 + lum * 0.16;
        const dG = G * 0.84 + lum * 0.16;
        const dB = B * 0.84 + lum * 0.16;
        const darkLift = Math.max(0.0, (215.0 - lum) / 215.0) * 38.0;
        r1 = dR + darkLift;
        g1 = dG + darkLift;
        b1 = dB + darkLift;
        a = mask * Math.min(0.70, 0.40 + (diff / 210.0) * 0.32);
      } else {
        if (diff < 10.0) continue;
        const mask = Math.min(1.0, (diff - 10.0) / 16.0);
        const lum = 0.299 * R + 0.587 * G + 0.114 * B;
        const dR = R * 0.84 + lum * 0.16;
        const dG = G * 0.84 + lum * 0.16;
        const dB = B * 0.84 + lum * 0.16;
        r1 = dR * 0.90 + 10.0;
        g1 = dG * 0.90 + 10.0;
        b1 = dB * 0.90 + 10.0;
        a = mask * Math.min(0.66, 0.35 + (diff / 220.0) * 0.33);
      }

      let edgeFadeX = 1;
      if (fadeEdgeCols > 0) {
        if (gx < fadeEdgeCols) edgeFadeX = gx / fadeEdgeCols;
        else if (gx >= cols - fadeEdgeCols) edgeFadeX = (cols - 1 - gx) / fadeEdgeCols;
      }
      a *= edgeFadeX * edgeFadeY;
      if (a < 0.04) continue;

      if (tintRgb) {
        r1 = r1 * (1 - tintK) + tintRgb[0] * tintK;
        g1 = g1 * (1 - tintK) + tintRgb[1] * tintK;
        b1 = b1 * (1 - tintK) + tintRgb[2] * tintK;
      }

      const cr = clamp255(bgRgb[0] * (1 - a) + r1 * a);
      const cg = clamp255(bgRgb[1] * (1 - a) + g1 * a);
      const cb = clamp255(bgRgb[2] * (1 - a) + b1 * a);
      baseLayerCtx.fillStyle = `rgb(${cr},${cg},${cb})`;
      baseLayerCtx.fillRect(px, py, tile, tile);

      if (hiCoords && a > 0.24) {
        hiCoords.push(px, py);
      }
    }
  }

  if (hiCoords && hiCoords.length) {
    baseLayerCtx.fillStyle = hiColor;
    for (let i = 0; i < hiCoords.length; i += 2) {
      baseLayerCtx.fillRect(hiCoords[i], hiCoords[i + 1], tile, 1);
    }
  }

  baseLayerKey = key;
  return baseLayerCanvas;
}

// Floating pixel inspiration lanterns & ambient pixel particles
const lanterns = [];
function seedLanterns() {
  lanterns.length = 0;
  const count = Math.min(6, Math.max(3, snapshot.inboxItems.length));
  for (let i = 0; i < count; i++) {
    lanterns.push({
      xRatio: 0.30 + ((i * 0.137 + 0.04) % 0.40),
      yRatio: 0.09 + ((i * 0.061) % 0.12),
      speed: 0.0026 + (i % 3) * 0.0011,
      phase: i * 1.6,
      birth: -10,
      rising: false,
    });
  }
}
seedLanterns();

function releaseIdeaLantern() {
  lanterns.push({
    xRatio: 0.46 + Math.random() * 0.08,
    yRatio: 0.46,
    targetY: 0.10 + Math.random() * 0.11,
    speed: 0.0045,
    phase: Math.random() * 6.28,
    birth: elapsedSec,
    rising: true,
  });
  if (lanterns.length > 10) lanterns.shift();
}

function rgbaStr(rgb, a) {
  return `rgba(${rgb[0]},${rgb[1]},${rgb[2]},${a})`;
}

function drawAmbientTile(layout, nx, ny, col, sizeCells = 1) {
  const cell = layout.cell;
  const tile = Math.max(2, cell - 1);
  const gx = Math.floor((nx * layout.w) / cell);
  const gy = Math.floor((ny * layout.h) / cell);
  const px = Math.floor(layout.x + gx * cell);
  const py = Math.floor(layout.y + gy * cell);
  ctx.fillStyle = col;
  for (let dy = 0; dy < sizeCells; dy++) {
    for (let dx = 0; dx < sizeCells; dx++) {
      ctx.fillRect(px + dx * cell, py + dy * cell, tile, tile);
    }
  }
}

function drawAmbientOverlay(t, dark, c, layout) {
  const sceneId = SCENES[prefs.scene] ? prefs.scene : "camp";

  // 1. Subtle shimmering water sparkles across the bottom cove / wave tank / reflection pond
  const waveCol = dark ? [154, 198, 224] : [142, 184, 210];
  const waterMinX = sceneId === "lab" ? 0.28 : 0.34;
  const waterSpan = sceneId === "lab" ? 0.45 : 0.40;
  for (let i = 0; i < 22; i++) {
    const nx = waterMinX + ((i * 0.087 + Math.sin(t * 0.4 + i) * 0.01) % waterSpan);
    const ny = 0.85 + ((i * 0.021) % 0.13);
    const pulse = 0.5 + 0.5 * Math.sin(t * 1.8 + i * 1.7);
    if (pulse > 0.35) {
      drawAmbientTile(layout, nx, ny, rgbaStr(waveCol, (dark ? 0.22 : 0.26) * pulse));
    }
  }

  // 2. Scene-specific steam & warm micro-lights
  const steamCol = dark ? [216, 224, 236] : [176, 186, 196];
  const steamOrigin = sceneId === "camp"
    ? { x: 0.215, y: 0.77, rise: 0.24 }
    : sceneId === "cafe"
    ? { x: 0.145, y: 0.68, rise: 0.17 }
    : sceneId === "lab"
    ? { x: 0.048, y: 0.67, rise: 0.21 }
    : { x: 0.172, y: 0.76, rise: 0.22 };
  for (let i = 0; i < 8; i++) {
    const cycle = (t * 0.22 + i / 8) % 1;
    const nx = steamOrigin.x + Math.sin(t * 1.1 + i * 1.3 + cycle * 4) * 0.012;
    const ny = steamOrigin.y - cycle * steamOrigin.rise;
    const alpha = Math.sin(cycle * Math.PI) * (dark ? 0.22 : 0.26);
    if (alpha > 0.03) drawAmbientTile(layout, nx, ny, rgbaStr(steamCol, alpha));
  }

  // Warm accent pulse tailored to each scene
  const pulse = 0.55 + 0.45 * Math.sin(t * 3.8);
  if (sceneId === "camp") {
    const emberCol = dark ? [252, 206, 126] : [238, 178, 108];
    drawAmbientTile(layout, 0.222, 0.875, rgbaStr(emberCol, (dark ? 0.34 : 0.24) * pulse));
    drawAmbientTile(layout, 0.230, 0.865, rgbaStr([255, 226, 162], (dark ? 0.24 : 0.18) * (1 - pulse * 0.3)));
  } else if (sceneId === "cafe") {
    const lampCol = dark ? [255, 218, 138] : [240, 198, 120];
    drawAmbientTile(layout, 0.183, 0.375, rgbaStr(lampCol, (dark ? 0.34 : 0.18) * pulse));
    if (dark) drawAmbientTile(layout, 0.89, 0.66, rgbaStr([250, 210, 134], 0.22 * pulse));
  } else if (sceneId === "lab") {
    drawAmbientTile(layout, 0.043, 0.79, rgbaStr([252, 194, 114], (dark ? 0.34 : 0.22) * pulse));
    drawAmbientTile(layout, 0.338, 0.145, rgbaStr([146, 224, 248], (dark ? 0.42 : 0.28) * (0.4 + 0.6 * Math.abs(Math.sin(t * 2.6)))));
    if (dark) drawAmbientTile(layout, 0.96, 0.68, rgbaStr([126, 216, 238], 0.26 * pulse));
  } else if (sceneId === "study") {
    const lampCol = dark ? [255, 216, 134] : [238, 196, 118];
    drawAmbientTile(layout, 0.955, 0.54, rgbaStr(lampCol, (dark ? 0.36 : 0.18) * pulse));
    if (dark) drawAmbientTile(layout, 0.16, 0.20, rgbaStr([248, 222, 142], 0.24 * pulse));
  }

  // 3. Whale playful mist droplets arcing softly above the water
  const mistCol = dark ? [174, 220, 240] : [156, 196, 220];
  const whaleSpoutX = sceneId === "lab" ? 0.625 : 0.662;
  const whaleSpoutY = sceneId === "lab" ? 0.805 : 0.785;
  for (let i = 0; i < 6; i++) {
    const p = (t * 0.55 + i * 0.17) % 1;
    const side = i % 2 === 0 ? -1 : 1;
    const nx = whaleSpoutX + side * p * 0.024;
    const ny = whaleSpoutY - Math.sin(p * Math.PI) * 0.068;
    const a = Math.sin(p * Math.PI) * (dark ? 0.34 : 0.32);
    if (a > 0.04) drawAmbientTile(layout, nx, ny, rgbaStr(mistCol, a));
  }

  // 4. Night twinkling stars/dust motes (Dark) or soft sunlit motes/leaves (Light)
  if (dark) {
    const starCount = sceneId === "camp" ? 20 : 12;
    for (let i = 0; i < starCount; i++) {
      const nx = sceneId === "camp"
        ? 0.28 + ((i * 0.193) % 0.66)
        : 0.32 + ((i * 0.163) % 0.38);
      const ny = 0.05 + ((i * 0.117) % 0.22);
      const tw = 0.25 + 0.75 * Math.abs(Math.sin(t * 1.15 + i * 2.1));
      drawAmbientTile(layout, nx, ny, rgbaStr([242, 224, 164], (sceneId === "camp" ? 0.34 : 0.22) * tw));
    }
    if (sceneId === "camp") {
      for (let i = 0; i < 8; i++) {
        const nx = 0.06 + ((i * 0.041) % 0.24) + Math.sin(t * 0.7 + i * 1.9) * 0.018;
        const ny = 0.30 + ((i * 0.073) % 0.36) + Math.cos(t * 0.9 + i * 1.4) * 0.016;
        const gl = 0.3 + 0.7 * Math.abs(Math.sin(t * 1.8 + i * 2.3));
        drawAmbientTile(layout, nx, ny, rgbaStr([248, 222, 138], 0.42 * gl));
      }
    }
  } else {
    if (sceneId === "camp") {
      const leafCol = [156, 188, 152];
      for (let i = 0; i < 6; i++) {
        const p = (t * 0.09 + i * 0.17) % 1;
        const nx = 0.06 + (i * 0.036) + Math.sin(p * 5 + i) * 0.02;
        const ny = 0.26 + p * 0.34;
        const a = Math.sin(p * Math.PI) * 0.34;
        if (a > 0.04) drawAmbientTile(layout, nx, ny, rgbaStr(leafCol, a));
      }
    }
    for (let i = 0; i < 14; i++) {
      const nx = 0.30 + ((i * 0.173 + t * 0.004) % 0.42);
      const ny = 0.06 + ((i * 0.089) % 0.18);
      const tw = 0.35 + 0.65 * Math.abs(Math.sin(t * 0.9 + i * 1.8));
      drawAmbientTile(layout, nx, ny, rgbaStr([224, 198, 146], 0.22 * tw));
    }
  }

  // 5. Floating translucent pixel inspiration lanterns in upper-center open space
  for (let i = 0; i < lanterns.length; i++) {
    const lt = lanterns[i];
    if (lt.rising) {
      lt.yRatio += (lt.targetY - lt.yRatio) * 0.03;
      if (Math.abs(lt.yRatio - lt.targetY) < 0.004) lt.rising = false;
    }
    const lx = ((lt.xRatio + t * lt.speed) % 0.42) + 0.29;
    const ly = lt.yRatio + Math.sin(t * 1.15 + lt.phase) * 0.009;
    const glow = 0.65 + 0.35 * Math.sin(t * 2.1 + lt.phase);
    const halo = rgbaStr(c.lantern, (dark ? 0.18 : 0.15) * glow);
    const core = rgbaStr(c.lantern, (dark ? 0.52 : 0.40) * glow);
    drawAmbientTile(layout, lx - 0.004, ly, halo);
    drawAmbientTile(layout, lx + 0.004, ly, halo);
    drawAmbientTile(layout, lx, ly - 0.007, halo);
    drawAmbientTile(layout, lx, ly + 0.007, halo);
    drawAmbientTile(layout, lx, ly, core);
  }
}

function drawSceneFrame(t) {
  if (!ctx) return;
  const c = getColors();
  const dark = isDarkTheme();
  const W = stageW;
  const H = stageH;

  const baked = ensureBaseLayer(W, H, dark, c);
  if (baked && ctx.drawImage) {
    ctx.drawImage(baked, 0, 0, W, H);
  } else {
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, c.paperTop);
    bg.addColorStop(0.58, c.paper);
    bg.addColorStop(1, c.paperBot);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);
    for (let i = 0; i < 80; i++) {
      drawAmbientTile(sceneRect, (i * 0.097) % 1, (i * 0.063) % 1, rgbaStr(c.waveA, 0.25));
    }
  }

  drawAmbientOverlay(t, dark, c, sceneRect);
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
  baseLayerKey = "";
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

  if (dtMs >= 50) {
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

sceneBtn.addEventListener("click", () => {
  const idx = SCENE_ORDER.indexOf(prefs.scene);
  prefs.scene = SCENE_ORDER[(idx + 1) % SCENE_ORDER.length];
  savePrefs();
  applyThemeVars();
  baseLayerKey = "";
  drawSceneFrame(elapsedSec);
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
  if (baseLayerCanvas) {
    baseLayerCanvas.width = 0;
    baseLayerCanvas.height = 0;
    baseLayerCanvas = null;
    baseLayerCtx = null;
    baseLayerKey = "";
  }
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
