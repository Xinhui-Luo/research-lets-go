#!/usr/bin/env python3
"""Initialize a clean, beginner-friendly Research, Let's Go! (科研-现在就出发) Obsidian vault layout.

"一区冲刺 · 科研工作台" (Top-Tier / Q1-Bound Research Workbench — 1 Hub + 3 Core Libraries):
  - 00_Dashboard/  (Central Hub: Welcome_Home.md, Research_Memory.md, and 3 native Bases dashboards)
  - 01_AI_Papers/  (Core Library 1 — Literature: README guide, Notes/<Stem>/, Domain MOCs, Concepts)
  - 02_My_Ideas/   (Core Library 2 — Original Ideas: README guide, Inbox, Sparks, Questions)
  - 03_Daily_Logs/ (Core Library 3 — Daily Progress: README guide, `YYYY-MM-DD 主题.md` & `YYYY-Wxx` reviews)
  - 99_Templates/  (Manual Templates: README guide + 6 zero-plugin core `{{date}}` templates)

Safe and idempotent:
  - Never overwrites existing files unless --force is passed.
  - `Research_Memory.md` is NEVER overwritten even with --force once created, protecting user memory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FOLDERS = {
    "dashboard": "00_Dashboard",
    "ai_notes": "01_AI_Papers/Notes",
    "ai_domains": "01_AI_Papers/Domains",
    "ai_concepts": "01_AI_Papers/Concepts",
    "idea_inbox": "02_My_Ideas/Inbox",
    "idea_sparks": "02_My_Ideas/Sparks",
    "idea_questions": "02_My_Ideas/Questions",
    "daily_logs": "03_Daily_Logs",
    "templates": "99_Templates",
}


def load_config(vault_override: str | None, config_override: str | None = None) -> tuple[Path, dict[str, str], Path]:
    folders = dict(DEFAULT_FOLDERS)
    vault_str = vault_override or os.environ.get("RESEARCH_LETS_GO_VAULT")

    local_cfg = Path(config_override).expanduser().resolve() if config_override else (SKILL_ROOT / "obsidian.config.local.json")
    if local_cfg.exists():
        data = json.loads(local_cfg.read_text(encoding="utf-8"))
        if not vault_str:
            vault_str = data.get("vault_path")
        if isinstance(data.get("folders"), dict):
            folders.update(data["folders"])

    if not vault_str:
        raise SystemExit(
            "Error: No Obsidian vault path specified. Pass --vault <path> [--save-config], "
            "set RESEARCH_LETS_GO_VAULT, or create obsidian.config.local.json."
        )
    return Path(vault_str).expanduser().resolve(), folders, local_cfg


def make_paper_dashboard_base(folders: dict[str, str]) -> str:
    notes_dir = folders["ai_notes"]
    concepts_dir = folders["ai_concepts"]
    return f'''filters:
  and:
    - file.ext == "md"
    - or:
        - file.inFolder("{notes_dir}")
        - file.inFolder("{concepts_dir}")
views:
  - type: table
    name: All Papers (Brief & Citations)
    filters:
      and:
        - doc_role == "brief"
    order:
      - file.name
      - title
      - year
      - domain
      - reading_priority
      - citekey
      - status
      - rating
      - pdf_file
      - zotero_key
      - zotero_uri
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
      - title
      - year
      - domain
      - reading_priority
      - reviewer_decision
      - status
      - rating
      - pdf_file
      - zotero_key
      - zotero_uri
      - brief_link
      - qa_link
      - date_read
  - type: table
    name: Advisor Q&A Prep
    filters:
      and:
        - doc_role == "advisor-qa"
    order:
      - file.name
      - year
      - domain
      - status
      - brief_link
      - notes_link
      - date_read
  - type: table
    name: Concept Hover-Dictionary
    filters:
      and:
        - type == "concept"
    order:
      - file.name
      - title
      - aliases
      - prior_background
      - domain
      - seen_in
      - created
'''


def make_ideas_dashboard_base(folders: dict[str, str]) -> str:
    sparks_dir = folders["idea_sparks"]
    questions_dir = folders["idea_questions"]
    inbox_dir = folders["idea_inbox"]
    return f'''filters:
  and:
    - file.ext == "md"
    - type != "folder-guide"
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
        - idea_type != "baseline-spec"
    order:
      - file.name
      - status
      - domain
      - inspired_by
      - created
  - type: table
    name: L0 Baseline Specs
    filters:
      and:
        - idea_type == "baseline-spec"
    order:
      - file.name
      - data_paradigm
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


def make_worklog_dashboard_base(folders: dict[str, str]) -> str:
    daily_dir = folders["daily_logs"]
    return f'''filters:
  and:
    - file.inFolder("{daily_dir}")
    - file.ext == "md"
    - or:
        - log_type == "daily"
        - log_type == "weekly"
views:
  - type: table
    name: Daily Research Logs
    filters:
      and:
        - log_type == "daily"
    order:
      - date
      - file.name
      - project
      - domain
      - related_papers
      - related_ideas
  - type: table
    name: Weekly Reviews
    filters:
      and:
        - log_type == "weekly"
    order:
      - week
      - date
      - file.name
  - type: table
    name: All Logs & Summaries
    order:
      - file.name
      - log_type
      - date
      - project
'''


def make_welcome_home(folders: dict[str, str]) -> str:
    return f"""---
title: "科研-现在就出发 · 一区冲刺工作台（Welcome Home）"
tags:
  - dashboard
  - research-lets-go
---

# 科研-现在就出发 · 一区冲刺工作台

> [!tip] 开箱大吉：祝早日定题、实验全绿、篇篇中一区 / 顶会 Oral！
> 这是一套**零第三方插件即可开箱运行**的「一中枢 · 三核心库」科研工作台，配套 Agent Skill **`research-lets-go`（科研-现在就出发）** 使用（兼容 DeepSeek Harness、Kimi Code、ZCode、Antigravity、Claude Code、Codex CLI 与 ChatGPT）。
> 它把科研前半程最卡人的四件事彻底串成闭环：**找准文献 → 看清证据与归因 → 扛住导师组会追问 → 把每天的推进和闪念酿成自己的顶刊立题**。

> [!example] 第一次用？按这「3 步冷启动」5 分钟跑顺（不用先背全部功能）
> 1. **第 1 步（30 秒建课题记忆）**：对 AI 说 `帮我建立课题记忆：我的方向是【……】，前置背景是【……】，平台约束是【……】`（写进 [[Research_Memory]]，后续读论文自动打 A/B/C 优先级）；
> 2. **第 2 步（1 分钟速览第 1 篇论文）**：把导师给的第一篇 PDF 发给 AI，生成轻量 `_Brief.md`（状态自动标 `skimmed`），看一眼学术定位与 A/B/C 建议；
> 3. **第 3 步（按结论三选一深入）**：评为 `A` 级核心文献 → **展开精读归因（升为 `deep-read`）**；被导师嫌“太复杂” → **逆向降维生成《L0 底层最小仿真规格书》**；还没选准论文 → **跑四步漏斗找文献入待读队列**。

---

## 一、快速入口：一中枢 · 三核心库

### 1. 总控中枢（`{folders['dashboard']}/`）
- **[[Research_Memory|我的课题主线与约束记忆（先点这里填 3 行！）]]** — 记下你的研究方向、算力/实验硬约束与已排除的死胡同；填好激活后，AI 找文献、自动打 **A/B/C 精读优先级**、写日结都会先对齐它，告别每次重讲背景。
- **[[Paper_Dashboard.base|AI 论文四视图看板]]** — 按研究领域、精读优先级、审稿结论筛查全部已读论文与跨专业悬停概念卡（零插件默认工作台；如需带侧边栏筛选、站内正文预览与可视化「自定义」抽屉的交互式双栏控制台，可选将仓库 `extras/paper-console/Paper_Console.md` 复制到本目录并启用 Dataview 插件的 JavaScript Queries；如需带 8 位出发伙伴透明像素山海画卷与随手灵感速记的柔和首页启动台，亦可选复制 `extras/departure-home/Departure_Home.md` 到本目录）。
- **[[Ideas_Dashboard.base|我的原创想法与待问问题看板]]** — 集中管理闪念、立题卡与组会待请教问题。
- **[[WorkLog_Dashboard.base|每日科研推进与周复盘台账]]** — 按日期与项目回看每天推进了什么、每周产出了什么。

### 2. 三大核心库与模板区（每个目录内均附详细 `README` 指南）

| 板块定位 | 所在目录 | 这里放什么 | 详细指南与模板入口 |
| :--- | :--- | :--- | :--- |
| **核心库一 · 他山之石**<br/>（别人做了什么） | `01_AI_Papers/` | 领域知识地图（含 Stage 1 待读候选队列）、单篇论文速览/精读/组会问答包、核心概念卡 | [[README_论文阅读库指南]]<br/>模板：[[Domain_MOC_Template]] |
| **核心库二 · 原创主权**<br/>（我可以做什么） | `02_My_Ideas/` | 一句话零负担闪念（`Inbox`）、带先例排雷与 `E0` 量级估算的立题卡（`Sparks`）、待问导师困惑（`Questions`） | [[README_我的想法库指南]]<br/>模板：[[Idea_Spark_Template]] · [[Research_Question_Template]] |
| **核心库三 · 每日脚印**<br/>（我今天推进了什么） | `{folders['daily_logs']}/` | 对话即归档的 `YYYY-MM-DD 主题.md` 日结三问 ＋ 周末自动汇总的 `YYYY-Wxx 周复盘与周报草稿.md` | [[README_每日工作与周复盘指南]]<br/>模板：[[Daily_Work_Log_Template]] |
| **手动模板工具箱** | `{folders['templates']}/` | 供你在 Obsidian 内手动新建卡片时一键套用的 6 份原生模板（AI 自动脚本不依赖此目录） | [[README_模板使用指南]] |

---

## 二、这个 Skill 怎么帮你做科研？（核心能力与 8 位搭子）

### 1. 四大看家本领
1. **「贡献 → 方法 → 证据」三联溯源与归因审计**：不写水词摘要，把作者声称的每条贡献直接拉线到方法模块与消融实验；没剥离大底座或外围工程红利的涨点直接标**「归因未验证」**。
2. **四步漏斗找文献，零容忍假引用**：从模糊中文方向出发，先跑 `probe` 锚定英文学术真名 → 双路概念块检索 → 种子论文双向引文滚雪球 → 四源去重验真（查无实据的灰区一律剔除），还可一键导出**知网专业检索 / Web of Science** 检索式。
3. **按需供给 + 仅摘要硬护栏**：平时默认只出轻量 `_Brief.md`（不强塞长文）；只有摘要时只拆「作者声称主张」与「待全文核查清单」，**强制暂缓审稿打分**；同名不同 DOI/arXiv 论文自动分流目录，**绝不覆盖正文、绝不串用手写笔记**。
4. **对话即归档日结 + 周末 10 分钟出周报**：白天正常跟 AI 推导、调参、读文献，收工前一句话自动生成 `YYYY-MM-DD 主题.md`，周末一句话汇总成周报草稿存入库内并在对话框向你汇报。

### 2. 你的 8 位科研协作角色（单轮仅按需调度最对口的 2–3 位）

| 角色代号 | 职能定位与审视专长 | 适用直接点名的场景 |
| :--- | :--- | :--- |
| **🦊 老狐狸** | 资深导师 · 学术定性与可行性把关 | 界定论文真实贡献类型、规划文献研读顺序、开展 F1–F10 立题风险评估 |
| **👨‍🍳 掌勺大厨** | 顶刊主审稿人 · 方法与实验质量审查 | 按目标期刊标准划分 `CRITICAL/MAJOR/MINOR` 核心缺陷、设计 Rebuttal 补充方案、预审个人初稿 |
| **🦸 superhero** | 逻辑与数据核验官 · 证据与归因审计 | 多源核验文献真伪、推导关键公式、复核表格数据、审查归因完备性、把关日结状态界定 |
| **⚔️ 大将军** | 文献脉络先锋 · 速览与规范引文 | 检索领域综述与代表作、输出结构化学术概览、生成 BibTeX/国标/IEEE 标准引文 |
| **🦊 小狐狸** | 概念映射与答辩策略官 · 同构解析与应答组织 | 提炼陌生机制输入输出定义、建立前置学科同构映射、解析组会提问意图与应答结构 |
| **🎭 显眼包** | 立题拓展与反例分析师 · 五维差距定位 | 拆解组合设想核查先例、开展五维基线诊断、设计 `E0` 量级估算与 2–3 天最小证伪实验 |
| **🐋 鲸鱼** | 概念辨析与答辩避坑官 · 误区预警 | 界定跨学科类比适用边界、辨析同名异义术语、提示组会汇报中的常见失当表述 |
| **🥫 午餐肉** | 前置知识核查官 · 跨专业阅读衔接 | 识别正文中省略的前置假设与阅读断层、梳理最小前置知识清单、归档待请教问题 |

---

## 三、常用指令速查

1. **初始化课题记忆**（激活后读论文自动给出 A/B/C 优先级；跨专业研究者补充前置学科背景后，自动启用「前置学科同构映射 + 悬停词典」）：
   > `帮我建立课题记忆：我的前置学科背景是【机械工程/自动控制/通信工程等】，当前研究方向是【填写当前方向】，实验与算力约束是【填写约束】。`
2. **初步方向文献调研与先例核查**：
   > `用 research-lets-go 帮我调研【研究方向或设想】：兼顾主线综述与局限分析，核验通过后写入 Obsidian 领域待读队列，并给出建议阅读顺序。`
3. **按需研读单篇论文**（可指定 `速览` / `精读` / `组会准备` / `完整精读三件套`）：
   > `用 research-lets-go 精读 /path/to/paper.pdf，重点完成贡献-方法-证据归因审计并存入 Obsidian。`
4. **组会前模拟提问演练**：
   > `模拟导师`（单题递进交互，支持切换：权威审慎型 / 精准建设型 / 温和启发式 / 严厉审视型）
5. **跨多篇已读论文提炼研究缺口与立题方案**：
   > `基于我 Obsidian 库里【领域名】已读论文做跨论文横向对比，提炼 1–2 个包含 E0 量级判定和最小证伪实验的立题方向。`
6. **每日科研进展归档 & 周末复盘体检**：
   > - 日结：`将今天推进的研究内容整理为今日科研日结，存入 Obsidian。`
   > - 周结：`生成本周科研复盘与知识库健康体检，周复盘存入库内并在对话框告知摘要。`
"""


def make_papers_readme(folders: dict[str, str]) -> str:
    return f"""---
title: "AI 论文阅读库使用指南（01_AI_Papers）"
type: "folder-guide"
tags:
  - folder-guide
  - ai-reading
---

# AI 论文阅读库使用指南（他山之石：别人做了什么）

这里存放所有经 `research-lets-go` 核验检索、速览、精读与组会准备沉淀下来的文献资产。核心目标是帮你看清**「别人到底做到了哪一步、结论有多少真实证据支撑、我写论文时该怎么准确引用它」**。

---

## 一、本区三个子目录分别放什么？

1. **`{folders['ai_domains']}/`（领域知识地图 MOC）**
   - 每个研究方向自动维护一张 `<Domain>.md` 地图，内含上下两张表：
     - **上方「核心论文演进表」**：你已经速览或精读过的论文，自动挂齐 `简介 · 精读 · 导师QA` 双链入口与审稿定性；
     - **下方「待读候选文献队列」**：Stage 1 找文献时通过四源 API 验真入队的待读清单（绝不在 `Notes/` 里建未读空壳文件污染看板）。
2. **`{folders['ai_notes']}/<YYYY-FirstAuthor-ShortTitle>/`（单篇论文文件夹）**
   - 每篇读过的论文独占一个子文件夹，**按需生成 1–3 份互链笔记**（不强塞全套）：
     - `<Stem>_Brief.md`：1 分钟概览 ＋ 🦊 老狐狸一眼定性 ＋ 条件式 A/B/C 评级 ＋ 规范引用（BibTeX / 国标 / IEEE / APA）；
     - `<Stem>_Notes.md`：以「贡献 → 方法 → 证据」三联溯源与归因审计为核心的方法拆解、`CRITICAL/MAJOR/MINOR` 模拟审稿与五维立题启发；
     - `<Stem>_AdvisorQA.md`：9 类学术质询折叠自测框 ＋ 递进追问预演 ＋ 组会临场应对策略。
3. **`{folders['ai_concepts']}/`（跨专业悬停术语词典 · ScholarPhi 风格概念卡）**
   - 当在 `Research_Memory.md` 中填写了 `prior_background`（前置学科背景）或在对话中说明跨专业阅读需求时，每篇论文精选 **2–4 个高频核心领域概念**存入本目录，并在论文笔记正文中自动添加 `[[双链]]`；
   - **原生鼠标悬停查阅（零插件）**：在 Obsidian 阅读笔记时，将鼠标悬停于链接词条即可在浮窗内查看**「核心机制输入输出界定 ＋ 前置学科同构映射 ＋ 类比适用边界与同名异义辨析」**（基础常识词与单篇局部符号不单独建卡）。

---

## 二、安全护栏与手写保护规则（放心记自己的心得）

- **手写笔记区永不丢失**：每篇 `_Notes.md`、`_AdvisorQA.md` 和领域地图底部都有一行 `<!-- USER-NOTES-START -->`。你在这行下面手写的任何批注、吐槽和复盘，AI 重新生成或升级笔记时都会**原封不动保留**。
- **同名论文自动防撞**：脚本按 DOI / arXiv ID 识别论文唯一身份。就算两篇不同论文碰巧同年同姓同简称，也会自动加 `-arxiv-<ID>` 或 `-doi-<hash>` 分开存放，绝不覆盖正文、绝不串用手写笔记。
- **仅摘要输入暂缓审稿**：如果只喂了摘要没给全文，笔记会自动标为 `input_scope: "abstract-only"`，只列待核查清单，绝不瞎打审稿分。

---

## 三、平时怎么用最高效？

- **找新文献入队**：跟 AI 说 `用 research-lets-go 调研【方向】，把核验通过的文献存进领域待读队列` → 打开 `{folders['ai_domains']}/` 挑顺位靠前的下载 PDF；
- **日常 25 分钟精读动线**：先花 1 分钟扫 `_Brief.md` → 再看 `_Notes.md` 的「第 0 节导师定性」「第 5.5 节贡献-方法-证据三联表」「第 6.1 节 CRITICAL/MAJOR 硬伤」和「第 8 节引用边界」；
- **组会前 15 分钟突击**：打开 `_AdvisorQA.md`，**先别点开折叠框**，自己出声答一遍再点开对照潜台词与 🐋 鲸鱼避坑提醒，或者直接跟 AI 发一句 `模拟导师` 实战练 3 轮。

---

## 四、配套看板与模板在哪？

- **全局检索筛选看板**：[[Paper_Dashboard.base]]（零插件原生四视图切换：简介引用 / 精读审稿 / 组会问答 / 跨专业悬停术语词典）；如需双栏交互式控制台与可视化布局自定义，可选将仓库 `extras/paper-console/Paper_Console.md` 复制到 `{folders['dashboard']}/`（需启用 Dataview 插件）。
- **手动建领域页与概念卡模板**：[[Domain_MOC_Template]] · [[Concept_Card_Template]]（位于 `{folders['templates']}/`；单篇论文笔记建议直接让 AI 通过落盘脚本生成，可自动完成严格 YAML 与身份校验）
"""


def make_ideas_readme(folders: dict[str, str]) -> str:
    return f"""---
title: "我的想法库使用指南（02_My_Ideas）"
type: "folder-guide"
tags:
  - folder-guide
  - my-idea
---

# 我的想法库使用指南（原创主权：我可以做什么）

如果说 `01_AI_Papers/` 记录的是“别人做了什么”，这里记录的就是**“我可以做什么”**。
**本区属于你的纯原创主权区**：未经你在对话中明确点头指令，AI 绝不擅自往这里塞文件，且落盘脚本采用**永不覆盖机制**（同名自动递增序号），绝不改删你已有的任何想法。

---

## 一、三个子目录怎么分工？（两档自然演进）

很多同学记不下想法，是因为一上来就想写出完美的开题报告。这里按成熟度分成轻量两档＋一个问题盒：

1. **`{folders['idea_inbox']}/`（第一档 · 闪念快记盒）**
   - **放什么**：看论文、听组会、走路发呆时突然冒出的半句话念头（哪怕很粗糙、甚至可能是错的）。
   - **怎么记**：**一个念头一个文件，想到多少记多少，零模板压力**。可以直接在 Obsidian 新建，也可以随口跟 AI 说：`记一条闪念到 Inbox：……`。
2. **`{folders['idea_sparks']}/`（第二档 · 立题深挖卡）**
   - **放什么**：从 `Inbox` 或跨论文对比里筛出来、准备真正花精力验证的候选论文立题。
   - **核心四要素**（详见模板 [[Idea_Spark_Template]]）：
     1. **演变过程**：最初怎么想的 → 查完文献/算完数后怎么修正的；
     2. **先例排雷表**（标清【全文】/【摘要】/【题录】）：诚实写明哪篇是强基线、哪篇是最接近威胁、**哪条天真创新点早被人做过了不能再吹**；
     3. **因果链与主要风险**：会不会问题“太容易”（常规基线已经够用）？或者新机制理论收益微乎其微？
     4. **`E0` 最小量级估算 / 2–3 天证伪探针**：**在动手搭大工程前，先用真实物理/算力参数算清数量级**，写死什么结果继续推进、什么结果立刻止损换题。
3. **`{folders['idea_questions']}/`（待请教导师与待攻克问题）**
   - **放什么**：推导卡壳处、实验反常现象、需要导师拍板的路线选择题。
   - **黄金习惯**：按 [[Research_Question_Template]] 带上**“我已经排查了什么 + 我的初步猜测”**去开组会或找导师，沟通效率翻十倍。

---

## 二、推荐日常与周末用法

- **刚从零开新课题、被导师说所选论文“太复杂，先找最基础的数据做最底层仿真”**：跟 AI 说 `老师说这篇太复杂让我从头做最底层仿真，帮我做逆向降维、找最基础的数据/标准算例并生成 L0 底层仿真规格书`；确认后存入 `Sparks/`（看板自动归入 `L0 Baseline Specs` 视图）；
- **刚冒出点子想排雷**：跟 AI 说 `我有个想法：…… 帮我按 Mode 1B 拆开查一下有没有先例，再让显眼包和老狐狸做个 F1–F10 立题体检`；
- **读完 2–5 篇同领域论文想找突破口**：跟 AI 说 `基于【领域名】已读笔记做跨论文横评，帮我找 1–2 个能做 E0 量级判定的立题方向`；确认靠谱后再说 `把这个提案存进 Sparks`；
- **每周末优胜劣汰**：想法不记会丢，记了不翻会烂。每周末跑一次周复盘（`vault-status` 会自动提醒搁置超过 14 天的种子），值得做的往下推一步 `E0`，被证伪的果断标 `dropped` 止损。

---

## 三、配套看板与手动模板在哪？

- **想法全局看板**：[[Ideas_Dashboard.base]]（含全部想法、立题卡、`L0 Baseline Specs` 底层仿真规格书、待问问题四视图）
- **立题深挖模板**：[[Idea_Spark_Template]]
- **L0 底层最小仿真规格书模板**：[[Baseline_Spec_Template]]
- **待问问题模板**：[[Research_Question_Template]]
- *(手动套模板方法见 [[README_模板使用指南]])*
"""


def make_daily_readme(folders: dict[str, str]) -> str:
    return f"""---
title: "每日科研工作与周复盘指南（03_Daily_Logs）"
type: "folder-guide"
tags:
  - folder-guide
  - daily-log
---

# 每日科研工作与周复盘指南（每日脚印：我推进了什么）

很多同学装了 Obsidian 却坚持不下来记日记，是因为传统空白日历页（`2026-12-01.md`）每晚盯着白纸不知道写啥，最后记成“今天看了两篇论文、改了代码”的无效流水账。

本库采用**「按具体推进主题命名 ＋ 对话即归档」**机制，让你几乎不用额外花力气码字，就能把每天的推导、实验、文献调研变成月底写论文和周末发周报的硬素材。

---

## 一、这里放哪两类文件？

1. **主题式科研日结：`YYYY-MM-DD 主题.md`**（日期后空一格）
   - *示例*：`2026-12-01 多终端耦合建模与基线对照设计.md`
   - 主题直接写当天真正往前推了一步的具体事项；如果同一天推进了两件完全独立的工作，可以拆成同日两篇，检索时一目了然。
2. **周末汇总与周报草稿：`YYYY-Wxx 周复盘与周报草稿.md`**
   - *示例*：`2026-W49 周复盘与周报草稿.md`
   - 每周末自动汇总近 7 天的日结、新读论文与想法库动态生成，存进本目录的同时 AI 会在对话框把核心摘要直接报给你，改两句就能发给导师当周报。

---

## 二、最省力的用法：「对话即归档」三问法

白天你本来就在和 AI 讨论公式、排查仿真报错、核对文献边界；**收工前不用自己从头写，直接发一句**：
> `把咱们今天推进的内容整理成今天的科研日结，存进 Obsidian。`

**🦸 superhero** 与 **🦊 老狐狸** 会自动按以下**三问结构**帮你提炼归档（没有实质材料的小节自动省略，绝不凑字数）：
1. **主线与当前状态（今天推进了什么？）**：今天明确了什么新判断或决定？比昨天进步在哪？还有哪项参数或信息待核实？
2. **具体任务、验证与证据边界（现有证据支持什么？）**：
   - **严控状态动词强度**：**「已完成」**只能用于已跑出的实际结果或已落盘的产出；未跑的方案一律标**「建议 / 拟验证」**；缺的参数标**「待确认」**；
   - **严守证据层级**：写清楚结论来自**文献调研、纸面粗算、数值仿真、桌面实验还是实机运行**，绝不把仿真结果写成实测结论。
3. **下一步（最先干什么？）**：只列下次开工最先做的 1–2 个具体动作，以及满足什么条件才进入下一阶段。

*(每篇日结底部同样带有 `<!-- USER-NOTES-START -->` 手写保护区，你随时可以补充个人吐槽或灵感，重跑 `--overwrite` 时自动保留。)*

---

## 三、配套看板与手动模板在哪？

- **工作推进与周报看板**：[[WorkLog_Dashboard.base]]（分「每日推进」「周复盘」「全部记录」三个视图，自动关联当天读过的论文与想法）
- **手动新建日结模板**：[[Daily_Work_Log_Template]]（如果不经 AI、想自己在 Obsidian 手写日结时一键插入，设置方法见 [[README_模板使用指南]]）
"""


def make_templates_readme(folders: dict[str, str]) -> str:
    return f"""---
title: "手动模板使用指南（99_Templates）"
type: "folder-guide"
tags:
  - folder-guide
  - templates
---

# 手动模板使用指南（零第三方插件即插即用）

本目录存放 **6 份纯原生 Obsidian 模板**（仅使用 Obsidian 官方自带的 `{{{{date}}}}` 日期变量，无需安装 Templater 等任何第三方社区插件）。

> [!info] 和 AI 自动落盘是什么关系？
> 当你在 DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / Codex 里让 `research-lets-go` 帮你保存论文、记日结或存立题卡时，脚本会自动生成并严格校验 YAML 属性，**完全不依赖本目录**。
> 本目录专门留给你**平时不打开 AI、想自己在 Obsidian 里随手新建结构化卡片**时一键套用。

---

## 一、6 份模板分别什么时候用？

| 模板文件 | 推荐存放目标目录 | 用途说明 |
| :--- | :--- | :--- |
| [[Daily_Work_Log_Template]] | `{folders['daily_logs']}/` | 手写 `YYYY-MM-DD 主题.md` 每日科研总结（含三问结构与手写保护区） |
| [[Idea_Spark_Template]] | `{folders['idea_sparks']}/` | 手写候选论文立题卡（含想法演变、先例排雷表、风险分析与 `E0` 量级估算） |
| [[Baseline_Spec_Template]] | `{folders['idea_sparks']}/` | 从零开题逆向降维：把复杂论文剥离为《L0 底层最小仿真规格书》（基础数据/标准算例 + 三条验收判据） |
| [[Research_Question_Template]] | `{folders['idea_questions']}/` | 记录卡壳困惑与自己的初步猜测，组会/见导师前直接打开提问 |
| [[Concept_Card_Template]] | `{folders['ai_concepts']}/` | 手动创建跨专业悬停概念卡（输入输出界定 + 前置学科同构映射 + 类比适用边界） |
| [[Domain_MOC_Template]] | `{folders['ai_domains']}/` | 手动开辟一个全新研究方向的领域知识地图（含核心演进表与待读候选队列） |

---

## 二、30 秒开启 Obsidian 原生一键套模板（只需设一次）

1. 打开 Obsidian 左下角 **设置（Settings） → 核心插件（Core plugins）**，确认打开 **模板（Templates）**；
2. 点击左侧齿轮进入 **核心插件 → 模板（Templates）** 设置页：
   - **模板文件夹位置（Template folder location）** 填入：`{folders['templates']}`
   - **日期格式（Date format）** 填入：`YYYY-MM-DD`
3. 以后新建任意空白笔记后，按 `Cmd + P`（Windows 按 `Ctrl + P`）输入 `Insert template`（插入模板），点选上面任意一个模板即可一秒填好结构。
"""


RESEARCH_MEMORY_TEMPLATE = """---
title: "我的课题主线与约束记忆（Research Memory）"
type: "research-memory"
prior_background: ""
target_field: ""
status: "template"
tags:
  - dashboard
  - research-memory
---

# 我的课题主线与约束记忆（Research Memory）

> [!info] 使用说明
> 简要填写以下研究主线与约束（或直接向 AI 说明：**“帮我建立课题记忆：我的前置学科背景是……，当前研究方向是……”**），并将顶部 YAML 的 `status` 设为 `"active"`。激活后，文献检索、条件式 **A/B/C 精读优先级评定** 以及跨专业**「前置学科同构映射 + 悬停术语词典」**将自动对齐本页设置。

## 1. 当前研究主线与前置学科背景
- 主研究方向（一句话）：（待填写，例如：近距编队星间激光通信在姿轨机动干扰下的保链控制）
- 前置学科背景（跨专业研究者选填，同步写入顶部 `prior_background` 即可启用同构映射）：（例如：机械工程与经典控制 / 通信与信号处理 / 数学与统计；本硕同方向留空即可）
- 现阶段子目标：（例如：跨方向文献调研与基础梳理 / 搭建基准仿真 / 撰写首篇论文）

## 2. 平台、算力与实验硬约束（不符合的路线直接帮我劝退）
- 硬件 / 仿真平台约束：（例如：单卡 24G 显存、星载算力受限、MuJoCo / Basilisk 仿真等）
- 数据 / 实验条件边界：（例如：暂无真实在轨数据，首轮仅做高保真数值仿真或桌面气浮台验证）

## 3. 已排除的死胡同与伪创新（别再往这些坑里推）
- 已有大量先例、不再单独当创新点的做法：（例如：单纯把算法搬进新模拟器、单星常规分频协调等）
- 当前明确不碰的支线：

## 4. 目标投稿出口与近期节点
- 目标期刊 / 会议：
- 近期关键截止节点：

---

<!-- USER-NOTES-START -->
## 随手补充备注（手写保护区）

- 
"""


DAILY_LOG_TEMPLATE = """---
title: "{{date}} 填写今天推进的具体主题"
log_type: "daily"
date: {{date}}
project: ""
domain: ""
related_papers: []
related_ideas: []
tags:
  - daily-log
---

# {{date}} 填写今天推进的具体主题

## 1. 主线与当前状态（今天推进了什么？）
- 当天新增进展或关键决定（比此前明确了什么，还有哪项关键信息待核实）：

## 2. 具体研究或工程任务
- **[已完成 / 拟验证 / 待确认] 事项一**：做了什么、依据是什么、产出了什么文件或结果。

## 3. 验证、对照与文献证据边界（现有证据支持什么？）
- 明确区分**文献调研 / 量级粗算 / 数值仿真 / 实物测试**，不跨级外推结论：
  1. 场景与对比基线：
  2. 实测结果或拟验证指标：
- 相关文献与产出归档：

## 4. 下一步（最先执行的动作与进入下一阶段的条件）
- 最先核实或完成的 1 件事：

---

<!-- USER-NOTES-START -->
## 个人随手备注（手写保护区）

- 
"""


IDEA_SPARK_TEMPLATE = """---
title: "用一个简洁标题概括你的点子"
idea_type: "spark"
status: "seed"
domain: "[[填写所属领域]]"
inspired_by:
  - "[[关联触发这篇灵感的论文笔记]]"
created: {{date}}
tags:
  - my-idea
  - spark
---

# <点子标题>

> [!abstract] 当前核心主张（一句话）
> 在什么具体场景与约束下，针对什么真冲突，提出什么机制？（并注明哪一层基础做法已有先例、不作创新点）

## 1. 想法演变与触发背景
- 最初念头 → 修正后的具体问题（受 [[论文或日结]] 启发）：

## 2. 现有研究已做到哪 & 先例排雷（【全文】/【摘要】/【题录】）
| 代表文献 | 已有贡献 | 与本想法的关系（强基线 / 最接近威胁 / 否定某天真主张） | 阅读深度 |
| :--- | :--- | :--- | :--- |
|  |  |  | 【摘要】 |

## 3. 可主张的研究缺口与主要风险
- 需要建立的因果链：
- 最大翻车风险（例如：问题本身太容易、常规基线已够用、收益量级太小）：

## 4. E0 最小量级估算 / 2–3 天证伪探针
- 不写大工程前，先用真实数量级或最小 Toy 实验算清哪一个关键数字？什么结果直接止损换题？
"""


BASELINE_SPEC_TEMPLATE = """---
title: "L0底层仿真规格-<填写剥离后的最小核心问题>"
idea_type: "baseline-spec"
data_paradigm: "Type-B"
status: "l0-spec"
domain: "[[填写所属领域]]"
inspired_by:
  - "[[被剥离的复杂参考论文_Brief]]"
created: {{date}}
tags:
  - my-idea
  - baseline-spec
---

# L0 底层最小仿真规格书：<最小核心问题>

> [!abstract] 逆向降维定位（一句话）
> 剥离原论文的多层附加耦合后，本规格书锁定最底层的最小机理/算子内核，明确 `Type-A / Type-B / Type-C` 基础数据获取或标准算例参数，并规定底层跑通的三条硬性验收判据。

## 1. 复杂度逆向剥离表（🦊 老狐狸）
| 原论文/原设想模块 | 所属复杂度层级 | L0 底层仿真处理方式（保留 / 退化 / 暂挂） | 退化后的最简替代假设 |
| :--- | :--- | :--- | :--- |
|  | 核心底层内核 | **保留** |  |
|  | 附加耦合层 | **暂挂（待 L1/L2 引入）** |  |

## 2. 基石原型文献与最基础数据 / 标准算例清单（🦸 superhero）
- **基石原型文献（1–2 篇）**：
- **数据范式定性**：`Type-A 公开最小标准数据集` / `Type-B 标准机理参数＋典型测试工况` / `Type-C 已知解析真值的合成最小算例`
- **基础数据获取或标准算例参数表**：
  | 参数/数据项 | 物理或数学含义 | 单位/维度 | 推荐基准取值 | 来源依据（文献原文锚点 / 标准量级参考） |
  | :--- | :--- | :--- | :--- | :--- |
  |  |  |  |  |  |

## 3. L0 最小数学/物理内核（👨‍🍳 掌勺大厨）
- 状态变量、输入输出与核心控制/更新方程（仅列 L0 闭环必需的 1–3 条核心方程）：

## 4. 底层仿真跑通的三条硬性验收判据（Pass/Fail Gates）
1. **平凡退化检验（Trivial Case）**：
2. **物理/数学不变量检验（Invariant / Constraint Check）**：
3. **基石趋势对齐检验（Baseline Trend Match）**：

## 5. L0 → L1 → L2 渐进回升路线图
| 阶段 | 仅解除哪 1 条简化假设 | 新增输入数据或工况 | 阶段验收产物（组会汇报节点） |
| :--- | :--- | :--- | :--- |
| `L0` | 最小玩具内核验证 | 最简标准算例 / 最小公开子集 | 底层闭环基准曲线 |
| `L1` |  |  |  |
| `L2` |  |  |  |

---

<!-- USER-NOTES-START -->
## 导师反馈与仿真记录备注（手写保护区）

- 
"""


QUESTION_TEMPLATE = """---
title: "待请教或待攻克的科研问题"
idea_type: "question"
status: "open"
domain: "[[填写所属领域]]"
inspired_by:
  - "[[关联论文或上下文]]"
created: {{date}}
tags:
  - my-idea
  - question
---

# <问题描述>

## 1. 我卡在哪一步？
- 具体现象 / 公式 / 实验困惑：……

## 2. 我已经尝试过的理解或排查
- 我的初步猜测：……（带猜测和量级估算去问导师，比空手问“怎么办”有效十倍）

## 3. 后续解答记录（问完导师或查清后补记）
- 结论：……
"""


CONCEPT_CARD_TEMPLATE = """---
title: "<中文术语名 (English Term)>"
type: "concept"
aliases:
  - "<英文缩写>"
  - "<中文简称>"
prior_background: ""
domain: "[[填写所属领域]]"
seen_in:
  - "[[首次遇到的论文笔记]]"
created: {{date}}
tags:
  - concept
  - ai-reading
---

# <中文术语名 (English Term)>

> [!tip] 核心机制速览（输入 → 输出）
> - **核心功能与设计动机**：简明界定该机制旨在解决的具体技术问题。
> - **黑盒输入 → 输出**：输入 `……` → 输出 `……`（初读阶段可先按输入输出映射把握模块职责，暂缓展开底层证明）。

> [!example] 跨学科同构映射与适用边界（源域 → 目标域）
> - **前置学科结构对应**：在系统或数学结构上对应前置学科中的 `……`。
> - **类比适用边界**：二者在 `……` 假设或约束上存在本质差异，不可直接外推。

## 跨学科同名异义与常见误读辨析（🐋 鲸鱼）
- 需注意区分的概念边界：……

## 在已读文献中的具体角色与实现形式
- 初次见于 [[首次遇到的论文笔记]]：在文中具体用于……

---

<!-- USER-NOTES-START -->
## 我的理解与补充例子（手写保护区）

- 
"""


DOMAIN_MOC_TEMPLATE = """---
title: "<领域名称> MOC"
type: "domain-moc"
tags:
  - domain-moc
  - ai-reading
---

# <领域名称> · 领域知识地图（Domain MOC）

> [!info] 领域一句话定位
> 这个方向主要在解决什么核心问题？经典权衡是什么？

## 核心论文演进表（科研-现在就出发 自动维护）

| 年份 | 论文文档入口 | 一句话核心定位 | 模拟审稿结论 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
<!-- PAPER-TABLE-END -->

## 待读候选文献队列（科研-现在就出发 自动维护）

| 顺位 | 年份 | 文献与核验链接 | 身份ID (DOI/arXiv) | 检索视角 | 证据级 | 作者主张（基于摘要） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
<!-- CANDIDATE-TABLE-END -->

---

<!-- USER-NOTES-START -->
## 我对这个领域的阶段性理解（手写保护区）

- 目前觉得最关键的 2–3 个痛点：
- 我想切入的潜在研究空白（Research Gap）：
"""


def resolve_zone_root(vault_path: Path, leaf_rel: str) -> Path:
    leaf = (vault_path / leaf_rel).resolve()
    parent = leaf.parent
    return parent if parent != vault_path.resolve() else leaf


def write_if_needed(path: Path, content: str, force: bool) -> str:
    if path.exists() and not force:
        return "skipped"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return "written"


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


DATAVIEW_RELEASE_BASE = "https://github.com/blacksmithgu/obsidian-dataview/releases/latest/download"
DATAVIEW_PLUGIN_FILES = ("main.js", "manifest.json", "styles.css")


def patch_dataview_folder_consts(md_text: str, mapping: dict[str, str]) -> str:
    """Safely rewrite top-level `const FOO_DIR = "...";` lines for custom vault folder mappings."""
    out = md_text
    for const_name, rel_val in mapping.items():
        clean_val = str(rel_val).strip().strip("/")
        pattern = re.compile(rf'^(const\s+{re.escape(const_name)}\s*=\s*)"[^"]*"(\s*;)', re.MULTILINE)
        out = pattern.sub(lambda m, v=clean_val: f"{m.group(1)}{json.dumps(v, ensure_ascii=False)}{m.group(2)}", out, count=1)
    return out


def install_dataview_plugin(
    vault_path: Path,
    *,
    force: bool = False,
    source_dir: str | None = None,
    timeout: int = 20,
) -> dict[str, Any]:
    """Install official Obsidian Dataview plugin into `<vault>/.obsidian/plugins/dataview/` and enable JS queries.

    Non-destructive: preserves existing community plugins and existing Dataview settings.
    Never aborts vault initialization if offline; returns a structured status dict instead.
    """
    obs_dir = vault_path / ".obsidian"
    plugin_dir = obs_dir / "plugins" / "dataview"
    plugin_dir.mkdir(parents=True, exist_ok=True)

    has_existing = (plugin_dir / "main.js").is_file() and (plugin_dir / "manifest.json").is_file()
    install_status = "already-installed"
    error_detail = ""

    if not has_existing or force:
        if source_dir:
            src_root = Path(source_dir).expanduser().resolve()
            missing = [f for f in DATAVIEW_PLUGIN_FILES if not (src_root / f).is_file()]
            if missing:
                return {
                    "status": "source-missing",
                    "plugin_dir": str(plugin_dir),
                    "error": f"Missing Dataview files in {src_root}: {', '.join(missing)}",
                }
            for fname in DATAVIEW_PLUGIN_FILES:
                shutil.copy2(src_root / fname, plugin_dir / fname)
            install_status = "installed-local"
        else:
            downloaded_tmp: list[tuple[Path, Path]] = []
            try:
                for fname in DATAVIEW_PLUGIN_FILES:
                    url = f"{DATAVIEW_RELEASE_BASE}/{fname}"
                    req = urllib.request.Request(url, headers={"User-Agent": "research-lets-go-installer/1.8"})
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        raw = resp.read()
                    if not raw:
                        raise RuntimeError(f"Empty response for {fname}")
                    tmp_path = plugin_dir / f".{fname}.tmp"
                    tmp_path.write_bytes(raw)
                    downloaded_tmp.append((tmp_path, plugin_dir / fname))
                for tmp_path, dest_path in downloaded_tmp:
                    tmp_path.replace(dest_path)
                install_status = "downloaded"
            except (urllib.error.URLError, TimeoutError, OSError, RuntimeError) as exc:
                for tmp_path, _ in downloaded_tmp:
                    try:
                        if tmp_path.exists():
                            tmp_path.unlink()
                    except OSError:
                        pass
                error_detail = str(exc)
                if not has_existing:
                    return {
                        "status": "download-failed",
                        "plugin_dir": str(plugin_dir),
                        "error": error_detail,
                        "hint": "Network unavailable or GitHub unreachable. Install 'Dataview' inside Obsidian Settings -> Community plugins and enable 'Enable JavaScript Queries'.",
                    }

    # Register "dataview" in .obsidian/community-plugins.json (preserving all existing plugins)
    cp_path = obs_dir / "community-plugins.json"
    plugins_list: list[str] = []
    if cp_path.is_file():
        try:
            loaded = json.loads(cp_path.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                plugins_list = [str(x) for x in loaded if isinstance(x, str)]
        except Exception:
            plugins_list = []
    if "dataview" not in plugins_list:
        plugins_list.append("dataview")
    cp_path.write_text(json.dumps(plugins_list, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Merge enableDataviewJs flags into .obsidian/plugins/dataview/data.json (preserving existing settings)
    dv_data_path = plugin_dir / "data.json"
    dv_data: dict[str, Any] = {}
    if dv_data_path.is_file():
        try:
            loaded_data = json.loads(dv_data_path.read_text(encoding="utf-8"))
            if isinstance(loaded_data, dict):
                dv_data = loaded_data
        except Exception:
            dv_data = {}
    dv_data.setdefault("allowHtml", True)
    dv_data["enableDataviewJs"] = True
    dv_data["enableInlineDataviewJs"] = True
    dv_data["enableInlineDataview"] = True
    dv_data_path.write_text(json.dumps(dv_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out: dict[str, Any] = {
        "status": install_status,
        "plugin_dir": str(plugin_dir),
        "enableDataviewJs": True,
        "note": "If this is a brand-new vault, turn off Obsidian Restricted Mode once (Settings -> Community plugins) to activate Dataview.",
    }
    if error_detail:
        out["warning"] = error_detail
    return out


def seed_departure_workspace(vault_path: Path, departure_rel: str) -> str:
    """Seed a clean starter `.obsidian/workspace.json` pinning Departure_Home in Reading View (fresh vaults only)."""
    ws_path = vault_path / ".obsidian" / "workspace.json"
    if ws_path.exists():
        return "preserved-existing"
    ws_path.parent.mkdir(parents=True, exist_ok=True)
    ws_payload = {
        "main": {
            "id": "rlg-main-split",
            "type": "split",
            "children": [
                {
                    "id": "rlg-main-tabs",
                    "type": "tabs",
                    "children": [
                        {
                            "id": "rlg-departure-leaf",
                            "type": "leaf",
                            "state": {
                                "type": "markdown",
                                "pinned": True,
                                "state": {
                                    "file": departure_rel.replace("\\", "/"),
                                    "mode": "preview",
                                    "source": False,
                                },
                                "icon": "lucide-file",
                                "title": "Departure_Home",
                            },
                        }
                    ],
                }
            ],
            "direction": "vertical",
        },
        "active": "rlg-departure-leaf",
        "lastOpenFiles": [departure_rel.replace("\\", "/")],
    }
    ws_path.write_text(json.dumps(ws_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return "seeded-pinned"


def main() -> None:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Initialize Research, Let's Go! Obsidian vault structure.")
    parser.add_argument("--vault", help="Absolute path to the Obsidian vault.")
    parser.add_argument(
        "--save-config",
        action="store_true",
        help="Write/update obsidian.config.local.json with the resolved vault_path and folders in one step.",
    )
    parser.add_argument(
        "--config-file",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite starter dashboard, folder READMEs, and template files if they exist (never overwrites Research_Memory.md).",
    )
    parser.add_argument(
        "--with-extras",
        action="store_true",
        help="Also install optional DataviewJS extensions (Departure_Home.md + Paper_Console.md) and official Obsidian Dataview plugin with JS queries enabled.",
    )
    parser.add_argument(
        "--with-departure-home",
        action="store_true",
        help="Install optional Departure_Home.md translucent-pixel launchpad into dashboard (and Dataview unless --no-dataview).",
    )
    parser.add_argument(
        "--with-paper-console",
        action="store_true",
        help="Install optional Paper_Console.md interactive dual-pane console into dashboard (and Dataview unless --no-dataview).",
    )
    parser.add_argument(
        "--no-dataview",
        action="store_true",
        help="When installing extras, skip downloading/configuring .obsidian/plugins/dataview/ (copy .md files only).",
    )
    parser.add_argument(
        "--dataview-source-dir",
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args()

    vault_path, folders, local_cfg = load_config(args.vault, args.config_file)
    vault_path.mkdir(parents=True, exist_ok=True)

    saved_config_path: str | None = None
    if args.save_config:
        cfg_payload = {"vault_path": str(vault_path), "folders": folders}
        local_cfg.parent.mkdir(parents=True, exist_ok=True)
        local_cfg.write_text(json.dumps(cfg_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        saved_config_path = str(local_cfg)

    created_dirs = []
    for rel in folders.values():
        target_dir = vault_path / rel
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            created_dirs.append(rel)

    papers_root = resolve_zone_root(vault_path, folders["ai_notes"])
    ideas_root = resolve_zone_root(vault_path, folders["idea_sparks"])

    starter_files: list[tuple[Path, str, bool]] = [
        (vault_path / folders["dashboard"] / "Welcome_Home.md", make_welcome_home(folders), args.force),
        # Never overwrite Research_Memory.md once created, even under --force
        (vault_path / folders["dashboard"] / "Research_Memory.md", RESEARCH_MEMORY_TEMPLATE, False),
        (vault_path / folders["dashboard"] / "Paper_Dashboard.base", make_paper_dashboard_base(folders), args.force),
        (vault_path / folders["dashboard"] / "Ideas_Dashboard.base", make_ideas_dashboard_base(folders), args.force),
        (vault_path / folders["dashboard"] / "WorkLog_Dashboard.base", make_worklog_dashboard_base(folders), args.force),
        (papers_root / "README_论文阅读库指南.md", make_papers_readme(folders), args.force),
        (ideas_root / "README_我的想法库指南.md", make_ideas_readme(folders), args.force),
        (vault_path / folders["daily_logs"] / "README_每日工作与周复盘指南.md", make_daily_readme(folders), args.force),
        (vault_path / folders["templates"] / "README_模板使用指南.md", make_templates_readme(folders), args.force),
        (vault_path / folders["templates"] / "Daily_Work_Log_Template.md", DAILY_LOG_TEMPLATE, args.force),
        (vault_path / folders["templates"] / "Idea_Spark_Template.md", IDEA_SPARK_TEMPLATE, args.force),
        (vault_path / folders["templates"] / "Baseline_Spec_Template.md", BASELINE_SPEC_TEMPLATE, args.force),
        (vault_path / folders["templates"] / "Research_Question_Template.md", QUESTION_TEMPLATE, args.force),
        (vault_path / folders["templates"] / "Concept_Card_Template.md", CONCEPT_CARD_TEMPLATE, args.force),
        (vault_path / folders["templates"] / "Domain_MOC_Template.md", DOMAIN_MOC_TEMPLATE, args.force),
    ]

    install_departure = bool(args.with_extras or args.with_departure_home)
    install_console = bool(args.with_extras or args.with_paper_console)
    if install_departure:
        src_dep = SKILL_ROOT / "extras" / "departure-home" / "Departure_Home.md"
        if src_dep.is_file():
            dep_content = patch_dataview_folder_consts(
                src_dep.read_text(encoding="utf-8"),
                {
                    "DASHBOARD_DIR": folders["dashboard"],
                    "NOTES_DIR": folders["ai_notes"],
                    "IDEA_INBOX_DIR": folders["idea_inbox"],
                    "IDEA_SPARKS_DIR": folders["idea_sparks"],
                    "IDEA_QUESTIONS_DIR": folders["idea_questions"],
                    "DAILY_LOGS_DIR": folders["daily_logs"],
                },
            )
            starter_files.append((vault_path / folders["dashboard"] / "Departure_Home.md", dep_content, args.force))
    if install_console:
        src_con = SKILL_ROOT / "extras" / "paper-console" / "Paper_Console.md"
        if src_con.is_file():
            con_content = patch_dataview_folder_consts(
                src_con.read_text(encoding="utf-8"),
                {
                    "NOTES_DIR": folders["ai_notes"],
                    "DOMAINS_DIR": folders["ai_domains"],
                    "CONCEPTS_DIR": folders["ai_concepts"],
                },
            )
            starter_files.append((vault_path / folders["dashboard"] / "Paper_Console.md", con_content, args.force))

    written = []
    skipped = []
    for file_path, content, allow_force in starter_files:
        status = write_if_needed(file_path, content, allow_force)
        rel_path = str(file_path.relative_to(vault_path))
        if status == "written":
            written.append(rel_path)
        else:
            skipped.append(rel_path)

    extras_report: dict[str, Any] | None = None
    if install_departure or install_console:
        extras_report = {
            "departure_home": install_departure,
            "paper_console": install_console,
        }
        if args.no_dataview:
            extras_report["dataview"] = {"status": "skipped-by-flag"}
        else:
            extras_report["dataview"] = install_dataview_plugin(
                vault_path,
                force=args.force,
                source_dir=args.dataview_source_dir,
            )
        if install_departure:
            dep_rel = f"{folders['dashboard'].strip('/')}/Departure_Home.md"
            extras_report["workspace"] = seed_departure_workspace(vault_path, dep_rel)

    result: dict[str, Any] = {
        "vault": str(vault_path),
        "saved_config": saved_config_path,
        "created_dirs": created_dirs,
        "written_files": written,
        "skipped_files": skipped,
    }
    if extras_report is not None:
        result["extras"] = extras_report
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
