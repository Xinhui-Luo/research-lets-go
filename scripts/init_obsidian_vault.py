#!/usr/bin/env python3
"""Initialize a clean, beginner-friendly Research, Let's Go! (科研-现在就出发) Obsidian vault layout.

Separates:
  - 01_AI_Papers/  (AI-assisted 3-file paper bundles in Notes/<Stem>/, Domain MOCs, Concepts)
  - 02_My_Ideas/   (Human-owned idea bank: Inbox, Sparks, Questions)
  - 00_Dashboard/  (Native Obsidian Bases dashboards & welcome hub)
  - 99_Templates/  (Reusable manual templates)

Note: University college classification lives in YAML `school` properties and Skill lenses
only — we intentionally avoid cluttering the vault with nested college folders.

Safe and idempotent: never overwrites existing user files unless --force is passed.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FOLDERS = {
    "dashboard": "00_Dashboard",
    "ai_notes": "01_AI_Papers/Notes",
    "ai_domains": "01_AI_Papers/Domains",
    "ai_concepts": "01_AI_Papers/Concepts",
    "idea_inbox": "02_My_Ideas/Inbox",
    "idea_sparks": "02_My_Ideas/Sparks",
    "idea_questions": "02_My_Ideas/Questions",
    "templates": "99_Templates",
}


def load_config(vault_override: str | None) -> tuple[Path, dict[str, str]]:
    folders = dict(DEFAULT_FOLDERS)
    vault_str = vault_override or os.environ.get("RESEARCH_LETS_GO_VAULT")

    local_cfg = SKILL_ROOT / "obsidian.config.local.json"
    if local_cfg.exists():
        data = json.loads(local_cfg.read_text(encoding="utf-8"))
        if not vault_str:
            vault_str = data.get("vault_path")
        if isinstance(data.get("folders"), dict):
            folders.update(data["folders"])

    if not vault_str:
        raise SystemExit(
            "Error: No Obsidian vault path specified. Pass --vault <path>, "
            "set RESEARCH_LETS_GO_VAULT, or create obsidian.config.local.json."
        )
    return Path(vault_str).expanduser().resolve(), folders


def make_paper_dashboard_base(folders: dict[str, str]) -> str:
    notes_dir = folders["ai_notes"]
    return f'''filters:
  and:
    - file.inFolder("{notes_dir}")
    - file.ext == "md"
views:
  - type: table
    name: All Papers (Brief & Citations)
    filters:
      and:
        - doc_role == "brief"
    order:
      - file.name
      - year
      - school
      - domain
      - reading_priority
      - citekey
      - status
      - rating
      - notes_link
      - qa_link
      - date_read
  - type: table
    name: Deep Notes & Peer Review
    filters:
      and:
        - doc_role == "notes"
    order:
      - file.name
      - year
      - school
      - reviewer_decision
      - status
      - rating
      - brief_link
      - qa_link
  - type: table
    name: Advisor Q&A Prep
    filters:
      and:
        - doc_role == "advisor-qa"
    order:
      - file.name
      - year
      - school
      - status
      - brief_link
      - notes_link
      - date_read
'''


def make_ideas_dashboard_base(folders: dict[str, str]) -> str:
    sparks_dir = folders["idea_sparks"]
    questions_dir = folders["idea_questions"]
    inbox_dir = folders["idea_inbox"]
    return f'''filters:
  and:
    - file.ext == "md"
    - or:
        - file.inFolder("{sparks_dir}")
        - file.inFolder("{questions_dir}")
        - file.inFolder("{inbox_dir}")
views:
  - type: table
    name: All My Ideas
    order:
      - file.name
      - idea_type
      - status
      - domain
      - inspired_by
      - created
  - type: table
    name: Research Sparks
    filters:
      and:
        - file.inFolder("{sparks_dir}")
    order:
      - file.name
      - status
      - domain
      - inspired_by
      - created
  - type: table
    name: Advisor Questions
    filters:
      and:
        - file.inFolder("{questions_dir}")
    order:
      - file.name
      - status
      - domain
      - created
'''


def make_welcome_home(folders: dict[str, str]) -> str:
    return f"""---
title: "科研-现在就出发 Home（Research, Let's Go!）"
tags:
  - dashboard
  - research-lets-go
---

# 科研-现在就出发（Research, Let's Go!）

> [!tip] 双库隔离原则：AI 读的归 AI，你想的归你
> - **`01_AI_Papers/`（AI 论文阅读库）**：每篇论文在 `{folders['ai_notes']}/<论文简称>/` 下整齐存放 3 份互链文档：1 分钟简介与规范引用（`_Brief`）、深度精读与 8 维审稿审核（`_Notes`）、导师关键提问（`_AdvisorQA`）。学院分类记在 `school` 属性中直接在看板筛选，不建多层学院目录。
> - **`02_My_Ideas/`（我的想法库）**：个人原创思考主权区，存放闪念、研究点子和待请教导师的困惑，通过双链挂回触发灵感的论文。

## 快速看板（Obsidian 原生 Bases，零插件可用）

- [[Paper_Dashboard.base|AI 论文三视图看板（简介引用 / 精读审稿 / 导师问答）]]
- [[Ideas_Dashboard.base|我的想法与问题看板（Ideas Dashboard）]]

## 目录导航

| 区域 | 目录 | 职责 |
| :--- | :--- | :--- |
| 领域地图 | `{folders['ai_domains']}/` | 每个研究方向一张 MOC，读一篇自动追加一行三文档入口 |
| AI 论文包 | `{folders['ai_notes']}/<Stem>/` | 每篇论文一个小文件夹，装 `_Brief.md`、`_Notes.md`、`_AdvisorQA.md` |
| 核心概念卡 | `{folders['ai_concepts']}/` | 按需沉淀的跨论文高频概念 |
| 想法闪念盒 | `{folders['idea_inbox']}/` | 组会与日常阅读的原始念头 |
| 研究点子库 | `{folders['idea_sparks']}/` | 可验证的改进 Idea 与反例构想（反向双链回论文） |
| 待请教清单 | `{folders['idea_questions']}/` | 暂时卡壳的问题，见导师前直接打开 |
"""


IDEA_SPARK_TEMPLATE = """---
title: "用一个简洁标题概括你的点子"
idea_type: "spark"
status: "seed"
domain: "[[填写所属领域]]"
inspired_by:
  - "[[关联触发这篇灵感的论文笔记]]"
created: <% tp.date.now("YYYY-MM-DD") %>
tags:
  - my-idea
  - spark
---

# 💡 <点子标题>

> [!abstract] 一句话想法
> 如果把 …… 改成 / 结合 ……，或许能解决 …… 的痛点。

## 1. 触发背景（我为什么突然想到这个？）
- 读 [[论文名]] 时注意到它的一个短板 / 启发：……

## 2. 核心假设与初步做法
- 核心猜测：……
- 最小可验证思路（MVP）：……

## 3. 潜在风险与待查问题
- 导师可能会质疑的地方：……
- 下一步最小验证动作（查文献 / 跑 Toy 实验）：……
"""


QUESTION_TEMPLATE = """---
title: "待请教或待攻克的科研问题"
idea_type: "question"
status: "open"
domain: "[[填写所属领域]]"
inspired_by:
  - "[[关联论文或上下文]]"
created: <% tp.date.now("YYYY-MM-DD") %>
tags:
  - my-idea
  - question
---

# ❓ <问题描述>

## 1. 我卡在哪一步？
- 具体现象 / 公式 / 实验困惑：……

## 2. 我已经尝试过的理解或排查
- 我的初步猜测：……（带猜测问导师，比直接说“我不懂”好 10 倍）

## 3. 后续解答记录（问完导师或查清后补记）
- 结论：……
"""


DOMAIN_MOC_TEMPLATE = """---
title: "<领域名称> MOC"
type: "domain-moc"
school: "interdisciplinary"
tags:
  - domain-moc
  - ai-reading
---

# <领域名称> · 领域知识地图（Domain MOC）

> [!info] 领域一句话定位
> 这个方向主要在解决什么核心问题？经典权衡是什么？

## 核心论文演进表（科研-现在就出发 自动维护）

| 年份 | 论文三文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
<!-- PAPER-TABLE-END -->

---

<!-- USER-NOTES-START -->
## 我对这个领域的阶段性理解（手写保护区）

- 目前觉得最关键的 2–3 个痛点：
- 我想切入的潜在研究空白（Research Gap）：
"""


def write_if_needed(path: Path, content: str, force: bool) -> str:
    if path.exists() and not force:
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return "written"


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize Research, Let's Go! Obsidian vault structure.")
    parser.add_argument("--vault", help="Absolute path to the Obsidian vault.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite starter dashboard and template files if they already exist.",
    )
    args = parser.parse_args()

    vault_path, folders = load_config(args.vault)
    vault_path.mkdir(parents=True, exist_ok=True)

    created_dirs = []
    for rel in folders.values():
        target_dir = vault_path / rel
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            created_dirs.append(rel)

    starter_files = {
        vault_path / folders["dashboard"] / "Welcome_Home.md": make_welcome_home(folders),
        vault_path / folders["dashboard"] / "Paper_Dashboard.base": make_paper_dashboard_base(folders),
        vault_path / folders["dashboard"] / "Ideas_Dashboard.base": make_ideas_dashboard_base(folders),
        vault_path / folders["templates"] / "Idea_Spark_Template.md": IDEA_SPARK_TEMPLATE,
        vault_path / folders["templates"] / "Research_Question_Template.md": QUESTION_TEMPLATE,
        vault_path / folders["templates"] / "Domain_MOC_Template.md": DOMAIN_MOC_TEMPLATE,
    }

    written = []
    skipped = []
    for file_path, content in starter_files.items():
        status = write_if_needed(file_path, content, args.force)
        rel_path = str(file_path.relative_to(vault_path))
        if status == "written":
            written.append(rel_path)
        else:
            skipped.append(rel_path)

    result = {
        "vault": str(vault_path),
        "created_dirs": created_dirs,
        "written_files": written,
        "skipped_files": skipped,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
