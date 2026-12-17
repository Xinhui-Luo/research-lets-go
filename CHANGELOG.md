# Changelog

All notable changes to **Research, Let's Go! (科研-现在就出发)** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.9.0] - 2026-12-17

### Added
- **Stage 1R · Weekly Radar — Periodic Paper Recommendations & Academic News (`references/weekly-radar.md`, `scripts/search_papers.py`, `scripts/fetch_news.py`, `scripts/radar_brief.py`, `SKILL.md`)**:
  - Extended `scripts/search_papers.py` with `scan-venues` (per-ISSN OpenAlex scans without capping pre-scheduled future-issue articles, plus optional arXiv categories), `lookup-venue` (OpenAlex Sources ISSN lookup), exact date-window/venue-exclusion filters, and `verify` retraction/correction & DataCite/arXiv checks (pure Python 3.9+ stdlib);
  - Added `scripts/fetch_news.py` for read-only RSS/Atom and GitHub Releases collection with `N1 / N2 / N3` source-tier tagging (`N3` aggregators flagged as leads only, blocked from direct citation), URL/title deduplication, ETag/Last-Modified caching, and safe redirect guards;
  - Added `scripts/radar_brief.py` (`validate`, `build-ledger`, `check-dedup`, `render`) supporting cross-issue, optional Obsidian `Notes` (`--include-vault-notes`), and optional read-only Zotero (`--include-zotero`, `IN_ZOTERO`) deduplication (including preprint-to-published `STATUS_UPGRADE` tracking), dual-format HTML + Markdown rendering from a `_data/` JSON SSOT (preserving `USER-NOTES` blocks on re-render), and opt-in `--sync-candidates` export to Domain MOCs;
  - Added `radar.config.example.json` (excluding `radar.config.local.json` from Git, `install.py` copy mode, and `--suite-plugin-zip`), three starter presets under `extras/radar-presets/` (`ai-ml.json`, `robotics-control.json`, `biomed-life-sciences.json`), and optional scheduling templates in `extras/weekly-radar/README.md` (Mirasim, Windows Task Scheduler, macOS `launchd`, Linux `cron`).
- **Docs, Distribution Packs & Offline Regression Coverage**:
  - Wired Stage 1R into `SKILL.md` (`15` reference files; ChatGPT instructions `7,819 / 8,000` chars), updated `README.md`, `README_EN.md`, guides/adapters, and rebuilt `adapters/gpt/chatgpt-dist/` and `DEEPSEEK_SYSTEM_PROMPT.md`;
  - Added offline regression groups `16_weekly_radar_offline` and `17_weekly_radar_phase2_offline` in `tests/run_regression.py` (`18/18` passing).

## [1.8.3] - 2026-12-14

### Added
- **Unified Research Skill Suite Integration (`scripts/install.py`, `scripts/install.sh`, `scripts/build_chatgpt_pack.py`, `SKILL.md`)**:
  - Added `--with-suite` (plus `--suite-root DIR`) across `scripts/install.py` and `scripts/install.sh` to auto-discover and install/check/uninstall sibling Research Skill Suite repositories (`journal-presets`, `cite-guard`, `eq2word`, `tab2word`) alongside `research-lets-go` across all 6 supported local harnesses (preserving standalone repo modularity and zero context bloat);
  - Added `--suite-plugin-zip [PATH]` (plus `--suite-root DIR`) to `scripts/build_chatgpt_pack.py` to bundle all 5 progressive-disclosure skills into a single portable **Agent Plugins 1.0** multi-skill ZIP (`research-skill-suite-plugin.zip`) for one-click ChatGPT Plugins upload while excluding `.git`/`.venv`/`__pycache__` artifacts;
  - Added a concise optional **Research Skill Suite Handoff** rule in `SKILL.md` Section 5 (outside `SHARED-CORE`, keeping the ChatGPT 8,000-char instruction budget unchanged at `7,506 / 8,000`) connecting `export-bib` → `cite-guard` and paper writing formulas/tables → `eq2word` / `tab2word` + `journal-presets`.
- **Self-Contained Offline Regression Coverage (`tests/run_regression.py`)**:
  - Added CI-safe offline mock-suite tests covering `build_suite_plugin_zip()` (multi-skill `plugin.json` manifest, sibling skill tree filtering, `.venv`/`__pycache__` exclusion) and `install.py` / `install.sh --with-suite --suite-root` (install, idempotency, `--check-env`, `--uninstall`, and source-repo protection).

## [1.8.2] - 2026-12-14

### Added
- **First-Class OpenAI Codex Custom Subagents (`adapters/gpt/agents/rlg-*.toml`)**:
  - Added 4 native Codex TOML subagents (`rlg-attribution-auditor.toml`, `rlg-blind-peer-reviewer.toml`, `rlg-literature-critic.toml`, `rlg-baseline-hunter.toml`), locking the deep-audit and blind-review agents to `sandbox_mode = "read-only"` with `model_reasoning_effort = "high"` (and search agents to `"medium"`) while inheriting the parent session's active model (e.g., `gpt-6.3-astra`);
  - Extended `scripts/install.py` and `scripts/install.sh` (`--target codex` / `all`) to auto-link/hardlink `rlg-*.toml` into `~/.codex/agents/` (global) or `.codex/agents/` (project) across Windows, macOS, and Linux.
- **ChatGPT Plugins (Agent Plugins 1.0 ZIP) & Projects Migration (`scripts/build_chatgpt_pack.py`, `adapters/gpt/README.md`)**:
  - Migrated ChatGPT web instructions and guides from retired Custom GPTs (sunsetted 2026-12-11) to **ChatGPT Projects** (`CHATGPT_PROJECT_INSTRUCTIONS.md`, retaining `CUSTOM_GPT_INSTRUCTIONS.md` for backward compatibility) and added `--plugin-zip` to export a portable Agent Plugins 1.0 ZIP archive (`plugin.json` + `skills/research-lets-go/SKILL.md` with working `./references/` links + `agents/openai.yaml` + all 14 `references/*.md`).

### Improved
- **GPT-6.3 Astra & Modern Reasoning Model Tuning (`SKILL.md`, `references/subagent-orchestration.md`, `adapters/gpt/README.md`)**:
  - Tightened `SKILL.md` frontmatter `description` from 767 chars to 274 chars with front-loaded bilingual triggers to prevent truncation under Codex's skill-index context budget;
  - Added explicit autonomy, verification-loop completion, and user-override rules in `SKILL.md` Section 5 to prevent frontier reasoning models from stalling in unnecessary approval-pause loops while strictly preserving human sovereignty over `02_My_Ideas/Sparks/`;
  - Updated Codex multi-agent references to `spawn_agent` / `wait_agent`, documented `model_reasoning_effort` (`medium` vs `high`) & Persistent Mode ($\infty$) boundaries plus optional GPT-6.3 native audio/video research inputs, and fixed stale `13` → `14` knowledge-file count references across READMEs and guides.
- **Expanded Regression Coverage (`tests/run_regression.py`)**:
  - Added static assertions for `SKILL.md` concise description budget (`<= 350` chars), `.toml` syntax/sandbox validation & privacy scanning, Agent Plugins 1.0 ZIP manifest/link integrity, and cross-platform `install.py` / `install.sh` Codex `.codex/agents/rlg-*.toml` installation & uninstallation.

## [1.8.1] - 2026-12-11

### Improved
- **Departure Home Upgraded to 4 Switchable Day/Night Translucent Glass-Pixel Scenes (`extras/departure-home/Departure_Home.md`, `extras/departure-home/README.md`)**:
  - Upgraded the launchpad artwork from procedural shapes to **4 pixel-aligned Day/Night translucent glass-pixel panoramas** with warm, close-knit 8-animal interactions around a calm, non-distracting open center: **山海营地 (Mountain Camp)**, **海边咖啡馆 (Seaside Cafe)**, **科研实验室 (Research Lab)**, and **静谧书房 (Cozy Study)**;
  - Added a top-right **`场景 · xxx`** one-click scene switcher persisted per-vault in `localStorage`, per-scene 8-animal hover hitboxes, and tailored subtle ambient pixel micro-animations (campfire/coffee/flask/tea steam, warm lamps/embers, hovering mini-drone LED, whale mist droplets, stars/fireflies/leaves, and floating inspiration lanterns);
  - Embedded all 8 `240×135` WebP sprites inline (~78 KB total, lazy-decoded on demand, zero external image dependencies, 100% offline single-file) with a pre-baked offscreen glass-pixel mosaic cache for ultra-low CPU usage while preserving Light/Dark auto-sync, 3 palette washes (`浅彩粉` / `山海青` / `暖墨纸`), and `细格` / `疏格` grid density toggle.
- **Regression Coverage (`tests/run_regression.py`)**:
  - Extended Group 15 (`15_optional_departure_home`) to verify 4-scene cycling (`山海营地 → 海边咖啡馆 → 科研实验室 → 静谧书房 → 山海营地`) alongside all existing launchpad & `--with-extras` checks.

## [1.8.0] - 2026-12-10

### Added
- **Optional Translucent Glass-Pixel Launchpad (`extras/departure-home/Departure_Home.md`, `extras/departure-home/README.md`)**:
  - Added a single-file Obsidian DataviewJS launchpad rendering a serene, breathable **translucent glass-pixel panoramic camp-to-cove scene** featuring all 8 companion animals (**悠悠懒 / 呆呆鸟 / 闪闪豹 / 敦敦熊 / 忽忽狐 / 颠颠兔 / 喔喔鹅 / 懵懵鲸**) mapped 1-to-1 to the 8 `research-lets-go` collaboration roles (zero real names), with Light & Dark dual-mode harmony, 3 switchable palettes (`浅彩粉` / `山海青` / `暖墨纸`), `细格` / `疏格` pixel-grid toggle, and zero-idle-wakeup animation pause;
  - Built-in minimalist **「随手记一句小灵感」** quick-capture card writing strictly YAML-valid Inbox notes to `02_My_Ideas/Inbox/` (with non-overwrite collision numbering, optional `+ 关联论文/想法` `inspired_by` linking, `长文写作 ↗`, slide-over recent Inbox drawer, and floating pixel inspiration lanterns) plus a single-row live vault dock (`Paper_Dashboard.base`, auto-detected `Paper_Console.md`, `Ideas_Dashboard.base`, `WorkLog_Dashboard.base`, `Research_Memory.md`, `Welcome_Home.md`);
  - Automatically hides note inline title, YAML properties box, and `.view-header` breadcrumb bar in Reading View & Live Preview (leaving raw Source Mode untouched for editing), smoothly transitions Live Preview → Reading View, auto-pins the launchpad tab once per leaf (`📌 已固定` toggle synced with native Obsidian pin state), defeats Obsidian global `app.css` button overrides cleanly, and refreshes live counts/greetings when returning to the pinned tab via `active-leaf-change` with deterministic teardown through `dv.component.register`.
- **One-Command Extras & Dataview Auto-Installer (`scripts/init_obsidian_vault.py --with-extras`)**:
  - Added `--with-extras` (plus granular `--with-departure-home`, `--with-paper-console`, and `--no-dataview`) so users initializing a vault can install `Departure_Home.md` and `Paper_Console.md` (with automatic custom-folder constant patching), download and register the official Obsidian **Dataview** plugin (`main.js`, `manifest.json`, `styles.css` from `blacksmithgu/obsidian-dataview` GitHub Releases, merging `community-plugins.json` and `enableDataviewJs: true` non-destructively with graceful offline fallback), and seed a fresh vault's `.obsidian/workspace.json` with `Departure_Home.md` pre-pinned in Reading View (never touching existing workspaces);
  - Preserved 100% zero-plugin offline default behavior when `--with-extras` is not passed.
- **Expanded Offline Regression Suite (`tests/run_regression.py`)**:
  - Added Group 15 (`15_optional_departure_home`) verifying `Departure_Home.md` JS syntax, headless Node DOM+Canvas rendering of all 8 animals, auto-pin/auto-preview, palette/grid/pause/pin controls, Inbox quick-capture & blank long-write YAML cleanliness via `vault-status`, pinned-tab refocus refresh, deterministic `dv.component.register` cleanup, AND `init_obsidian_vault.py --with-extras` (custom-folder patching, non-destructive Dataview plugin merge, and fresh vs existing `workspace.json` preservation).

## [1.7.1] - 2026-12-08

### Added
- **Optional Customizable DataviewJS Paper Console (`extras/paper-console/Paper_Console.md`, `extras/paper-console/README.md`)** (contributed by `@drhhhao` in #3, enhanced with visual customization):
  - Added opt-in dual-pane interactive Obsidian paper console under `extras/paper-console/` (zero impact on the default zero-plugin workflow; users opt in by copying `Paper_Console.md` into `00_Dashboard/` with Obsidian Dataview JS queries enabled);
  - Auto-adapts to both the standard flat `01_AI_Papers/Notes/<Stem>/` layout (3 role slots: Brief / Deep Notes / Advisor Q&A) and optional dual-dimension layouts (5 role slots including Fulltext / Translation), with dynamic faceted tabs, 4-layer progressive chunk rendering, and 12-item LRU rendered-DOM cache;
  - Added an in-page visual **`自定义` (Customize)** settings drawer (persisted per-vault in `localStorage`) supporting layout mode (`auto` / `flat` / `dual`), 3-slot vs 5-slot switcher, domain-tree vs flat list navigation, max console width, sidebar width slider + draggable split-pane divider (double-click to reset), density (`comfortable` / `compact`), reader font size, default role/sort, 10 visibility toggles, live custom folder re-indexing without reload, and one-click reset;
  - Hardened search highlighting (`highlightText`) to match against raw text before HTML-escaping so titles containing `&`, `<`, or `>` never trigger false entity matches or break markup.
- **Expanded Offline Regression Suite (`tests/run_regression.py`)**:
  - Added Group 14 (`14_optional_paper_console`) with an end-to-end Node.js DOM harness covering flat auto-detection, entity-safe search highlighting, Customize Drawer live controls, `localStorage` reload persistence, live custom-folder re-indexing, one-click reset, `ResizeObserver` cleanup, `vault-status` health lint, and native `Paper_Dashboard.base` column assertions; plus a Group 12 check for `_import_pymupdf()`.

### Improved
- **Zero-Plugin Native `Paper_Dashboard.base` & Vault Guide Upgrades (`scripts/init_obsidian_vault.py`)**:
  - Enriched View 1 (`All Papers (Brief & Citations)`) with `title` and `zotero_key`, and enriched View 2 (`Deep Notes & Peer Review`) with `title`, `reading_priority`, `pdf_file`, `zotero_key`, `zotero_uri`, and `date_read` while preserving the default four-view order (`All Papers` first);
  - Added concise optional pointers to `extras/paper-console/Paper_Console.md` in `00_Dashboard/Welcome_Home.md` and `01_AI_Papers/README_论文阅读库指南.md` without introducing broken wikilinks in default vaults.
- **Documentation Parity (`README.md`, `README_EN.md`, `CONTRIBUTING.md`)**:
  - Documented the optional Paper Console in both Chinese and English READMEs and clarified contribution boundaries for optional `extras/` adapters in `CONTRIBUTING.md`.

### Fixed
- **PyMuPDF Priority-Import Deprecation Warning (`scripts/extract_pdf.py`, `scripts/install.py`)**:
  - Added `_import_pymupdf()` preferring `import pymupdf` over legacy `import fitz` across all 4 call sites (including `get_pdf_page_count` and installer backend probing), eliminating PyMuPDF 1.24+ deprecation warnings while keeping legacy compatibility.

## [1.7.0] - 2026-12-07

### Added
- **Optional Read-Only Zotero SSOT Identity Bridge (`scripts/zotero_bridge.py`, `references/zotero-workflow.md`)** (contributed by `@drhhhao` in #1):
  - Added zero-dependency Python 3.9+ stdlib script `scripts/zotero_bridge.py` opening local `zotero.sqlite` strictly read-only (`?mode=ro` + `PRAGMA query_only = ON`) with automatic temporary snapshot fallback whenever the desktop Zotero app holds a write lock (never writes to `zotero.sqlite` or `storage/` PDFs);
  - Scopes all queries to the user's personal Zotero library (`libraries.type = 'user'` / `libraryID = 1`) to avoid Group Library / Feed collisions, and provides `check`, `fetch` (`--key` / `--doi` / `--title`, rejecting attachment keys with parent-item hints), `list` (with SQL-level `--collection` pre-filtering and `--limit`), `generate-sync-js` (generates Zotero official **Tools → Developer → Run JavaScript** async sync script), and `verify-collection` (`verified` vs `ZOTERO_CLASSIFICATION_PENDING`);
  - Integrated optional `zotero_key`, `pdf_key`, `zotero_pdf_uri`, `zotero_collection`, and `zotero_sync_status` into `scripts/save_to_obsidian.py`: vault-wide deduplication reusing the canonical flat `Notes/<Stem>/` folder per `zotero_key` with lossless `pdf_key` carry-forward, `-zotero-<KEY>` collision disambiguation, `query-papers --zotero-key`, `export-bib` Zotero-key deduplication, and `vault-status` duplicate `zotero_key` detection (`duplicate_zotero_key_count`);
  - Added optional `zotero` block in `obsidian.config.example.json`, mounted `references/zotero-workflow.md` on-demand in `SKILL.md` outside `SHARED-CORE` (preserving default flat `Notes/<Stem>/`, `Paper_Dashboard.base`, Domain MOC structure, and ChatGPT 8,000-char budget at `7,329 / 8,000`), and added Group 13 offline regression tests (`14/14` passing across Linux / macOS / Windows).

## [1.6.3] - 2026-12-07

### Fixed
- **Obsidian persistence, YAML escaping, linter & vault-status hardening (`scripts/save_to_obsidian.py`)**:
  - Persist CLI `--doi` and `--arxiv-id` flags into frontmatter `scalar_updates` whenever a draft's `doi` / `arxiv_id` field is empty (with format validation and non-clobbering sibling sync);
  - Escape backslashes before double quotes in `_yaml_quote` across all generated YAML double-quoted strings so LaTeX titles (e.g. `$\alpha$-Control`) always serialize to valid YAML;
  - Hardened `vault-status`: exempted paper sibling navigation links (`[[<Stem>_Notes|...]]` / `[[<Stem>_AdvisorQA|...]]`) on single-doc saves, indexed vault attachments (`.png/.jpg/.jpeg/.svg/.webp/.gif/.pdf/.csv/.bib`) and exempted image/PDF embeds (`![[...]]`), switched template exclusion to `Path.is_relative_to`, and restricted `mtime` fallback strictly to missing `date` / `date_read` fields;
  - Refined style linter: added boundary regexes for `'全挂'` (exempting `安全挂载`/`完全挂起`) and `'作死'` (exempting `操作死区`/`工作死区`), and tightened `QUOTED_OR_CODE_SPAN_RE` so English apostrophes (`author's ... model's`) never mask prose between them;
  - Added path-traversal guard (`is_relative_to(vault_root)`) in `resolve_qa_note_path`; trimmed trailing dots/spaces after `[:max_len]` slicing and guarded Windows reserved device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1-9`, `LPT1-9`) in `sanitize_slug` / `sanitize_human_filename`; handled inline lists (`seen_in: ["[[PaperA]]"]`) in `_append_seen_in_frontmatter` without duplicating keys; upgraded `export-bib` citekey collision suffixes past `z` to bijective base-26 (`aa`, `ab`, ...).
- **Search & PDF extractor CLI robustness (`scripts/search_papers.py`, `scripts/extract_pdf.py`)**:
  - Auto-created missing parent directories for all `--out` writes in both scripts;
  - Combined `--query` and `--blocks` when both are provided instead of silently dropping `--query`; forwarded `oa_core_filters` on `baseline-hunt` `type:dataset` queries; forwarded `args.mailto` in `cmd_verify`; accepted `locate --out` `"matches"` payloads in `cmd_dedup`; replaced hardcoded `2026` with `dt.date.today().year` and supported `--to-year` without `--from-year` in WOS/CNKI exports;
  - Added `get_pdf_page_count` (`fitz` / `pdfinfo` / `pypdf`) for `extract_pdf.py render` so scanned image-only PDFs render without full text extraction, and anchored `CONCLUSION_HEADING_RE` at end-of-line to prevent body-sentence false matches.
- **Cross-platform installer reliability (`scripts/install.py`, `scripts/install.ps1`, `scripts/install.sh`)**:
  - Checked `os.path.isjunction` / `IO_REPARSE_TAG_MOUNT_POINT` (`0xA0000003`) in `is_windows_junction` so OneDrive cloud placeholders are never treated as junctions; stopped passing `--user` to `pip` inside virtualenvs; included `pdfplumber` in `recommended_backend`;
  - Updated `install.ps1` to prefer active virtualenv/Conda `python` over `py -3` and skip 0-byte `WindowsApps\python.exe` stubs; added `claude` and `gpt` target aliases plus missing-value guards under `set -u` in `install.sh`.
- **Docs, adapters, GitHub templates & CI parity**:
  - Synced `README_EN.md`, `README.md`, `SKILL.md` (required `--title`/`--name` flags + Windows temp-dir note), `adapters/*/README.md` (cross-platform `install.py`/`install.ps1` + Claude Code `extract_pdf.py` allowlist), `docs/USER_GUIDE.md`, `docs/OBSIDIAN_SETUP.md`, `scripts/init_obsidian_vault.py`, `references/obsidian-format.md`, `references/cross-paper-ideation.md`, `scripts/build_chatgpt_pack.py`, and `.github/` templates;
  - Added `tests/test_regression.py` (`unittest` discovery wrapper) and expanded `.github/workflows/ci.yml` to `ubuntu-latest` + `macos-latest` + `windows-latest` across Python `3.9` and `3.12` with Windows PowerShell syntax validation.

## [1.6.2] - 2026-12-07

### Fixed
- **Domain MOC table `\|` escaping & verdict preservation (`scripts/save_to_obsidian.py`)**: Escaped wikilink pipes as `[[Stem_Role\|Label]]` in Domain MOC Markdown tables and switched row parsing to wikilink-aware `_split_markdown_table_row`, preventing `_AdvisorQA` saves from corrupting `reviewer_decision` into `'精读]]'` while also preserving existing custom `--moc-summary` values.
- **Empty YAML scalars & UTF-8 BOM (`scripts/save_to_obsidian.py`)**: Fixed `parse_frontmatter_strict` to treat bare `key:` fields written by Obsidian Properties UI as empty scalars (`None`) rather than `[]` unless followed by `- ` list items, and switched draft/vault reads to `utf-8-sig`.
- **Two-column PDF reading order & Appendix preservation (`scripts/extract_pdf.py`)**: Removed PyMuPDF `sort=True` so two-column academic PDFs preserve natural column order; expanded `REF_HEADING_RE` (IEEE Roman numerals `VII. REFERENCES` & spaced `R EFERENCES`) and `APPENDIX_HEADING_RE` (punctuation like `&`/`()`/`Appendix:` and NeurIPS/ICML lettered `A. ...` headings while filtering citation lines); lowered `min_ref_page` so long-appendix NeurIPS/ICLR papers strip References cleanly.
- **OpenAlex field-scoped search isolation (`scripts/search_papers.py`)**: Automatically omit global full-text `search=` whenever `extra_filters` already specifies a scoped search filter (`title.search:` / `title_and_abstract.search:`), restoring true v1.6 title/abstract isolation.
- **Read-only regression integrity & coverage (`tests/run_regression.py`)**: Switched `test_00_static_integrity` from `py_compile.compile()` to in-memory `compile()` for read-only environments and added regression checks for all 5 P0 fixes.

## [1.6.1] - 2026-12-06

### Added
- **Cross-Platform Installer (`scripts/install.py` + `scripts/install.ps1`)**:
  - Full Windows, macOS, and Linux support across all 6 local harnesses (`deepseek-harness`, `kimi`, `zcode`, `antigravity`, `claude-code`, `codex`) with zero external dependencies;
  - On Windows, automatically creates admin-free NTFS Directory Junctions (`mklink /J`) for skill directories and NTFS hard links (with clean copy fallback across drives) for `rlg-*.md` subagent files—no Administrator privileges or Developer Mode required;
  - Supports `--check-env`, `--uninstall` (with hard source-repo protection), `--mode copy`, `--force`, and optional `--with-pdf-tools` (installs lightweight ~15MB `pymupdf` instead of heavyweight LibreOffice).
- **Lightweight Token-Saving PDF Preprocessor (`scripts/extract_pdf.py`)**:
  - Auto-selects `pymupdf (fitz)` → Poppler `pdftotext`/`pdftoppm` → `pypdf` → `pdfplumber` to extract clean `[p.X]` page-anchored text;
  - Provides `outline` (headings + Fig/Tab captions skeleton), `brief` (pages 1–2 + Conclusion + captions, saving ~65%–85% tokens), `text --strip-references` (drops References while resuming and preserving `Appendix A/B` parameter tables), and `render --pages` (selective figure-page PNG export capped to prevent visual-token bloat).
- **Standalone Cross-Platform Regression Runner (`tests/run_regression.py`) & Dual-OS CI (`.github/workflows/ci.yml`)**:
  - Extracted all offline tests into 13 self-contained groups runnable locally via `python tests/run_regression.py [--list | --group ... | --filter ...]`;
  - Upgraded GitHub Actions CI to a lean `ubuntu-latest` + `windows-latest` matrix and added UTF-8 stdio reconfiguration across all CLI scripts for crash-free Windows console output.

## [1.6.0] - 2026-12-04

### Added
- **Known-Item Fast Lookup (`search_papers.py locate`)**: Added a dedicated 1-step `locate` subcommand (`--query`/`--title`, `--author`, `--year`, `--venue`) for finding a specific paper by partial/fuzzy title, method acronym, or author+year—combining title-field locked queries (OpenAlex `title.search`, Crossref `query.title`, arXiv `ti:`), automatic `±1` year preprint-to-journal tolerance, abstract-acronym rescue, and contiguous title-initials acronym matching (`acronym_matches_title`, e.g. `MADHP` -> *Morphology-aware decoupled hierarchical planning*) with `HIGH/MEDIUM/LOW` confidence labels.
- **Negative Cross-Domain Exclusion (`--exclude` / `--zh-exclude`)**: Added `--exclude` across `search`, `probe`, `snowball`, `dedup`, `baseline-hunt`, and `export-queries` (pushing `NOT (...)` / `ANDNOT (...)` into OpenAlex, arXiv, WOS, Scopus, IEEE, and CNKI queries plus deterministic post-fetch filtering).

### Improved
- **Search Precision & Anti-Noise Gating (`scripts/search_papers.py`, `references/literature-search.md`, `SKILL.md`)**:
  - Tightened OpenAlex `search` from noisy full-text body/reference matching (`?search=`) to per-block `title_and_abstract.search` intersections by default (opt-in `--fulltext` preserved);
  - Added deterministic post-dedup `block_coverage` and `title_hit_ratio` gating (`--strict-blocks`, `--no-relevance-filter`) to eliminate Crossref/Semantic Scholar single-generic-word bag-of-words false positives, and weighted `rank_records` toward full concept-block & title coverage.

## [1.5.2] - 2026-12-03

### Added
- **First-Class Kimi Code (`kimi` / `kimi-code`) & ZCode (`Z.ai` / GLM) Native Adapters (`adapters/kimi/`, `adapters/zcode/`, `scripts/install.sh`)**:
  - Added `--target kimi` (aliases `kimi-code`, `kimi-cli`) in `scripts/install.sh` to symlink `SKILL.md` into `~/.kimi/skills/` and `~/.kimi-code/skills/` (or project `.kimi*`), plus 4 permission-locked (`disallowedTools: [Write, Edit]`) custom `rlg-*` subagents into `agents/`;
  - Added `--target zcode` (aliases `glm`, `zai`) in `scripts/install.sh` to symlink `SKILL.md` into `~/.zcode/skills/` (or project `.zcode/skills/`) and register 4 `rlg-*` specialist subagents into `~/.zcode/agents/` (**Settings → Subagents**), and included both targets in `--target all`;
  - Expanded `references/deepseek-domestic-tuning.md`, `references/subagent-orchestration.md`, and `DEEPSEEK_SYSTEM_PROMPT.md` with Kimi long-context blind-review calibration (preventing overly diplomatic reviews on 40-page PDFs) and GLM prose-paragraph anti-fragmentation rules (preventing bullet-only `_Brief` overviews).

## [1.5.1] - 2026-12-02

### Added
- **First-Class DeepSeek Harness (`dsh`) & Domestic Reasoning Model Adapter (`adapters/deepseek-harness/`, `references/deepseek-domestic-tuning.md`)**:
  - Added `--target deepseek-harness` (aliases `dsh`, `deepseek`, and included in `--target all`) in `scripts/install.sh` to symlink skills directly into `~/.dsh/skills/` and `<project>/.dsh/skills/`;
  - Added official-schema Cordis profile patch example (`adapters/deepseek-harness/cordis.patch.example.yml`) mounting `@deepseek-ai/dsh-skill-filesystem`, `@deepseek-ai/dsh-subagent`, `@deepseek-ai/dsh-subagent-spawn-in-process`, `@deepseek-ai/dsh-tool-subagent` (`toolName: subagent`, `enableRunInBackground: true`), and `@deepseek-ai/dsh-tool-subagent-control`;
  - Integrated `dsh` native `subagent` tool delegation (`description`, `prompt`, `run_in_background: true`) into `SKILL.md` and `references/subagent-orchestration.md`;
  - Added `references/deepseek-domestic-tuning.md` and SSOT-verified `adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md` (via `build_chatgpt_pack.py`) calibrating DeepSeek-V3/V4/R1, Kimi, Qwen, and GLM against `<think>` CoT body shrinkage, Chinese grant-proposal clichés, and long JSON tool-call escaping truncation (via single-quoted Heredoc writes).

## [1.5.0] - 2026-12-02

### Added
- **Candidate Auto-Clearance & Canonical Reading Lifecycle (`scripts/save_to_obsidian.py`)**:
  - `update_domain_moc` now automatically removes matching pending rows (matched by DOI, arXiv ID, or normalized title) from `Domains/<Domain>.md`'s candidate queue upon saving a read paper (`cleared_candidates`), renumbering remaining `#1..#n` entries cleanly;
  - Standardized paper lifecycle `status` (`skimmed` default on `_Brief` -> auto-upgraded to `deep-read` upon saving full/partial `_Notes` and synced across sibling files & Domain MOC, with sticky `cited` / `dropped` states and `--status` CLI override).
- **Source-PDF / Zotero Linkage & Vault-Wide `export-bib` (`scripts/save_to_obsidian.py`)**:
  - Added optional `pdf_file` & `zotero_uri` YAML fields (`--pdf-file`, `--zotero-uri` on `save-doc` / `save-bundle`, surfaced in `Paper_Dashboard.base`);
  - Added `export-bib` subcommand (`--domain`, `--priority`, `--status`, `--stems`, `--out references.bib`) to extract, deduplicate by paper identity, and auto-disambiguate colliding BibTeX citekeys across the vault.
- **Cross-Vault Paper Filtering (`query-papers`)**: Added `save_to_obsidian.py query-papers` supporting `--priority`, `--missing-role` (e.g. `--priority A --missing-role notes` to schedule deep-reading queues), `--has-role`, `--status`, `--domain`, `--input-scope`, and `--keyword`.
- **One-Command Vault Binding (`--save-config`) & 3-Step Cold-Start Onboarding (`scripts/init_obsidian_vault.py`, `SKILL.md`, `references/daily-log-and-vault.md`)**:
  - Added `--save-config` to `init_obsidian_vault.py` to initialize the vault and write git-ignored `obsidian.config.local.json` in a single command;
  - Added progressive 3-step cold-start onboarding (Memory Card -> First `_Brief` -> 3 focused next choices) when `Research_Memory.md` is inactive or on first contact.
- **5-Minute Group-Meeting Slide Skeleton in `_AdvisorQA.md` (`references/advisor-qa-playbook.md`, `references/obsidian-format.md`)**: Added a compact 4-slide presentation outline (`Background & Pain Point -> Mechanism & Assumptions -> Key Results & Attribution -> Limitations & Takeaway`) at the top of `_AdvisorQA.md`.

## [1.4.0] - 2026-12-02

### Added
- **Zero-to-One Baseline De-escalation, Foundational Data Hunting & L0 Simulation Specs (`references/baseline-deconstruction.md`)**:
  - Added dedicated workflow (`🦊 老狐狸` + `🦸 superhero` + `👨‍🍳 掌勺大厨`) for new topics where a frontier SOTA paper is rejected by an advisor as *"too complex—start with the most foundational data and bottom-layer simulation"*;
  - Explicit **Foundational Data Paradigm Taxonomy (`Type-A / Type-B / Type-C`)** preventing students in physics/control/robotics (`Type-B`) from chasing non-existent `.csv` datasets while guiding ML/signal researchers to canonical public toy datasets (`Type-A`) or analytical synthetic ground-truth generators (`Type-C`);
  - Added `baseline-hunt` subcommand in `scripts/search_papers.py` (tracing up to 100 backward references sorted by citations, querying OpenAlex `type:dataset` & benchmark/testbed works, extracting verified public dataset/code URL hints, and diagnosing `Type-A/B/C` data paradigms);
  - Extended `save_to_obsidian.py save-idea --kind baseline-spec` (`--data-paradigm`), `validate --role baseline-spec`, pre-write `baseline-spec` slot-contract validation, `Baseline_Spec_Template.md` in `99_Templates/`, and `L0 Baseline Specs` 4th view in `00_Dashboard/Ideas_Dashboard.base`.
- **Adaptive Native Parallel Subagent Orchestration (`references/subagent-orchestration.md`, `agents/openai.yaml`, `adapters/claude-code/agents/`)**:
  - Upgraded heavy workflows (Stage 1 literature scouting, zero-to-one baseline deconstruction, Stage 2B/2C deep reading with context-isolated blind peer review, and Stage 4 cross-paper gap synthesis) to spawn **2–3 real concurrent read-only subagents** across OpenAI Codex (`spawn_agent`), Claude Code (`Task` + `rlg-*` subagents auto-linked via `install.sh`), and Antigravity (`invoke_subagent`);
  - Preserved fast `0-subagent` single-thread execution for lightweight requests (single-point Q&A, `_Brief.md`, 1-question sparring, daily logs) to save tokens, enforced a **Single-Writer Coordinator** rule for Obsidian writes, and added official OpenAI Codex `agents/openai.yaml` metadata.

### Fixed
- **Full-Bibliography Backward Citation Sorting (`scripts/search_papers.py`)**: `snowball --direction backward` now batch-queries up to 100 `referenced_works` in chunks of 50 sorted by `cited_by_count:desc` before applying `--per-seed`, ensuring classic foundational roots near the end of a paper's reference list are never truncated prematurely.

## [1.3.0] - 2026-12-01

### Added
- **Cross-Disciplinary Terminology Bridge & Obsidian Hover-Dictionary (`references/cross-disciplinary-bridge.md`)**:
  - Added `prior_background` & `target_field` support in `00_Dashboard/Research_Memory.md` and `save_to_obsidian.py memory` to automatically activate source-to-target domain analogies when students switch fields between undergrad and grad school;
  - 3-part jargon breaker (`🐰 纯良小白兔` bottleneck spotting + `🦊 小狐狸` 5-second black-box I/O & prior-major structural analogy with explicit breakdown boundaries + `🐋 鲸鱼` cross-disciplinary *False Friends* alerts), plus a 20-minute minimal prerequisite block in `_Brief.md` and inline nonce-symbol tables in `_Notes.md`;
  - Upgraded `save_to_obsidian.py save-concept` (`--slug`, `--aliases`, `--prior-background`, idempotent `seen_in` frontmatter updates, human-note preservation) + `Concept_Card_Template.md` + `Concept Hover-Dictionary` 4th view in `Paper_Dashboard.base` + alias-aware & table-escaped (`\|`) `vault-status` wikilink resolution.

### Changed
- **Scholarly Prose & Cross-Model Consistency Gate (`references/humanizer-style.md`, `references/reading-workflow.md`, `scripts/save_to_obsidian.py`)**:
  - Elevated the default writing style across all research notes, concept cards, advisor Q&A, and workspace guides to calm, restrained, formal academic prose;
  - Added URIAL-style contrastive calibration pairs & golden few-shot exemplars to anchor sentence density across Claude, GPT/Codex, Gemini, and open-weights models;
  - Added a deterministic pre-write **Style & Slot-Contract Linter** in `save_to_obsidian.py` (blocking AI marketing clichés, casual slang, decorative heading emojis, and shrunken/incomplete outputs with accurate `style/structure` error reasons, dedicated `partial` input-scope thresholds, `CRITICAL|MAJOR|MINOR` review support, and exemptions for blockquotes `>`, quoted original titles/excerpts, and `<!-- USER-NOTES-START -->` human scratchpads; override via `--no-style-lint`).
- **Streamlined Domain-First Architecture (Removed College Classification)**: Removed the `references/disciplines/` college-classification module and `school` dashboard/template fields, organizing all literature cleanly by Domain MOCs and reducing the ChatGPT Knowledge bundle from `19/20` to `10/20` files.
- **Expanded `SKILL.md` Routing & Trigger Keywords**: Added lightweight Single-Point Q&A routing (direct grounded answers without full templates or forced disk writes) and enriched frontmatter trigger keywords for Research Memory, daily logs, weekly reviews, and cross-disciplinary terminology bridging.
- **Refined Homepage Positioning (`README.md`, `README_EN.md`)**: Highlighted the **AI Paper Reading × Obsidian Vault Co-Management Methodology**, expanded the real-world research motivation behind uniting analytical reading with local `.md` vault governance, and streamlined the naming origin note.

### Fixed
- **Bundle Cross-Paper Identity Check & OpenAlex `10.48550/arXiv.*` Normalization (`scripts/save_to_obsidian.py`)**: `save-bundle` now verifies pairwise `identities_match` across `_Brief`, `_Notes`, and `_AdvisorQA` before writing any file, and `normalize_arxiv` / `identities_match` recognize OpenAlex's `10.48550/arXiv.xxxx.xxxxx` DOI format as equivalent to `arXiv:xxxx.xxxxx`.

## [1.2.0] - 2026-12-01

### Added
- **End-to-End Early-Stage Research Crew + Obsidian Daily Steward**: Connected **Stage 1 Four-Step Literature Discovery → Stage 2 On-Demand Brief/Deep Notes → Stage 3 Advisor Q&A Sparring → Stage 4 Cross-Paper Gap Synthesis & MVP Proposals**, paired with effortless daily research logging and weekly vault reviews.
- **4-Step Scholarly Discovery, Probing & Snowballing Engine (`scripts/search_papers.py`, `references/literature-search.md`)**:
  - Pure Python stdlib CLI across **OpenAlex, arXiv, Crossref, and Semantic Scholar (`s2`)**;
  - `probe` anchors fuzzy topics to canonical English academic keywords, OpenAlex topics, venues & seed papers while stripping partition meta-words (`顶刊`/`Q1`/`中科院一区`);
  - `search --blocks` compiles native per-engine Boolean concept blocks (fixing arXiv's default OR-trap) and distinguishes **Mode 1A (Topic Onboarding)** from **Mode 1B (Prior-Art & Threat Check)**;
  - `snowball` chases 1-hop backward references & forward citations with multi-seed overlap ranking (`seed_overlap`);
  - `export-queries` outputs paste-ready Boolean search strings for **Web of Science, Scopus, IEEE Xplore, and CNKI (中国知网专业检索)**.
- **Obsidian "Q1-Bound" Research Hub & Daily Steward (`references/daily-log-and-vault.md`, `scripts/init_obsidian_vault.py`, `scripts/save_to_obsidian.py`)**:
  - Enriched `00_Dashboard/Welcome_Home.md` onboarding cockpit plus dedicated per-library `README_*` guides (`01_AI_Papers/`, `02_My_Ideas/`, `03_Daily_Logs/`, `99_Templates/`) explaining folder roles, workflows, dashboards, and templates;
  - `00_Dashboard/Research_Memory.md` + `memory` subcommand (`show`/`update`) for persistent research focus, hardware constraints, and ruled-out dead ends (automatically triggering conditional A/B/C ratings);
  - `03_Daily_Logs/YYYY-MM-DD 主题.md` + `WorkLog_Dashboard.base` + `save-daily` subcommand for session-to-log archival answering 3 core questions with strict status/evidence verbs;
  - Two-tier `02_My_Ideas/` evolution from zero-friction `Inbox` thoughts to `Sparks` with prior-art tables and `E0` order-of-magnitude checks;
  - `vault-status` (read-only 7-day inventory, >14d stale seed reminder, and broken-wikilink / YAML lint) + `save-weekly` (`03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md`, saved to vault with mandatory chat summary announcement).
- **Domain MOC Candidate Queue & Domain Inventory (`save-candidates`, `list-domain`)**: Appends verified candidates into `01_AI_Papers/Domains/<Domain>.md` with fail-fast anti-hallucination gates and inventories read papers for Stage 4 synthesis (`references/cross-paper-ideation.md`).
- **ChatGPT Pack Capacity Guard (`scripts/build_chatgpt_pack.py`)**: Enforces both the 8,000-character instruction limit and the 20-file Custom GPT knowledge limit (18 knowledge files synced verbatim from `SKILL.md` SSOT).
- **Offline CI Regression Coverage (`.github/workflows/ci.yml`)**: Full deterministic offline test suite covering `search_papers.py` (query compiler, 3-tier dedup, corroboration filter, WOS/CNKI export) and `save_to_obsidian.py` (`save-candidates`, `list-domain`, `memory`, `save-daily`, `save-weekly`, `vault-status` broken-link lint).

## [1.1.0] - 2026-11-30

### Fixed
- **Obsidian Same-Stem Collision & Human-Notes Isolation (`scripts/save_to_obsidian.py`)**: Papers are now uniquely identified by normalized `doi`, `arxiv_id` (version-agnostic `v1`/`v2` matching), and normalized title. Different papers sharing the same `<Stem>` are automatically disambiguated into separate directories with rewritten internal wikilinks—never overwriting another paper's body and never mixing `<!-- USER-NOTES-START -->` human notes.
- **Strict Pre-Write YAML Validation (`scripts/save_to_obsidian.py`)**: Replaced permissive warning-only frontmatter parsing with a strict zero-dependency YAML syntax & schema validator that fails fast before creating directories or writing any file (blocking unclosed quotes, tab indentation, unquoted `: ` in scalars, duplicate keys, wrong types, invalid dates, and malformed `doi`/`arxiv_id`).

### Changed
- **Demand-Driven Output Modes**: Delivers single-focus **Brief** (`_Brief.md`), **Deep Notes** (`_Notes.md`), or **Advisor Q&A** (`_AdvisorQA.md`) on demand via new `save-doc` subcommand and incremental Domain MOC updates; reserves the full 3-file bundle (`save-bundle`) for explicit full deep-reading requests, defaulting to Brief when unspecified.
- **Abstract-Only Guardrail**: Enforces `input_scope: "abstract-only"` in both instructions and code—clearly separating author claims from a full-text verification checklist while deferring peer-review verdicts/ratings (`reviewer_decision: "Deferred (Abstract-Only)"` or `""`).
- **Local & ChatGPT Single Source of Truth**: Refactored `SKILL.md` with `<!-- SHARED-CORE-START/END -->` markers and updated `scripts/build_chatgpt_pack.py` (with `--check`) to derive `CUSTOM_GPT_INSTRUCTIONS.md` verbatim from `SKILL.md`, eliminating local-vs-ChatGPT drift.
- **Elevated Core Backbone**: Centered all reading modes around **Contribution → Method → Evidence** attribution tracing.

### Added
- `save-doc` and `validate` subcommands in `scripts/save_to_obsidian.py`, plus `--doi` / `--arxiv-id` flags.
- `--check` parity verification mode in `scripts/build_chatgpt_pack.py` and expanded regression tests in `.github/workflows/ci.yml`.

## [1.0.0] - 2026-11-30

### Added
- **Core Skill (`SKILL.md`)**: Portable `agentskills.io`-compliant academic paper reading mentor for Antigravity, Claude Code, Codex CLI, and ChatGPT.
- **8-Persona Dynamic Crew (`references/agents-roster.md`)**: Pure emoji nicknames (`🦊 老狐狸`, `👨‍🍳 掌勺大厨`, `🦸 superhero`, `⚔️ 大将军`, `🦊 小狐狸`, `🎭 显眼包`, `🐋 鲸鱼`, `🐰 纯良小白兔`) with stage-based 2–3 agent routing.
- **Supervisor Mindset (`references/supervisor-mindset.md`)**: PI framing verdicts, L0–L4 evidence hierarchy, attribution discipline, `CRITICAL/MAJOR/MINOR` peer review with data-refuted guardrails, 5-axis + 4-probe + F1–F10 fatal-flaw idea screening, 9-class concern taxonomy, 4 empirical advisor mindsets, and silent self-adversarial review.
- **Anti-AI-Fluff Style (`references/humanizer-style.md`)**: 24-pattern AI-tone filter keeping headings clean while preserving role-specific emoji prefixes.
- **Three-File Obsidian Output**: `_Brief.md` (1-min overview, supervisor verdict, conditional A/B/C rating when user states research field, verified BibTeX/GB/IEEE/APA citations), `_Notes.md` (0–10 section deep reading + mock peer review), and `_AdvisorQA.md` (collapsible Q&A + follow-up drills + recovery scripts).
- **8 University College Lenses (`references/disciplines/`)**: `cs-ai`, `ee-info`, `automation-control`, `mechanical-energy`, `materials-chem`, `math-physics`, `econ-management`, and `interdisciplinary`, plus `_TEMPLATE.md` for community extensions.
- **Zero-Plugin Obsidian Automation (`scripts/`)**: `init_obsidian_vault.py`, `save_to_obsidian.py` (with `<!-- USER-NOTES-START -->` human-note protection and dual-vault isolation), `install.sh`, and `build_chatgpt_pack.py`.
- **Documentation & GitHub Workflows**: `docs/USER_GUIDE.md`, `docs/OBSIDIAN_SETUP.md`, bilingual READMEs, Issue/PR templates, and GitHub Actions CI.
