#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build or verify the ChatGPT Projects / Plugins & Domestic System Prompt bundles from SKILL.md SSOT.

Single Source of Truth design:
  - Extracts the exact <!-- SHARED-CORE-START --> ... <!-- SHARED-CORE-END --> block
    from SKILL.md verbatim (converting relative ./references/... links into flat
    Knowledge filenames for Projects/legacy Custom GPTs, while keeping relative
    ./references/... links intact inside the Agent Plugins 1.0 ZIP package).
  - Copies all references/*.md into adapters/gpt/chatgpt-dist/knowledge/ (currently 15 core
    files, safely within the 20-file Knowledge/Project upload limit).
  - Writes both CHATGPT_PROJECT_INSTRUCTIONS.md (primary) and CUSTOM_GPT_INSTRUCTIONS.md
    (compatibility copy for deferred Enterprise/FedRAMP workspaces) plus
    adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md.
  - Supports `--plugin-zip [PATH]` to export an Agent Plugins 1.0 ZIP archive
    (`plugin.json` + `skills/research-lets-go/SKILL.md` + `agents/openai.yaml` + `references/*.md`)
    ready for ChatGPT Plugins -> Upload ZIP.
  - Use `--check` in CI to assert zero drift between SKILL.md / references/ and
    adapters/gpt/chatgpt-dist/.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"
OPENAI_YAML = SKILL_ROOT / "agents" / "openai.yaml"
DIST_DIR = SKILL_ROOT / "adapters" / "gpt" / "chatgpt-dist"
KNOWLEDGE_DIR = DIST_DIR / "knowledge"
PROJECT_INSTRUCTIONS_PATH = DIST_DIR / "CHATGPT_PROJECT_INSTRUCTIONS.md"
LEGACY_CUSTOM_GPT_PATH = DIST_DIR / "CUSTOM_GPT_INSTRUCTIONS.md"
DEFAULT_PLUGIN_ZIP_PATH = SKILL_ROOT / "adapters" / "gpt" / "research-lets-go-chatgpt-plugin.zip"
DEFAULT_SUITE_PLUGIN_ZIP_PATH = SKILL_ROOT / "adapters" / "gpt" / "research-skill-suite-plugin.zip"
DEEPSEEK_PROMPT_PATH = SKILL_ROOT / "adapters" / "deepseek-harness" / "DEEPSEEK_SYSTEM_PROMPT.md"

SHARED_START = "<!-- SHARED-CORE-START -->"
SHARED_END = "<!-- SHARED-CORE-END -->"
CHATGPT_CHAR_LIMIT = 8000
CHATGPT_KNOWLEDGE_LIMIT = 20
PLUGIN_VERSION = "1.8.3"
SUITE_SIBLINGS = ("journal-presets", "cite-guard", "eq2word", "tab2word")
SUITE_BUNDLE_SUBDIRS = ("agents", "references", "scripts", "presets", "schema", "docs")
SUITE_IGNORE_NAMES = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    "obsidian.config.local.json",
    "radar.config.local.json",
    ".venv",
    "venv",
    ".bin",
    ".DS_Store",
}


def extract_frontmatter(skill_text: str) -> str:
    m = re.match(r"^---\n(.*?)\n---\n", skill_text, flags=re.DOTALL)
    if not m:
        raise SystemExit("Error: SKILL.md is missing valid YAML frontmatter.")
    return m.group(0).strip()


def extract_description(skill_text: str) -> str:
    m = re.match(r"^---\n(.*?)\n---\n", skill_text, flags=re.DOTALL)
    if not m:
        return "AI paper reading & Obsidian research vault skill (Research, Let's Go!)."
    fm = m.group(1)
    lines = fm.splitlines()
    desc_parts: list[str] = []
    in_desc = False
    for line in lines:
        if line.startswith("description:"):
            in_desc = True
            rest = line.split(":", 1)[1].strip()
            if rest and rest not in {">", ">-", "|", "|-"}:
                desc_parts.append(rest.strip('"').strip("'"))
            continue
        if in_desc:
            if line.startswith((" ", "\t")):
                desc_parts.append(line.strip())
            else:
                break
    return " ".join(desc_parts).strip() or "AI paper reading & Obsidian research vault skill (Research, Let's Go!)."


def extract_shared_core(skill_text: str, *, flatten_reference_links: bool = True) -> str:
    if SHARED_START not in skill_text or SHARED_END not in skill_text:
        raise SystemExit(
            f"Error: SKILL.md must contain both {SHARED_START} and {SHARED_END} markers."
        )
    after_start = skill_text.split(SHARED_START, 1)[1]
    core = after_start.split(SHARED_END, 1)[0].strip()
    if not core:
        raise SystemExit("Error: Extracted SHARED-CORE block from SKILL.md is empty.")

    if flatten_reference_links:
        # Convert local relative reference links to flat ChatGPT Project / Knowledge filenames
        core = re.sub(
            r"\[([^\]]+)\]\(\./references/([^)]+)\)",
            lambda m: (
                f"知识库 `{m.group(2)}`"
                if m.group(1).strip() == m.group(2).strip()
                else f"{m.group(1)}（知识库 `{m.group(2)}`）"
            ),
            core,
        )
    return core


def _chatgpt_web_delivery_section(knowledge_names: list[str], *, as_relative_links: bool = False) -> str:
    if as_relative_links:
        kb_list = "、".join(f"[`{name}`](./references/{name})" for name in sorted(knowledge_names))
    else:
        kb_list = "、".join(f"`{name}`" for name in sorted(knowledge_names))

    return f"""## 五、ChatGPT 网页端（Projects / Plugins）交付与 Obsidian 手动落盘规则

1. **先查参考规范再作答**：按需查阅已挂载的 {kb_list}。若用户仅针对单点细节提问（某个公式、图表或局部概念），直接带原文锚点 `[Sec/Tab/Eq]` 简明作答，不套用整篇精读模板。
2. **Stage 1 找文献（开启 Web Search 跑四步漏斗）**：先跑首轮探针将初步中文方向映射为标准英文术语群（剥离“一区/顶刊”等修饰词），\
再按概念块分 ⚔️ 大将军（综述/主线）与 🎭 显眼包（局限分析 / 拆开组合点子查先例与同构威胁）检索，对核心种子做 1-hop 引文追踪，\
最后由 🦸 superhero 核验真实 DOI/arXiv、剔除无关噪音与无据条目；输出可直接粘贴进 `01_AI_Papers/Domains/<Domain>.md` 的候选队列表格行、\
🦊 老狐狸 3 步建议阅读顺序及可选 WOS/知网专业检索式。
3. **Stage 2/3 严格按需输出独立 `markdown` 代码块（兼顾原生音视频素材）**：速览仅出 `<Stem>_Brief.md`；精读仅出 `<Stem>_Notes.md`；组会仅出 `<Stem>_AdvisorQA.md`；\
跨专业高频概念按需附 `Concepts/<Slug>.md`；**仅用户明确要求完整精读/三件套时**才依次输出 3 个代码块（开启 Code Interpreter 时可打包下载）。\
若在 GPT-6.3 等原生多模态模型下收到组会录音/录屏、顶会讲解视频或实验 Demo 视频，可结合时间戳按 `L1/L2` 证据分级提炼导师追问点、日结或审稿核验依据。
4. **写前自检 YAML、身份与文风结构**：每个文档代码块顶部必须带合法 YAML Frontmatter（论文笔记须含 `doi`、`arxiv_id`、`input_scope`，简报/日志按对应模板；含冒号字符串加双引号；\
`year`/`rating` 为纯数字；`input_scope: "abstract-only"` 时 `reviewer_decision` 必须为 `"Deferred (Abstract-Only)"` 或 `""`），\
并对照 `humanizer-style.md` 黄金标杆自检文风与必选表格；文末附 2 行 Obsidian 保存路径（同名不同 DOI/arXiv 提醒加 `-arxiv-<ID>` 或 `-doi-<hash>` 防覆盖串笔记）及对应领域 MOC 行。
5. **Stage 4 跨论文立题 & 日常科研管家（日结 / 周复盘 / 课题记忆）**：
   - 用户粘贴多篇 `_Notes.md` 时，输出横向对比矩阵 + `E0` 量级判定与 2–3 天证伪探针立题提案（提示存入 `02_My_Ideas/Sparks/`）；
   - 用户提出「总结今天日结 / 做本周复盘 / 建立课题记忆」时，按 `daily-log-and-vault.md` 输出独立代码块，\
提示保存至 `03_Daily_Logs/YYYY-MM-DD 主题.md`、`03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md` 或 `00_Dashboard/Research_Memory.md`，\
**并在回复正文中明确写出本周核心进展摘要与保存路径提示**；用户已明确给出论文或任务目标时直接产出完整结果，不在常规步骤中途停下请示计划。
6. **Stage 1R 前沿雷达（网页端对等流程）**：按 `weekly-radar.md` 开启 Web Search 串行核验，严守 `L1–L3` 与 `N1/N2`（`N3` 须溯源），\
仅输出**单份**独立 `markdown` 索引代码块（不跑 RSS 脚本或强出 HTML），提示保存至 `01_AI_Papers/Briefs/weekly-radar_YYYY-MM-DD.md`。"""


def build_instructions(knowledge_names: list[str]) -> str:
    shared_core = extract_shared_core(SKILL_MD.read_text(encoding="utf-8"), flatten_reference_links=True)
    web_section = _chatgpt_web_delivery_section(knowledge_names, as_relative_links=False)

    text = f"""# 科研-现在就出发（Research, Let's Go!）— ChatGPT 适配指令（Projects / Plugins）

> 本指令核心规则直接从仓库真源 `SKILL.md` 自动抽取，与本地 DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / Codex 端严格一致。

{shared_core}

---

{web_section}
"""
    return text.strip() + "\n"


def build_plugin_skill_md(knowledge_names: list[str], *, include_suite_handoff: bool = False) -> str:
    """Build the ChatGPT Web Plugin `skills/research-lets-go/SKILL.md` preserving relative `./references/` links."""
    skill_text = SKILL_MD.read_text(encoding="utf-8")
    frontmatter = extract_frontmatter(skill_text)
    shared_core = extract_shared_core(skill_text, flatten_reference_links=False)
    web_section = _chatgpt_web_delivery_section(knowledge_names, as_relative_links=True)
    suite_note = ""
    if include_suite_handoff:
        suite_note = (
            "\n7. **科研全家桶同插件接力（Research Skill Suite）**："
            "进入论文写作与投稿后半程时，可直接按需切换本插件内置的独立子技能——"
            "`$cite-guard`（参考文献防幻觉验真与 GB/T 7714/期刊排版）、"
            "`$eq2word`（公式转 Word 原生 OMML）、"
            "`$tab2word`（表格转 Word 三线表）与 `$journal-presets`（27 个控制/机器人/航空航天期刊排版规范）。"
        )

    text = f"""{frontmatter}

# 科研-现在就出发（Research, Let's Go!）

{shared_core}

---

{web_section}{suite_note}
"""
    return text.strip() + "\n"


def build_plugin_manifest() -> dict[str, Any]:
    """Build an Agent Plugins 1.0 manifest (`plugin.json`) for ChatGPT Plugins ZIP upload."""
    skill_text = SKILL_MD.read_text(encoding="utf-8")
    description = extract_description(skill_text)
    return {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": "research-lets-go",
        "version": PLUGIN_VERSION,
        "description": description,
        "author": {
            "name": "Research, Let's Go! Contributors",
        },
        "skills": "./skills/",
        "extensions": {
            "com.openai": {
                "interface": {
                    "displayName": "科研-现在就出发 (Research, Let's Go!)",
                    "shortDescription": "AI 深度读论文 × Obsidian 知识库多智能体共治工作流",
                    "longDescription": (
                        "面向科研入门与跨方向研究者的全前半程科研协作团与 Obsidian 知识库管家："
                        "涵盖四源文献验真检索、贡献-方法-证据三联归因精读、顶刊独立盲审、组会导师模拟演练、"
                        "从零开题逆向降维与 L0 底层仿真规格书、跨专业悬停术语词典以及科研日结/周复盘。"
                    ),
                    "developerName": "Research, Let's Go! Contributors",
                    "category": "Education",
                    "capabilities": ["Interactive"],
                    "defaultPrompt": (
                        "Use $research-lets-go to audit a paper, run verified literature discovery, "
                        "hunt foundational L0 baselines, or draft Obsidian research notes."
                    ),
                }
            }
        },
    }


def build_plugin_zip(output_path: Path, expected_knowledge: dict[str, Path]) -> dict[str, Any]:
    """Write a portable Agent Plugins 1.0 ZIP archive for ChatGPT Plugins -> Upload ZIP."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = build_plugin_manifest()
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    plugin_skill_bytes = build_plugin_skill_md(sorted(expected_knowledge)).encode("utf-8")

    entries: list[str] = []
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("plugin.json", manifest_bytes)
        entries.append("plugin.json")

        zf.writestr("skills/research-lets-go/SKILL.md", plugin_skill_bytes)
        entries.append("skills/research-lets-go/SKILL.md")

        if OPENAI_YAML.exists():
            zf.writestr(
                "skills/research-lets-go/agents/openai.yaml",
                OPENAI_YAML.read_text(encoding="utf-8").encode("utf-8"),
            )
            entries.append("skills/research-lets-go/agents/openai.yaml")

        for name in sorted(expected_knowledge):
            arc = f"skills/research-lets-go/references/{name}"
            zf.writestr(arc, expected_knowledge[name].read_text(encoding="utf-8").encode("utf-8"))
            entries.append(arc)

    return {
        "plugin_zip_path": str(output_path),
        "plugin_entries": entries,
        "plugin_entry_count": len(entries),
    }


def build_suite_plugin_manifest(included_skills: list[str]) -> dict[str, Any]:
    """Build an Agent Plugins 1.0 multi-skill manifest (`plugin.json`) bundling the Research Skill Suite."""
    skill_summary = ", ".join(included_skills)
    return {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": "research-skill-suite",
        "version": PLUGIN_VERSION,
        "description": (
            f"End-to-end academic Research Skill Suite ({skill_summary}): "
            "literature discovery & deep reading, Obsidian vault governance, journal presets, "
            "Word OMML equations, three-line tables, and citation anti-hallucination."
        ),
        "author": {
            "name": "Research, Let's Go! Contributors",
        },
        "skills": "./skills/",
        "extensions": {
            "com.openai": {
                "interface": {
                    "displayName": "科研全流程全家桶 (Research Skill Suite)",
                    "shortDescription": "读论文 × Obsidian 知识库 + 公式/三线表转 Word + 参考文献防幻觉 + 27 期刊规范",
                    "longDescription": (
                        "一个插件集成 5 个按需独立加载的科研技能（零上下文污染）："
                        "前半程使用 research-lets-go 找文献、归因精读、组会演练与维护 Obsidian 知识库；"
                        "后半程无缝接力 journal-presets（27 期刊规范）、eq2word（公式转 Word OMML）、"
                        "tab2word（表格转 Word 三线表）与 cite-guard（参考文献红黄绿灯防幻觉验真与国标/期刊排版）。"
                    ),
                    "developerName": "Research, Let's Go! Contributors",
                    "category": "Education",
                    "capabilities": ["Interactive"],
                    "defaultPrompt": (
                        "Use $research-lets-go to audit a paper, $cite-guard to verify references, "
                        "$eq2word/$tab2word to export Word equations/tables, or $journal-presets to check venue specs."
                    ),
                }
            }
        },
    }


def build_suite_plugin_zip(
    output_path: Path,
    expected_knowledge: dict[str, Path],
    suite_root: Path,
) -> dict[str, Any]:
    """Bundle `research-lets-go` plus discovered sibling Research Skill Suite skills into one Agent Plugins 1.0 ZIP."""
    discovered: list[tuple[str, Path]] = []
    missing: list[str] = []
    for name in SUITE_SIBLINGS:
        cand = suite_root / name
        if (cand / "SKILL.md").is_file():
            discovered.append((name, cand.resolve()))
        else:
            missing.append(name)

    if not discovered:
        raise SystemExit(
            f"Error: No sibling Research Skill Suite repos ({', '.join(SUITE_SIBLINGS)}) found under {suite_root}. "
            "Clone sibling repos next to research-lets-go or pass --suite-root <DIR>."
        )

    included_skills = ["research-lets-go"] + [name for name, _ in discovered]
    manifest = build_suite_plugin_manifest(included_skills)
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    plugin_skill_bytes = build_plugin_skill_md(
        sorted(expected_knowledge),
        include_suite_handoff=True,
    ).encode("utf-8")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    entries: list[str] = []
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("plugin.json", manifest_bytes)
        entries.append("plugin.json")

        # 1. Core skill: research-lets-go (web-adapted SKILL.md + openai.yaml + references/*.md)
        zf.writestr("skills/research-lets-go/SKILL.md", plugin_skill_bytes)
        entries.append("skills/research-lets-go/SKILL.md")
        if OPENAI_YAML.exists():
            zf.writestr(
                "skills/research-lets-go/agents/openai.yaml",
                OPENAI_YAML.read_text(encoding="utf-8").encode("utf-8"),
            )
            entries.append("skills/research-lets-go/agents/openai.yaml")
        for name in sorted(expected_knowledge):
            arc = f"skills/research-lets-go/references/{name}"
            zf.writestr(arc, expected_knowledge[name].read_text(encoding="utf-8").encode("utf-8"))
            entries.append(arc)

        # 2. Sibling suite skills (each preserved as an independent progressive-disclosure skill)
        for sib_name, sib_dir in discovered:
            skill_arc = f"skills/{sib_name}/SKILL.md"
            zf.writestr(skill_arc, (sib_dir / "SKILL.md").read_bytes())
            entries.append(skill_arc)

            for sub in SUITE_BUNDLE_SUBDIRS:
                sub_dir = sib_dir / sub
                if not sub_dir.is_dir():
                    continue
                for fpath in sorted(sub_dir.rglob("*")):
                    if not fpath.is_file():
                        continue
                    rel_parts = fpath.relative_to(sib_dir).parts
                    if any(part in SUITE_IGNORE_NAMES for part in rel_parts):
                        continue
                    if fpath.suffix in {".pyc", ".pyo"}:
                        continue
                    arc = f"skills/{sib_name}/" + fpath.relative_to(sib_dir).as_posix()
                    zf.writestr(arc, fpath.read_bytes())
                    entries.append(arc)

    return {
        "suite_plugin_zip_path": str(output_path),
        "suite_root": str(suite_root),
        "included_skills": included_skills,
        "missing_skills": missing,
        "plugin_entries": entries,
        "plugin_entry_count": len(entries),
    }


def build_deepseek_domestic_prompt(knowledge_names: list[str]) -> str:
    """Build a dedicated, SSOT-synced system prompt for DeepSeek / Kimi / Qwen / Cherry Studio / Chatbox."""
    shared_core = extract_shared_core(SKILL_MD.read_text(encoding="utf-8"), flatten_reference_links=True)
    kb_list = "、".join(f"`{name}`" for name in sorted(knowledge_names))

    text = f"""# 科研-现在就出发（Research, Let's Go!）— DeepSeek · Kimi · 智谱 GLM 国产主力模型专属系统提示词

> 本文件由 `scripts/build_chatgpt_pack.py` 从根仓库单一真源 `SKILL.md` 自动生成并校验，\
专门适配 **DeepSeek-V3 / V4 / R1、Kimi k2 / Thinking、智谱 GLM-5.x / 4.x、Qwen** 等国产底座在 Cherry Studio、Chatbox、API 知识库及网页智能体中的使用\
（若使用本地命令行或工作台 **DeepSeek Harness (`dsh`)、Kimi Code、ZCode**，请直接运行 `python scripts/install.py --target all` \
或 macOS/Linux `bash scripts/install.sh --target all` 挂载原生 `SKILL.md` 与专属只读子智能体）。

{shared_core}

---

## 五、国产主力大模型专项行为校准（DeepSeek / Kimi / 智谱 GLM 必守）

1. **严防 `<think>` 思维链掏空正式正文 & 防 GLM 列表碎片化**：
   - 若开启深度思考（`<think>...</think>`），内部推演绝不能替代正式正文输出！
   - 全文 `_Brief.md` 的「核心内容概览」必须写出 **4 段连贯完整的学术书面语自然段**（针对 GLM 底座：严禁把第 2 节概览拆成 `1. / 2. / -` 纯项目符号列表），并附完整 ```` ```bibtex ```` 引用块；
   - 全文 `_Notes.md` 正文非空白字数必须 **≥ 1000 字**，完整包含局部符号表、显式假设 `A1–An`、表格算术交叉复核、**贡献→方法→证据三联归因表**与 **`CRITICAL/MAJOR/MINOR` 分级审稿表**\
（针对 Kimi 超长上下文：切忌顺着作者行文面面俱到罗列细枝末节而弱化第 6 节审稿锋芒，必须直指同构基线缺失、归因未剥离或图表数值矛盾）。
2. **严禁中文「基金申报书腔 / 科技通稿腔」**：
   - 严禁出现“赋能、抓手、颠覆性、划时代、闭环生态、痛点难点、深度融合、总而言之、综上所述、毫无疑问”等公文套话；\
所有判断一律用可核查的机制描述、物理/数学条件与 `[Sec/Tab/Eq]` 原文锚点替代（详见 `deepseek-domestic-tuning.md` 与 `humanizer-style.md`）。
3. **挂载知识库与按需独立代码块交付**：
   - 作答前先检索已挂载的知识库文件（{kb_list}）；
   - 单点公式/图表答疑直接带 `[Sec/Tab/Eq]` 锚点精炼作答，不套用长模板；
   - Stage 2/3 按需输出独立 `markdown` 代码块（顶部带严格合规 YAML Frontmatter，`status` 遵循 `skimmed -> deep-read -> cited / dropped`），文末附 2 行本地 Obsidian 保存路径与 `Domains/<领域>.md` 更新提示；Stage 1R 前沿雷达按 `weekly-radar.md` 严守 `L1–L3` 与 `N1/N2` 输出独立 `markdown` 索引代码块，提示保存至 `01_AI_Papers/Briefs/weekly-radar_YYYY-MM-DD.md`。
"""
    return text.strip() + "\n"


def collect_expected_knowledge() -> dict[str, Path]:
    ref_dir = SKILL_ROOT / "references"
    expected: dict[str, Path] = {}
    for md_file in sorted(ref_dir.glob("*.md")):
        expected[md_file.name] = md_file
    return expected


def run_check() -> None:
    expected_knowledge = collect_expected_knowledge()
    if len(expected_knowledge) > CHATGPT_KNOWLEDGE_LIMIT:
        raise SystemExit(
            f"Error: {len(expected_knowledge)} knowledge files exceed ChatGPT Project/Plugin upload limit ({CHATGPT_KNOWLEDGE_LIMIT})!"
        )

    expected_instructions = build_instructions(sorted(expected_knowledge))
    if len(expected_instructions) > CHATGPT_CHAR_LIMIT:
        raise SystemExit(
            f"Error: Generated instructions are {len(expected_instructions)} chars (> {CHATGPT_CHAR_LIMIT})."
        )
    expected_deepseek = build_deepseek_domestic_prompt(sorted(expected_knowledge))
    manifest = build_plugin_manifest()
    if manifest.get("name") != "research-lets-go" or manifest.get("skills") != "./skills/":
        raise SystemExit("Error: Generated Agent Plugins 1.0 manifest is invalid.")

    mismatches: list[str] = []
    if not PROJECT_INSTRUCTIONS_PATH.exists() or PROJECT_INSTRUCTIONS_PATH.read_text(encoding="utf-8") != expected_instructions:
        mismatches.append("CHATGPT_PROJECT_INSTRUCTIONS.md is missing or out of sync with SKILL.md")
    if not LEGACY_CUSTOM_GPT_PATH.exists() or LEGACY_CUSTOM_GPT_PATH.read_text(encoding="utf-8") != expected_instructions:
        mismatches.append("CUSTOM_GPT_INSTRUCTIONS.md is missing or out of sync with SKILL.md")
    if not DEEPSEEK_PROMPT_PATH.exists() or DEEPSEEK_PROMPT_PATH.read_text(encoding="utf-8") != expected_deepseek:
        mismatches.append("adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md is missing or out of sync with SKILL.md")

    actual_names = {p.name for p in KNOWLEDGE_DIR.glob("*.md")} if KNOWLEDGE_DIR.exists() else set()
    if actual_names != set(expected_knowledge):
        missing = sorted(set(expected_knowledge) - actual_names)
        extra = sorted(actual_names - set(expected_knowledge))
        mismatches.append(f"knowledge/ file set mismatch: missing={missing}, extra={extra}")
    else:
        for name, src_path in expected_knowledge.items():
            dest_path = KNOWLEDGE_DIR / name
            if dest_path.read_text(encoding="utf-8") != src_path.read_text(encoding="utf-8"):
                mismatches.append(f"knowledge/{name} differs from {src_path.relative_to(SKILL_ROOT)}")

    if mismatches:
        print(json.dumps({"status": "out_of_sync", "mismatches": mismatches}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "check",
                "instructions_chars": len(expected_instructions),
                "limit": CHATGPT_CHAR_LIMIT,
                "knowledge_count": len(expected_knowledge),
                "plugin_manifest_version": manifest["version"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def run_build(
    *,
    plugin_zip: Path | None = None,
    suite_plugin_zip: Path | None = None,
    suite_root: Path | None = None,
) -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)

    expected_knowledge = collect_expected_knowledge()
    if len(expected_knowledge) > CHATGPT_KNOWLEDGE_LIMIT:
        raise SystemExit(
            f"Error: {len(expected_knowledge)} knowledge files exceed ChatGPT Project/Plugin upload limit ({CHATGPT_KNOWLEDGE_LIMIT})!"
        )
    copied: list[str] = []
    for name, src_path in expected_knowledge.items():
        dest = KNOWLEDGE_DIR / name
        shutil.copy2(src_path, dest)
        copied.append(name)

    instructions = build_instructions(copied)
    char_count = len(instructions)
    if char_count > CHATGPT_CHAR_LIMIT:
        raise SystemExit(
            f"Error: ChatGPT instructions are {char_count} chars (> {CHATGPT_CHAR_LIMIT} ChatGPT limit)!"
        )

    PROJECT_INSTRUCTIONS_PATH.write_text(instructions, encoding="utf-8", newline="\n")
    LEGACY_CUSTOM_GPT_PATH.write_text(instructions, encoding="utf-8", newline="\n")

    deepseek_prompt = build_deepseek_domestic_prompt(copied)
    DEEPSEEK_PROMPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEEPSEEK_PROMPT_PATH.write_text(deepseek_prompt, encoding="utf-8", newline="\n")

    payload: dict[str, Any] = {
        "status": "ok",
        "mode": "build",
        "project_instructions_path": str(PROJECT_INSTRUCTIONS_PATH),
        "instructions_path": str(LEGACY_CUSTOM_GPT_PATH),
        "instructions_chars": char_count,
        "limit": CHATGPT_CHAR_LIMIT,
        "deepseek_prompt_path": str(DEEPSEEK_PROMPT_PATH),
        "deepseek_prompt_chars": len(deepseek_prompt),
        "knowledge_dir": str(KNOWLEDGE_DIR),
        "knowledge_count": len(copied),
        "knowledge_files": copied,
    }
    if plugin_zip is not None:
        payload["plugin_zip"] = build_plugin_zip(plugin_zip, expected_knowledge)
    if suite_plugin_zip is not None:
        resolved_suite_root = (suite_root or SKILL_ROOT.parent).expanduser().resolve()
        payload["suite_plugin_zip"] = build_suite_plugin_zip(
            suite_plugin_zip,
            expected_knowledge,
            resolved_suite_root,
        )

    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main() -> None:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="Build or verify ChatGPT Projects/Plugins & Domestic bundles from SKILL.md SSOT."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify chatgpt-dist matches SKILL.md and references/ without modifying files.",
    )
    parser.add_argument(
        "--plugin-zip",
        nargs="?",
        const=str(DEFAULT_PLUGIN_ZIP_PATH),
        default=None,
        help=(
            "Also build a portable Agent Plugins 1.0 ZIP archive for ChatGPT Plugins -> Upload ZIP "
            f"(default: {DEFAULT_PLUGIN_ZIP_PATH.relative_to(SKILL_ROOT)})."
        ),
    )
    parser.add_argument(
        "--suite-plugin-zip",
        nargs="?",
        const=str(DEFAULT_SUITE_PLUGIN_ZIP_PATH),
        default=None,
        help=(
            "Build a unified multi-skill Agent Plugins 1.0 ZIP bundling research-lets-go + sibling "
            "Research Skill Suite repos (journal-presets, cite-guard, eq2word, tab2word) "
            f"(default: {DEFAULT_SUITE_PLUGIN_ZIP_PATH.relative_to(SKILL_ROOT)})."
        ),
    )
    parser.add_argument(
        "--suite-root",
        default="",
        help="Parent directory containing sibling suite repos when --suite-plugin-zip is used (default: parent of research-lets-go).",
    )
    args = parser.parse_args()
    if args.check:
        run_check()
    else:
        zip_path = Path(args.plugin_zip).expanduser().resolve() if args.plugin_zip else None
        suite_zip_path = Path(args.suite_plugin_zip).expanduser().resolve() if args.suite_plugin_zip else None
        suite_root_path = Path(args.suite_root).expanduser().resolve() if args.suite_root else None
        run_build(plugin_zip=zip_path, suite_plugin_zip=suite_zip_path, suite_root=suite_root_path)


if __name__ == "__main__":
    main()
