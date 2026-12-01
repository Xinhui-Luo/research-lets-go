# Research, Let's Go! (科研-现在就出发)

<p align="center">
  <strong>AI Deep Paper Reading &times; Obsidian Local Markdown Research Vault Agent Skill</strong><br/>
  <sub>Let AI scout verified literature, audit <em>Contribution &rarr; Method &rarr; Evidence</em> attribution, and drill advisor Q&amp;A—while organizing every paper, idea, and daily research log as clean, interlinked <code>.md</code> files inside your local Obsidian vault.</sub>
</p>

<p align="center">
  <a href="./README.md">简体中文</a> | English
</p>

<p align="center">
  <img alt="AI Paper Reading + Obsidian Markdown" src="https://img.shields.io/badge/Workflow-AI_Paper_Reading_%C3%97_Obsidian_Markdown-7c3aed" />
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Zero_Plugins_Native_Bases-6f42c1" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

## Why I Built This Skill

This project grew out of watching fellow students around me repeatedly hit the same walls in early-stage research—struggling to turn a vague topic into verified papers, losing track of PDF chat summaries two weeks later, and finding Obsidian vaults too tedious to maintain without overwriting handwritten thoughts—combined with research Skills I had collected and refined in my own daily workflow.

**Research, Let's Go! (`research-lets-go`)** bridges AI paper reading and local Markdown management via the open `SKILL.md` standard:
- **AI handles the heavy analytical lifting**: 4-step verified paper discovery, *Contribution &rarr; Method &rarr; Evidence* attribution auditing, mock top-venue peer review, advisor Q&amp;A sparring, and end-of-day session archival;
- **Zero-dependency Python scripts guard your local Obsidian `.md` vault**: enforcing pre-write YAML validation, DOI/arXiv identity disambiguation, `<!-- USER-NOTES-START -->` human-note protection, native Obsidian `.base` dashboards, and automatic `[[Wikilink]]` graphs across **Antigravity, Claude Code, OpenAI Codex CLI, and ChatGPT**.

Why the name **Research, Let's Go! (科研-现在就出发)**? I happen to be a big fan of the variety show *Natural High* (《现在就出发》) and realized the cast's distinct personality dynamics map naturally onto an academic research crew—from a sharp-eyed PI who cuts sunk costs, to a calm fact-checker, a contrarian idea challenger, and a beginner's advocate. I distilled those traits into 8 pure nickname code-names and paired them with practical workflows shaped by my peers' and my own research experience.

> [!note] Fan Tribute &amp; Non-Commercial Disclaimer
> I am simply a fan of the show. This project only uses playful nickname code-names to represent academic roles (with zero real celebrity names anywhere in the codebase), is shared freely under the MIT License, and **is strictly non-commercial with zero intent to profit**.

**Documentation (Chinese)**: [Full User Guide](./docs/USER_GUIDE.md) | [Obsidian Vault Setup &amp; Migration Guide](./docs/OBSIDIAN_SETUP.md)

---

## How AI &amp; Obsidian Work Together ("1 Hub + 3 Core Libraries")

Every initialized vault (new or mapped into an existing vault) comes with zero-plugin native `.base` dashboards and built-in `README` guides inside every folder:

- **`00_Dashboard/` (Central Hub)**: Onboarding cockpit (`Welcome_Home.md`), persistent `Research_Memory.md` (stores your thesis focus, compute/hardware constraints &amp; ruled-out dead ends across sessions), and 3 native `.base` dashboards;
- **`01_AI_Papers/` (What Others Did — AI Literature Library)**: Domain MOCs (`Domains/<Domain>.md` with read evolution tables + Stage 1 verified candidate queues), on-demand paper `.md` bundles (`_Brief.md`, `_Notes.md`, `_AdvisorQA.md`), and `Concepts/`;
- **`02_My_Ideas/` (What I Can Do — Human-Owned Idea Bank)**: Zero-friction fleeting thoughts (`Inbox/`), structured proposals with prior-art checks and `E0` sizing (`Sparks/`), and `Questions/`—never modified or overwritten without your explicit confirmation;
- **`03_Daily_Logs/` (What I Pushed Forward — Daily &amp; Weekly Steward)**: Session-to-log daily summaries (`YYYY-MM-DD <Theme>.md`) and weekly advisor report drafts (`YYYY-Wxx`), plus read-only broken-wikilink &amp; YAML health checks (`vault-status`).

---

## Core Capabilities

1. **Contribution &rarr; Method &rarr; Evidence Attribution Tracing**:
   - Maps every claimed contribution directly to method modules and ablation tables, flagging unablated large-backbone or peripheral gains as *Attribution Unverified*.
2. **4-Step Literature Discovery Funnel (`scripts/search_papers.py`)**:
   - Stdlib-only CLI across **OpenAlex, arXiv, Crossref, and Semantic Scholar**: runs `probe` (anchors fuzzy topics to canonical English terms), `search --blocks` (Boolean concept blocks + prior-art checking), `snowball` (1-hop backward/forward citation chasing), and `export-queries` (paste-ready WOS, Scopus, IEEE, and CNKI strings).
3. **Demand-Driven Reading &amp; Abstract-Only Guardrail**:
   - Outputs `_Brief.md`, `_Notes.md`, or `_AdvisorQA.md` on demand; when `input_scope: "abstract-only"`, separates author claims from a full-text verification checklist and **strictly defers peer-review verdicts**.
4. **Hardened Markdown &amp; Identity Safety (`scripts/save_to_obsidian.py`)**:
   - Fail-fast pre-write YAML validator + DOI/arXiv identity disambiguation so same-stem papers never overwrite each other or leak `<!-- USER-NOTES-START -->` human notes.
5. **Cross-Disciplinary Jargon Bridge &amp; Obsidian Hover-Dictionary (`references/cross-disciplinary-bridge.md`)**:
   - Bridges undergraduate-to-graduate domain switches by pairing **5-second black-box I/O intuition** with **source-domain structural analogies** anchored to your prior background in `Research_Memory.md` (with explicit analogy breakdown boundaries &amp; cross-field *False Friends* alerts), saving reusable hover-preview concept cards in `01_AI_Papers/Concepts/`.
6. **Single Source of Truth Across Local &amp; ChatGPT**:
   - `scripts/build_chatgpt_pack.py` syncs `SKILL.md` verbatim into the ChatGPT Custom GPT / Projects bundle (`--check` enforced in CI).

---

## Quick Start

```bash
# 1. Clone and bind your local Obsidian vault path
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go
cp obsidian.config.example.json obsidian.config.local.json
# Edit vault_path in obsidian.config.local.json (git-ignored)

# 2. Initialize Obsidian Markdown folders, README guides & native Bases dashboards
python3 scripts/init_obsidian_vault.py

# 3. Symlink into Antigravity, Claude Code, and Codex CLI
bash scripts/install.sh --target all --scope global

# 4. (Optional) Build the ChatGPT Custom GPT / Projects upload bundle
python3 scripts/build_chatgpt_pack.py
```

---

## Contributing &amp; License

Contributions to research workflows, Obsidian scripts, and multi-platform adapters are very welcome! Please see [CONTRIBUTING.md](./CONTRIBUTING.md).

Released under the [MIT License](./LICENSE).
