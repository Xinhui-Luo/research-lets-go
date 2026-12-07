#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build or verify the ChatGPT Custom GPT / Projects bundle directly from SKILL.md SSOT.

Single Source of Truth design:
  - Extracts the exact <!-- SHARED-CORE-START --> ... <!-- SHARED-CORE-END --> block
    from SKILL.md verbatim (converting relative ./references/... links into flat
    Knowledge filenames) so local Agents and ChatGPT can NEVER drift out of sync.
  - Copies all references/*.md into adapters/gpt/chatgpt-dist/knowledge/ (13 core files,
    well within ChatGPT's 20-file Knowledge limit with ample room for future expansion).
  - Use `--check` in CI to assert zero drift between SKILL.md / references/ and
    adapters/gpt/chatgpt-dist/.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"
DIST_DIR = SKILL_ROOT / "adapters" / "gpt" / "chatgpt-dist"
KNOWLEDGE_DIR = DIST_DIR / "knowledge"
DEEPSEEK_PROMPT_PATH = SKILL_ROOT / "adapters" / "deepseek-harness" / "DEEPSEEK_SYSTEM_PROMPT.md"

SHARED_START = "<!-- SHARED-CORE-START -->"
SHARED_END = "<!-- SHARED-CORE-END -->"
CHATGPT_CHAR_LIMIT = 8000
CHATGPT_KNOWLEDGE_LIMIT = 20


def extract_shared_core(skill_text: str) -> str:
    if SHARED_START not in skill_text or SHARED_END not in skill_text:
        raise SystemExit(
            f"Error: SKILL.md must contain both {SHARED_START} and {SHARED_END} markers."
        )
    after_start = skill_text.split(SHARED_START, 1)[1]
    core = after_start.split(SHARED_END, 1)[0].strip()
    if not core:
        raise SystemExit("Error: Extracted SHARED-CORE block from SKILL.md is empty.")

    # Convert local relative reference links to flat ChatGPT Knowledge filenames
    core = re.sub(
        r"\[([^\]]+)\]\(\./references/([^)]+)\)",
        r"\1（知识库 `\2`）",
        core,
    )
    return core


def build_instructions(knowledge_names: list[str]) -> str:
    shared_core = extract_shared_core(SKILL_MD.read_text(encoding="utf-8"))
    kb_list = "、".join(f"`{name}`" for name in sorted(knowledge_names))

    text = f"""# 科研-现在就出发（Research, Let's Go!）— ChatGPT 适配指令

> 本指令核心规则直接从仓库真源 `SKILL.md` 自动抽取，与本地 DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / Codex 端严格一致。

{shared_core}

---

## 五、ChatGPT 网页端交付与 Obsidian 手动落盘规则

1. **先查知识库再作答**：按需查阅已上传的 {kb_list}。若用户仅针对单点细节提问（某个公式、图表或局部概念），直接带原文锚点 `[Sec/Tab/Eq]` 简明作答，不套用整篇精读模板。
2. **Stage 1 找文献（开启 Web Search 跑四步漏斗）**：先跑首轮探针将初步中文方向映射为标准英文术语群（剥离“一区/顶刊”等修饰词），\
再按概念块分 ⚔️ 大将军（综述/主线）与 🎭 显眼包（局限分析 / 拆开组合点子查先例与同构威胁）检索，对核心种子做 1-hop 引文追踪，\
最后由 🦸 superhero 核验真实 DOI/arXiv、剔除无关噪音与无据条目；输出可直接粘贴进 `01_AI_Papers/Domains/<Domain>.md` 的候选队列表格行、\
🦊 老狐狸 3 步建议阅读顺序及可选 WOS/知网专业检索式。
3. **Stage 2/3 严格按需输出独立 `markdown` 代码块**：速览仅出 `<Stem>_Brief.md`；精读仅出 `<Stem>_Notes.md`；组会仅出 `<Stem>_AdvisorQA.md`；\
跨专业高频概念按需附 `Concepts/<Slug>.md`；**仅用户明确要求完整精读/三件套时**才依次输出 3 个代码块（开启 Code Interpreter 时可打包下载）。
4. **写前自检 YAML、身份与文风结构**：每个文档代码块顶部必须带合法 YAML Frontmatter（含 `doi`、`arxiv_id`、`input_scope`；含冒号字符串加双引号；\
`year`/`rating` 为纯数字；`input_scope: "abstract-only"` 时 `reviewer_decision` 必须为 `"Deferred (Abstract-Only)"` 或 `""`），\
并对照 `humanizer-style.md` 黄金标杆自检文风与必选表格；文末附 2 行 Obsidian 保存路径（同名不同 DOI/arXiv 提醒加 `-arxiv-<ID>` 或 `-doi-<hash>` 防覆盖串笔记）及对应领域 MOC 行。
5. **Stage 4 跨论文立题 & 日常科研管家（日结 / 周复盘 / 课题记忆）**：
   - 用户粘贴多篇 `_Notes.md` 时，输出横向对比矩阵 + `E0` 量级判定与 2–3 天证伪探针立题提案（提示存入 `02_My_Ideas/Sparks/`）；
   - 用户提出「总结今天日结 / 做本周复盘 / 建立课题记忆」时，按 `daily-log-and-vault.md` 输出独立代码块，\
提示保存至 `03_Daily_Logs/YYYY-MM-DD 主题.md`、`03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md` 或 `00_Dashboard/Research_Memory.md`，\
**并在回复正文中明确写出本周核心进展摘要与保存路径提示**。
"""
    return text.strip() + "\n"


def build_deepseek_domestic_prompt(knowledge_names: list[str]) -> str:
    """Build a dedicated, SSOT-synced system prompt for DeepSeek / Kimi / Qwen / Cherry Studio / Chatbox."""
    shared_core = extract_shared_core(SKILL_MD.read_text(encoding="utf-8"))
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
   - Stage 2/3 按需输出独立 `markdown` 代码块（顶部带严格合规 YAML Frontmatter，`status` 遵循 `skimmed -> deep-read -> cited / dropped`），文末附 2 行本地 Obsidian 保存路径与 `Domains/<领域>.md` 更新提示。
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
            f"Error: {len(expected_knowledge)} knowledge files exceed ChatGPT Custom GPT limit ({CHATGPT_KNOWLEDGE_LIMIT})!"
        )

    expected_instructions = build_instructions(sorted(expected_knowledge))
    if len(expected_instructions) > CHATGPT_CHAR_LIMIT:
        raise SystemExit(
            f"Error: Generated instructions are {len(expected_instructions)} chars (> {CHATGPT_CHAR_LIMIT})."
        )
    expected_deepseek = build_deepseek_domestic_prompt(sorted(expected_knowledge))

    inst_path = DIST_DIR / "CUSTOM_GPT_INSTRUCTIONS.md"
    mismatches: list[str] = []
    if not inst_path.exists() or inst_path.read_text(encoding="utf-8") != expected_instructions:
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
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def run_build() -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    KNOWLEDGE_DIR.mkdir(parents=True, exist_ok=True)

    expected_knowledge = collect_expected_knowledge()
    if len(expected_knowledge) > CHATGPT_KNOWLEDGE_LIMIT:
        raise SystemExit(
            f"Error: {len(expected_knowledge)} knowledge files exceed ChatGPT Custom GPT limit ({CHATGPT_KNOWLEDGE_LIMIT})!"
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
            f"Error: CUSTOM_GPT_INSTRUCTIONS.md is {char_count} chars (> {CHATGPT_CHAR_LIMIT} ChatGPT limit)!"
        )

    inst_path = DIST_DIR / "CUSTOM_GPT_INSTRUCTIONS.md"
    inst_path.write_text(instructions, encoding="utf-8", newline="\n")

    deepseek_prompt = build_deepseek_domestic_prompt(copied)
    DEEPSEEK_PROMPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEEPSEEK_PROMPT_PATH.write_text(deepseek_prompt, encoding="utf-8", newline="\n")

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "build",
                "instructions_path": str(inst_path),
                "instructions_chars": char_count,
                "limit": CHATGPT_CHAR_LIMIT,
                "deepseek_prompt_path": str(DEEPSEEK_PROMPT_PATH),
                "deepseek_prompt_chars": len(deepseek_prompt),
                "knowledge_dir": str(KNOWLEDGE_DIR),
                "knowledge_files": copied,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main() -> None:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Build or verify ChatGPT bundle from SKILL.md SSOT.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify chatgpt-dist matches SKILL.md and references/ without modifying files.",
    )
    args = parser.parse_args()
    if args.check:
        run_check()
    else:
        run_build()


if __name__ == "__main__":
    main()
