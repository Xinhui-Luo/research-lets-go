# Research, Let's Go! (科研-现在就出发)

<p align="center">
  <strong>A Co-Management Methodology &amp; Open Agent Skill for AI Deep Paper Reading &times; Obsidian Local Knowledge Vaults</strong><br/>
  <sub>More than a PDF summarizer or a static note template—turn every verified literature search, attribution-audited reading, cross-disciplinary concept breakdown, and advisor Q&amp;A session into a clean, interlinked local Obsidian <code>.md</code> knowledge system.</sub>
</p>

<p align="center">
  <a href="./README.md">简体中文</a> | English
</p>

<p align="center">
  <img alt="Co-Management: Paper Reading x Obsidian Vault" src="https://img.shields.io/badge/Methodology-Paper_Reading_%C3%97_Obsidian_Co--Management-7c3aed" />
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-DeepSeek_Harness_%7C_Kimi_Code_%7C_ZCode_%7C_Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Zero_Plugins_Native_Bases-6f42c1" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

## Why I Built This Skill (Project Motivation)

In early-stage graduate research and daily literature review, *"reading papers with AI"* and *"maintaining an Obsidian vault"* are usually treated as two disconnected tasks—leaving many students (myself included) stuck on three recurring problems:

1. **Reading papers inside chat windows alone—*"clear in the moment, scattered two weeks later"*:**
   - Vague research topics lead to noisy or hallucinated citations;
   - Generic AI summaries repeat author claims without auditing whether ablation experiments actually substantiate them;
   - Students switching fields between undergraduate and graduate school get blocked by unfamiliar domain jargon and local mathematical notation;
   - Different AI models produce wildly inconsistent tone and depth, leaving insights trapped across dozens of isolated chat threads when preparing thesis proposals or group meetings.
2. **Maintaining an Obsidian vault manually—*"great at setup, unsustainable under research pressure"*:**
   - Plain-text `.md` files and bidirectional links are ideal for long-term scholarly accumulation, yet configuring plugins, formatting notes, and maintaining YAML properties by hand quickly breaks down during busy lab weeks;
   - Pasting raw AI outputs into Obsidian causes broken links, overwrites handwritten reflections when re-reading a paper, and blurs external literature summaries with your own original research ideas.
3. **The missing link: a unified *Reading &times; Vault Co-Management* workflow:**
   - Most existing setups are either standalone paper-summary prompts with no vault governance, or empty Obsidian folder templates disconnected from analytical reading.

To bridge that gap, I consolidated research workflows refined from my own daily practice and peers' feedback into a unified **Paper Reading &times; Obsidian Vault Co-Management Methodology**:

- **Rigorous analytical standards on the *Reading* side**: 4-source verified paper discovery, cross-disciplinary terminology bridging, *Contribution &rarr; Method &rarr; Evidence* attribution auditing, mock peer review, advisor Q&amp;A sparring, and cross-paper gap synthesis;
- **Deterministic engineering guardrails on the *Vault* side**: stdlib-only Python scripts act as vault gatekeepers—enforcing pre-write YAML validation, cross-model scholarly prose &amp; slot-contract linting, DOI/arXiv identity disambiguation, `<!-- USER-NOTES-START -->` human-note protection, hover-preview concept dictionaries, and daily/weekly research logs inside a zero-plugin `.md` vault;
- **One `SKILL.md` Single Source of Truth across platforms (including first-class domestic harnesses)**: whether you use **DeepSeek Harness (`dsh`), Kimi Code (`kimi`), ZCode (GLM), Antigravity, Claude Code, OpenAI Codex CLI, or ChatGPT**, every session feeds and compounds the exact same local Obsidian knowledge graph—turning ephemeral AI chats into durable scholarly assets.

The project name and its 8 internal role code-names take light inspiration from the complementary team dynamics of the variety show *Natural High* (《现在就出发》), abstracted into distinct academic review lenses (big-picture framing, detail verification, contrarian flaw-finding, and beginner onboarding).

> [!note] Open-Source &amp; Non-Commercial Disclaimer
> Role code-names are purely functional abstractions for academic workflows (with zero real celebrity names anywhere in the repository). Released freely under the MIT License for scholarly exchange with zero commercial intent.

**Documentation (Chinese)**: [Full User Guide](./docs/USER_GUIDE.md) | [Obsidian Vault Setup &amp; Migration Guide](./docs/OBSIDIAN_SETUP.md)

---

## Co-Management Architecture: How Paper Reading &amp; Obsidian Reinforce Each Other

Rather than dumping chat transcripts into folders, the workflow forms a closed feedback loop between **your local Obsidian vault** and **AI paper analysis**:
- **Vault &rarr; AI (Context Grounding)**: `00_Dashboard/Research_Memory.md` (thesis focus, compute/hardware constraints, prior academic background) and `Domains/<Domain>.md` anchor AI's A/B/C reading priority, cross-disciplinary analogies, and cross-paper baselines;
- **AI &rarr; Vault (Validated Accumulation)**: Every paper brief/note, reusable concept card, advisor Q&amp;A, and daily research log passes through `save_to_obsidian.py` validation before landing in its dedicated `.md` folder with clean `[[Wikilinks]]`.

Every initialized vault (new or mapped into an existing vault) comes with zero-plugin native `.base` dashboards and built-in `README` guides inside every folder:

- **`00_Dashboard/` (Central Hub)**: Onboarding cockpit (`Welcome_Home.md`), persistent `Research_Memory.md` (stores your thesis focus, compute/hardware constraints &amp; ruled-out dead ends across sessions), and 3 native `.base` dashboards;
- **`01_AI_Papers/` (What Others Did — AI Literature Library)**: Domain MOCs (`Domains/<Domain>.md` with read evolution tables + Stage 1 verified candidate queues), `Briefs/` (Stage 1R Weekly Radar paired `.md`/`.html` briefs + `_data/` JSON SSOT, customizable via `folders.ai_briefs` or profile `output_dir`), on-demand paper `.md` bundles (`_Brief.md`, `_Notes.md`, `_AdvisorQA.md`), and `Concepts/`;
- **`02_My_Ideas/` (What I Can Do — Human-Owned Idea Bank)**: Zero-friction fleeting thoughts (`Inbox/`), structured proposals with prior-art checks and `E0` sizing (`Sparks/`), and `Questions/`—never modified or overwritten without your explicit confirmation;
- **`03_Daily_Logs/` (What I Pushed Forward — Daily &amp; Weekly Steward)**: Session-to-log daily summaries (`YYYY-MM-DD <Theme>.md`) and weekly advisor report drafts (`YYYY-Wxx`), plus read-only broken-wikilink &amp; YAML health checks (`vault-status`).

---

## Core Capabilities

1. **Contribution &rarr; Method &rarr; Evidence Attribution Tracing**:
   - Maps every claimed contribution directly to method modules and ablation tables, flagging unablated large-backbone or peripheral gains as *Attribution Unverified*.
2. **High-Precision Literature Discovery &amp; Known-Item Fast Locate (`scripts/search_papers.py`)**:
   - Stdlib-only CLI across **OpenAlex, arXiv, Crossref, and Semantic Scholar**: `locate` resolves a specific paper in one shot via title-locked queries &amp; acronym-to-initials matching; `probe` anchors fuzzy topics to canonical English terms; `search --blocks` enforces OpenAlex `title_and_abstract.search` intersections, deterministic `block_coverage` gating, title-hit ranking bonuses, and `--exclude` negative filters to eliminate single-word cross-domain noise; plus `snowball` citation chasing and `export-queries` (WOS, Scopus, IEEE, CNKI).
3. **Stage 1R · Weekly Radar — Paper Recommendations &amp; Academic News (`references/weekly-radar.md`, `fetch_news.py`, `radar_brief.py`)**:
   - Periodic outward tracking over a `7–14` day window combining single-journal ISSN / arXiv scans with RSS/Atom &amp; GitHub Releases **N1/N2 academic news** (`N3` aggregators are strictly leads and blocked from direct inclusion), `L1–L3` evidence grading, Crossref retraction checks, and **dual HTML/MD briefs** (`_data/` JSON SSOT; preserves `<!-- USER-NOTES-START -->` on re-render). Includes a 3-step subscription wizard backed by `search_papers.py lookup-venue` (resolving OpenAlex `issn_l`), optional Vault Notes &amp; read-only Zotero joint deduplication (`--include-vault-notes` / `--include-zotero`), opt-in `--sync-candidates` (delegated to `save-candidates`, skipping retracted papers), cross-disciplinary starter presets ([extras/radar-presets/](./extras/radar-presets/)), and scheduled automation templates ([extras/weekly-radar/](./extras/weekly-radar/README.md)).
4. **Token-Saving Local PDF Reading (`scripts/extract_pdf.py`) & Demand-Driven Guardrails**:
   - Extracts clean `[p.X]` page-anchored slices locally (`outline`, `brief` saving ~65%–85% tokens, `text --strip-references` preserving `Appendix` tables, and selective figure-page `render`) via lightweight `pymupdf` / Poppler / `pypdf` (no heavy LibreOffice required); outputs `_Brief.md`, `_Notes.md`, or `_AdvisorQA.md` on demand, and strictly defers peer-review verdicts when `input_scope: "abstract-only"`.
5. **Hardened Markdown, Optional Read-Only Zotero SSOT & Vault Queries (`scripts/save_to_obsidian.py`, `scripts/zotero_bridge.py`)**:
   - Fail-fast pre-write YAML & style/slot-contract validation + Zotero Key / DOI / arXiv identity disambiguation so same-stem papers never overwrite each other or leak `<!-- USER-NOTES-START -->` human notes; optional stdlib-only read-only Zotero bridge (`check` / `fetch` / `list` / `generate-sync-js` / `verify-collection` with lock-safe temp snapshots); canonical lifecycle tracking (`skimmed -> deep-read -> cited/dropped`), cross-vault filtering (`query-papers`), deduplicated BibTeX export (`export-bib`), and read-only health lint (`vault-status`).
6. **Zero-to-One Baseline De-escalation &amp; L0 Simulation Specs (`references/baseline-deconstruction.md`, `baseline-hunt`)**:
   - When an advisor rejects a frontier paper as *"too complex—start from foundational data and minimal bottom-layer simulation"*, peels off stacked modules, traces high-citation foundational root papers &amp; public datasets/benchmarks via `search_papers.py baseline-hunt`, classifies the problem into `Type-A (Public Canonical Toy Dataset)`, `Type-B (Canonical Plant &amp; Standard Test Scenario)`, or `Type-C (Synthetic Ground-Truth Generator)`, and saves a verifiable **L0 Minimal Simulation Spec** into `02_My_Ideas/Sparks/`.
7. **Cross-Disciplinary Jargon Bridge &amp; Obsidian Hover-Dictionary (`references/cross-disciplinary-bridge.md`)**:
   - Bridges undergraduate-to-graduate domain switches by pairing **5-second black-box I/O intuition** with **source-domain structural analogies** anchored to your prior background in `Research_Memory.md` (with explicit analogy breakdown boundaries &amp; cross-field *False Friends* alerts), saving reusable hover-preview concept cards in `01_AI_Papers/Concepts/`.
8. **Adaptive Native Parallel Subagent Orchestration Across Global &amp; Domestic Harnesses (`DeepSeek Harness`, `Kimi Code`, `ZCode`, `Codex`, `Claude Code`, `Antigravity`)**:
   - Spawns **2–3 real, context-isolated parallel read-only subagents** on heavy workflows across **DeepSeek Harness (`dsh` `subagent`), Kimi Code (`~/.kimi-code/agents/rlg-*.md`), ZCode (`~/.zcode/agents/rlg-*.md`), OpenAI Codex (`spawn_agent` / `wait_agent` + `.codex/agents/rlg-*.toml`), Claude Code (`Task` / `rlg-*`), and Antigravity (`invoke_subagent`)**—plus dedicated tuning (`references/deepseek-domestic-tuning.md`) for DeepSeek, Kimi, and GLM models.
9. **Single Source of Truth Across Local &amp; ChatGPT (Projects / Plugins)**:
   - `scripts/build_chatgpt_pack.py` syncs `SKILL.md` verbatim into the ChatGPT Projects / Plugins bundle (15 reference/knowledge files, `<= 8000`-char instructions, plus `--plugin-zip` for Agent Plugins 1.0 ZIP upload, `--check` enforced in CI).
10. **Optional Interactive Obsidian Extensions (`extras/paper-console/` &amp; `extras/departure-home/`)**:
   - While the core workflow stays strictly zero-plugin (native Obsidian Bases), power users who install Obsidian **Dataview** can drop `extras/paper-console/Paper_Console.md` into `00_Dashboard/` for a dual-pane split workspace with in-page `Brief / Notes / AdvisorQA` switching, draggable sidebar resizer, progressive chunk rendering + LRU DOM cache, and a visual **Customize** drawer (layout, width, density, font size, visible fields, default sort, and custom folders saved in `localStorage`); and optionally drop `extras/departure-home/Departure_Home.md` into `00_Dashboard/` as a translucent glass-pixel-art launchpad with **4 switchable Day/Night scenes** (Mountain Camp, Seaside Cafe, Research Lab, Cozy Study) featuring all 8 companion animals interacting warmly around a clean quick-capture box into `02_My_Ideas/Inbox/`.

---

## Quick Start

```bash
# 1. Clone and initialize your local Obsidian vault + git-ignored local config in one step
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go
# Zero-plugin native Bases default:
python3 scripts/init_obsidian_vault.py --vault "/abs/path/to/YourVault" --save-config
# Or one-command install with Departure Home launchpad + Paper Console + official Dataview plugin (JS queries auto-enabled):
python3 scripts/init_obsidian_vault.py --vault "/abs/path/to/YourVault" --save-config --with-extras

# 2. Cross-platform install (Windows / macOS / Linux — uses admin-free NTFS Junctions on Windows;
#    add --with-pdf-tools for lightweight ~15MB pymupdf to cut PDF reading tokens by 65%-85%;
#    add --with-suite to also link sibling Research Skill Suite repos cloned next to research-lets-go)
python scripts/install.py --target all --scope global --with-pdf-tools
# (macOS/Linux also supports `bash scripts/install.sh --target all --scope global [--with-suite]`; Windows PowerShell: `scripts/install.ps1`)
# Check installed links, Obsidian binding, and local PDF backend readiness:
python scripts/install.py --check-env

# 3. (Optional) Verify locally with the 18-group standalone offline regression suite
python tests/run_regression.py

# 4. (Optional) Build the ChatGPT Projects / Plugins upload bundle (15 knowledge files)
#    (add `--plugin-zip` for single-skill ZIP, or `--suite-plugin-zip` for the unified 5-skill Research Skill Suite ZIP)
python scripts/build_chatgpt_pack.py
```

---

## Research Skill Suite

| Repository | Purpose | Status |
| :--- | :--- | :--- |
| **research-lets-go** (this repo) | Literature discovery, attribution-audited deep reading, and Obsidian research vault | ✅ Open Source |
| [eq2word](https://github.com/Xinhui-Luo/eq2word) | Paper equations (screenshots / text / PDF) → native Word OMML | ✅ Open Source |
| [tab2word](https://github.com/Xinhui-Luo/tab2word) | Zero-dependency academic three-line table converter for Word/WPS (`.docx`) | ✅ Open Source |
| [journal-presets](https://github.com/Xinhui-Luo/journal-presets) | Machine-readable formatting presets for 27 Control/Robotics/Aerospace journals | ✅ Open Source |
| [cite-guard](https://github.com/Xinhui-Luo/cite-guard) | Academic citation verification, metadata enrichment, and GB/T 7714 / journal / Word `.docx` export | ✅ Open Source |

> **Unified Suite Integration (independent repos, zero context bloat)**: Clone sibling repos into the same parent directory and run `python scripts/install.py --target all --scope global --with-suite` for local agents, or `python scripts/build_chatgpt_pack.py --suite-plugin-zip` to export a single **Agent Plugins 1.0 multi-skill ZIP** bundling all 5 progressive-disclosure skills.

---

## Contributing &amp; License

Contributions to research workflows, Obsidian scripts, and multi-platform adapters are very welcome! Please see [CONTRIBUTING.md](./CONTRIBUTING.md).

Released under the [MIT License](./LICENSE).
