# Research, Let's Go! (科研-现在就出发)

<p align="center">
  <strong>An end-to-end early-stage academic research crew Agent Skill: Multi-Agent Literature Scouting → Attribution-Centered Paper Reading → Advisor Q&amp;A Sparring → Cross-Paper Gap Synthesis &amp; MVP Proposals (Zero-Plugin Obsidian Dual Vault).</strong>
</p>

<p align="center">
  <a href="./README.md">简体中文</a> | English
</p>

<p align="center">
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Native_Bases_Zero_Plugins-7c3aed" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

Most AI paper tools stop at compressing a single PDF into a flat summary—leaving new researchers unsure which papers to read first, vulnerable to hallucinated citations, unable to tell genuine novelty from large-backbone hype, unprepared for advisor grilling, and disconnected from turning reading into a falsifiable research proposal.

**Research, Let's Go! (`research-lets-go`)** follows the open `SKILL.md` Agent Skills specification. It unifies an **8-persona nickname-only research crew** across the **4 connected stages of early-stage research** (**Literature Scouting → Demand-Driven Reading & Attribution Audit → Advisor Q&A Sparring → Cross-Paper Gap Synthesis & MVP Proposals**), backed by zero-dependency T1 scholarly API verification (`OpenAlex / arXiv / Crossref`), PI/supervisor judgment frameworks, strict anti-AI-fluff prose rules, and hardened zero-plugin Obsidian dual-vault automation—maintained as a single source of truth across **Antigravity, Claude Code, OpenAI Codex CLI, and ChatGPT (Custom GPT / Projects)**.

> **Documentation (Chinese)**: [User Guide](./docs/USER_GUIDE.md) | [Obsidian Setup Guide](./docs/OBSIDIAN_SETUP.md)

---

## Key Capabilities

1. **Contribution → Method → Evidence Attribution Tracing**:
   - The core signature of the skill: maps every claimed contribution directly to method sections and ablation tables, helping beginners tell how strongly claims are supported and whether gains truly come from the core mechanism (flagging unablated backbone/peripheral gains as *Attribution Unverified*).
2. **Stage 1 · 4-Step Literature Discovery Funnel (Fuzzy Topic → Exact Papers)**:
   - Built-in zero-dependency `scripts/search_papers.py` across **OpenAlex, arXiv, Crossref, and Semantic Scholar**: runs **`probe`** (anchors fuzzy topics to canonical academic terms & strips partition noise like `Q1`), **`search --blocks`** (orthogonal Boolean concept blocks + `Mode 1B` sub-claim prior-art checking), **`snowball`** (1-hop backward/forward citation chasing with multi-seed overlap ranking), and **`export-queries`** (paste-ready WOS, Scopus, IEEE, and CNKI search strings).
   - Verified `L2/L3` candidates go cleanly into `01_AI_Papers/Domains/<Domain>.md` via `save-candidates` without polluting `Notes/` or assigning premature peer-review grades.
3. **Stage 2 & 3 · Demand-Driven Paper Reading & Advisor Q&A Sparring**:
   - Delivers **Brief** (`_Brief.md`), **Deep Notes** (`_Notes.md`), or **Advisor Q&A** (`_AdvisorQA.md`) on demand, reserving the full 3-file interlinked bundle for explicit full deep-reading requests (defaulting to a concise Brief when unspecified).
   - **Abstract-Only Guardrail (`input_scope: "abstract-only"`)**: separates author claims from a full-text evidence verification checklist and **defers peer-review verdicts/ratings** (enforced in both instructions and `save_to_obsidian.py`).
4. **Stage 4 · Cross-Paper Gap Synthesis, `E0` Sizing & MVP Proposals**:
   - Uses `save_to_obsidian.py list-domain` to inventory read `_Notes.md` bundles, builds a cross-paper matrix (`🦸 superhero`), pairs `E0` order-of-magnitude checks with a 2–3 day falsification probe (`🎭 显眼包`), and applies F1–F10 stop-loss screening (`🦊 老狐狸`) before saving confirmed proposals to `02_My_Ideas/Sparks/`.
5. **Effortless "Q1-Bound" Research Hub & Daily Steward (1 Hub + 3 Core Libraries)**:
   - Zero-plugin layout with built-in per-folder `README` guides, **`00_Dashboard/Research_Memory.md`** (persistent thesis/constraint memory), **`03_Daily_Logs/YYYY-MM-DD <Theme>.md`** (`save-daily`: session-to-log distillation with strict evidence/status verbs), and **`YYYY-Wxx` Weekly Reviews + Read-Only Vault Health Lint** (`save-weekly` + `vault-status`, saved directly to the vault and reported in chat).
5. **Hardened Zero-Plugin Obsidian Dual-Vault Writer**:
   - Strict zero-dependency **pre-write YAML syntax & schema validation** (fail-fast, atomic zero-write on invalid YAML).
   - **DOI / arXiv ID paper identity disambiguation**: different papers sharing the same `<Stem>` automatically get isolated suffixes and rewritten internal wikilinks—never overwriting another paper or mixing `<!-- USER-NOTES-START -->` human notes.
6. **Single Source of Truth Across Local & ChatGPT**:
   - `scripts/build_chatgpt_pack.py` extracts the exact `SHARED-CORE` block from `SKILL.md` verbatim (enforcing `<= 8000` chars and `<= 20` knowledge files) and verifies zero drift via `--check` in CI.

---

## Quick Start

```bash
# 1. Clone and configure your Obsidian vault path
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go
cp obsidian.config.example.json obsidian.config.local.json
# Edit vault_path in obsidian.config.local.json (git-ignored)

# 2. Initialize Obsidian dual-vault folders & native Bases dashboards
python3 scripts/init_obsidian_vault.py

# 3. Symlink into Antigravity, Claude Code, and Codex CLI
bash scripts/install.sh --target all --scope global

# 4. (Optional) Build the ChatGPT Custom GPT / Projects upload bundle
python3 scripts/build_chatgpt_pack.py
```

---

## Contributing & License

Contributions—especially new University College lenses under `references/disciplines/`—are very welcome! Please see [CONTRIBUTING.md](./CONTRIBUTING.md).

Released under the [MIT License](./LICENSE).
