#!/usr/bin/env python3
"""Build or verify the ChatGPT Custom GPT / Projects bundle directly from SKILL.md SSOT.

Single Source of Truth design:
  - Extracts the exact <!-- SHARED-CORE-START --> ... <!-- SHARED-CORE-END --> block
    from SKILL.md verbatim (converting relative ./references/... links into flat
    Knowledge filenames) so local Agents and ChatGPT can NEVER drift out of sync.
  - Copies all references/*.md and references/disciplines/*.md (except _TEMPLATE.md)
    into adapters/gpt/chatgpt-dist/knowledge/.
  - Use `--check` in CI to assert zero drift between SKILL.md / references/ and
    adapters/gpt/chatgpt-dist/.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = SKILL_ROOT / "SKILL.md"
DIST_DIR = SKILL_ROOT / "adapters" / "gpt" / "chatgpt-dist"
KNOWLEDGE_DIR = DIST_DIR / "knowledge"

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
        r"\[([^\]]+)\]\(\./references/disciplines/([^)]+)\)",
        r"\1（知识库 `discipline-\2`）",
        core,
    )
    core = re.sub(
        r"\[([^\]]+)\]\(\./references/([^)]+)\)",
        r"\1（知识库 `\2`）",
        core,
    )
    return core


def build_instructions(discipline_files: list[Path]) -> str:
    shared_core = extract_shared_core(SKILL_MD.read_text(encoding="utf-8"))
    school_list = ", ".join(
        f"`discipline-{p.name}`" for p in sorted(discipline_files) if not p.name.startswith("_")
    )

    text = f"""# 科研-现在就出发（Research, Let's Go!）— ChatGPT 适配指令

> 本指令核心规则直接从仓库真源 `SKILL.md` 自动抽取，与本地 Antigravity / Claude Code / Codex 端严格一致。

{shared_core}

---

## 五、ChatGPT 网页端交付与 Obsidian 手动落盘规则

1. **先查知识库再作答**：按需查阅已上传的 `daily-log-and-vault.md`、`literature-search.md`、`cross-paper-ideation.md`、`reading-workflow.md`、`obsidian-format.md`、`supervisor-mindset.md`、`humanizer-style.md`、`agents-roster.md`、`advisor-qa-playbook.md`、`discipline-_INDEX.md` 以及对应学院透镜（{school_list}）。
2. **Stage 1 找文献（开启 Web Search 跑四步漏斗）**：先跑首轮探针把用户的模糊中文方向映射成精确英文术语群（剥离“一区/顶刊”等修饰词），再按概念块分 ⚔️ 大将军（综述/主线）与 🎭 显眼包（局限批评 / 拆开组合点子查先例与同构威胁）检索，对核心种子做 1-hop 引文追踪，最后由 🦸 superhero 核验真实 DOI/arXiv、剔除无关噪音与灰区；输出可直接粘贴进 `01_AI_Papers/Domains/<Domain>.md` 的候选队列表格行、🦊 老狐狸 3 步先读路线及可选 WOS/知网专业检索式。
3. **Stage 2/3 严格按需输出独立 `markdown` 代码块**：速览仅出 `<Stem>_Brief.md`；精读仅出 `<Stem>_Notes.md`；组会仅出 `<Stem>_AdvisorQA.md`；**仅用户明确要求完整精读/三件套时**才依次输出 3 个代码块（开启 Code Interpreter 时可顺手打包下载）。
4. **写前自检 YAML 与论文身份**：每个文档代码块顶部必须带合法 YAML Frontmatter（含 `doi`、`arxiv_id`、`input_scope`；含冒号字符串加双引号；`year`/`rating` 为纯数字；`input_scope: "abstract-only"` 时 `reviewer_decision` 必须为 `"Deferred (Abstract-Only)"` 或 `""`）；文末附 2 行 Obsidian 保存路径（同名不同 DOI/arXiv 提醒加 `-arxiv-<ID>` 或 `-doi-<hash>` 防覆盖串笔记）及对应领域 MOC 行。
5. **Stage 4 跨论文立题 & 日常科研管家（日结 / 周复盘 / 课题记忆）**：
   - 用户粘贴多篇 `_Notes.md` 时，输出横向对比矩阵 + `E0` 量级判定与 2–3 天证伪探针立题提案（提示存入 `02_My_Ideas/Sparks/`）；
   - 用户说「总结今天日结 / 做本周复盘 / 建立课题记忆」时，按 `daily-log-and-vault.md` 输出独立代码块，提示保存至 `03_Daily_Logs/YYYY-MM-DD 主题.md`、`03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md` 或 `00_Dashboard/Research_Memory.md`，**并在回复正文中明确写出本周核心进展摘要与保存路径提示**。
"""
    return text.strip() + "\n"


def collect_expected_knowledge() -> dict[str, Path]:
    ref_dir = SKILL_ROOT / "references"
    expected: dict[str, Path] = {}
    for md_file in sorted(ref_dir.glob("*.md")):
        expected[md_file.name] = md_file
    disc_dir = ref_dir / "disciplines"
    for md_file in sorted(disc_dir.glob("*.md")):
        if md_file.name == "_TEMPLATE.md":
            continue
        expected[f"discipline-{md_file.name}"] = md_file
    return expected


def run_check() -> None:
    disc_files = sorted((SKILL_ROOT / "references" / "disciplines").glob("*.md"))
    expected_instructions = build_instructions(disc_files)
    if len(expected_instructions) > CHATGPT_CHAR_LIMIT:
        raise SystemExit(
            f"Error: Generated instructions are {len(expected_instructions)} chars (> {CHATGPT_CHAR_LIMIT})."
        )

    inst_path = DIST_DIR / "CUSTOM_GPT_INSTRUCTIONS.md"
    mismatches: list[str] = []
    if not inst_path.exists() or inst_path.read_text(encoding="utf-8") != expected_instructions:
        mismatches.append("CUSTOM_GPT_INSTRUCTIONS.md is missing or out of sync with SKILL.md")

    expected_knowledge = collect_expected_knowledge()
    if len(expected_knowledge) > CHATGPT_KNOWLEDGE_LIMIT:
        raise SystemExit(
            f"Error: {len(expected_knowledge)} knowledge files exceed ChatGPT Custom GPT limit ({CHATGPT_KNOWLEDGE_LIMIT})!"
        )
    actual_names = {p.name for p in KNOWLEDGE_DIR.glob("*.md")} if KNOWLEDGE_DIR.exists() else set()
    if actual_names != set(expected_knowledge):
        missing = sorted(set(expected_knowledge) - actual_names)
        extra = sorted(actual_names - set(expected_knowledge))
        mismatches.append(f"knowledge/ file set mismatch: missing={missing}, extra={extra}")
    else:
        for name, src_path in expected_knowledge.items():
            dest_path = KNOWLEDGE_DIR / name
            if dest_path.read_bytes() != src_path.read_bytes():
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

    disc_files = sorted((SKILL_ROOT / "references" / "disciplines").glob("*.md"))
    instructions = build_instructions(disc_files)
    char_count = len(instructions)
    if char_count > CHATGPT_CHAR_LIMIT:
        raise SystemExit(
            f"Error: CUSTOM_GPT_INSTRUCTIONS.md is {char_count} chars (> {CHATGPT_CHAR_LIMIT} ChatGPT limit)!"
        )

    inst_path = DIST_DIR / "CUSTOM_GPT_INSTRUCTIONS.md"
    inst_path.write_text(instructions, encoding="utf-8")

    print(
        json.dumps(
            {
                "status": "ok",
                "mode": "build",
                "instructions_path": str(inst_path),
                "instructions_chars": char_count,
                "limit": CHATGPT_CHAR_LIMIT,
                "knowledge_dir": str(KNOWLEDGE_DIR),
                "knowledge_files": copied,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> None:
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
