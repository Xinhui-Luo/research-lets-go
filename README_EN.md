# Research, Let's Go! (科研-现在就出发)

<p align="center">
  <strong>A supervisor-minded, multi-persona Agent Skill for beginner-friendly academic paper reading, mock top-venue peer review, advisor Q&amp;A sparring, and Obsidian dual-vault management.</strong>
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

Most AI paper-reading prompts merely compress a PDF into a flat summary—leaving new researchers lost on domain context, unable to tell genuine novelty from large-backbone hype, and unprepared when their advisor probes hard assumptions in group meeting.

**Research, Let's Go! (`research-lets-go`)** follows the open `SKILL.md` Agent Skills specification. It combines an **8-persona nickname-only research crew**, **experienced PI/supervisor judgment frameworks** (evidence levels L0–L4, attribution discipline, `CRITICAL/MAJOR/MINOR` peer review, 5-axis idea framing + F1–F10 fatal-flaw screening), **strict anti-AI-fluff prose rules**, and **zero-plugin Obsidian dual-vault automation**—maintained as a single source of truth across **Antigravity, Claude Code, OpenAI Codex CLI, and ChatGPT (Custom GPT / Projects)**.

> **Documentation (Chinese)**: [User Guide](./docs/USER_GUIDE.md) | [Obsidian Setup Guide](./docs/OBSIDIAN_SETUP.md)

---

## Key Capabilities

1. **Three Interlinked Obsidian Markdown Files per Paper** (bundled cleanly in `01_AI_Papers/Notes/<Stem>/`):
   - **`<Stem>_Brief.md`**: Metadata table, 1-minute plain-language overview, a candid supervisor positioning verdict, conditional **A / B / C** reading priority rating (emitted *only* when the user explicitly states their own research field), and verified **BibTeX / GB/T 7714 / IEEE / APA** citations.
   - **`<Stem>_Notes.md`**: 11-section deep reading note covering L1–L3 reading confidence, domain evolution map, explicit assumptions (A1–An), formula & table arithmetic verification, contribution-method-experiment attribution audit, **top-venue mock peer review (`CRITICAL/MAJOR/MINOR` + 8-dimension rubric + Rebuttal must-answers)**, 5-axis + paradigm-shift + F1–F10 follow-up ideas, citation boundaries, and practical advisor takeaways.
   - **`<Stem>_AdvisorQA.md`**: 6–8 collapsible self-test advisor questions tagged by concern type, follow-up drill chains, group-meeting recovery scripts, and interactive Phase 2 sparring across 4 realistic advisor mindsets.
2. **Dynamic 8-Persona Crew (No Real Names, No Wall-of-Text Roleplay)**:
   - Senior Advisor (`🦊 老狐狸`) & Chief Reviewer (`👨‍🍳 掌勺大厨`) paired with 6 focused teammates (`🦸 superhero`, `⚔️ 大将军`, `🦊 小狐狸`, `🎭 显眼包`, `🐋 鲸鱼`, `🐰 纯良小白兔`). Follow-up questions dynamically summon only the 2–3 best-matched personas.
3. **Pluggable University College Lenses** (`references/disciplines/`):
   - 8 STEM + Economics/Management lenses (`cs-ai`, `ee-info`, `automation-control`, `mechanical-energy`, `materials-chem`, `math-physics`, `econ-management`, `interdisciplinary`), easily extensible via `_TEMPLATE.md` without modifying `SKILL.md` or creating nested vault folders.
4. **Human-AI Dual-Vault Isolation in Obsidian**:
   - Separates `01_AI_Papers/` (AI-generated reading notes, Domain MOCs, on-demand concept cards) from `02_My_Ideas/` (human-owned Inbox, Sparks, Questions). Automated writes preserve everything below `<!-- USER-NOTES-START -->` and ship with native Obsidian **Bases** (`.base`) dashboards—zero third-party plugins required.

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
