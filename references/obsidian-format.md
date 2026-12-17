# Obsidian 双库与三文件排版规范（Obsidian Integration Spec）

本规范专为科研入门与跨方向研究者设计：**目录清晰精简（按研究领域知识地图 MOC 聚合文献）**、**每篇论文整齐打包互链 Markdown**、**严格隔离 AI 论文阅读库与人类想法库**，并且**零第三方插件即可开箱用**（原生 Properties + Callouts + Mermaid + 原生 Bases 看板）。

全部标题与行文严格遵守 [humanizer-style.md](./humanizer-style.md)：**章节标题不堆装饰 Emoji，仅在 8 位角色代号前保留专属表情，排版干净耐看，高信息密度。**

---

## 一、目录结构：「一区冲刺」科研工作台（一中枢 · 三核心库）

```text
<ObsidianVault>/
├── 00_Dashboard/                     # 【总控中枢：全景导航、课题记忆与原生看板】
│   ├── Welcome_Home.md               # 一区冲刺总导航首页（含 Skill 玩法、8 人分工与口令速查）
│   ├── Research_Memory.md            # 我的课题主线、硬约束与已排除死胡同（AI 每次先对齐）
│   ├── Paper_Dashboard.base          # 原生 Bases 四视图论文与概念词典看板（Brief / Notes / AdvisorQA / Concept）
│   ├── Ideas_Dashboard.base          # 原生 Bases 我的想法与待问问题看板
│   └── WorkLog_Dashboard.base        # 原生 Bases 每日科研推进与周复盘台账
├── 01_AI_Papers/                     # 【核心库 1：AI 论文阅读库 — 别人做了什么】
│   ├── README_论文阅读库指南.md        # 本库存放规则、阅读动线与模板/看板说明
│   ├── Domains/                      # 领域地图 MOC（上方已读核心演进表 ＋ 下方待读候选队列）
│   ├── Concepts/                     # 按需沉淀的核心概念词卡
│   ├── Briefs/                       # Stage 1R 周期前沿简报（可经 folders.ai_briefs 或 profile output_dir 自定义）
│   │   ├── _data/                    # 每期 JSON 单一真源（YYYY-MM-DD.json）与跨期去重台账（ledger.json）
│   │   ├── weekly-radar_2026-12-21.md    # Obsidian 极简 Markdown 索引版（重渲染保留手写保护区）
│   │   └── weekly-radar_2026-12-21.html  # 配套 HTML 深度阅读版
│   └── Notes/                        # 每篇论文一个小包，按需存放 1–3 个独立 md：
│       └── 2025-Smith-Demo/
│           ├── 2025-Smith-Demo_Brief.md      # 1 分钟论文简介 + 规范引用
│           ├── 2025-Smith-Demo_Notes.md      # 0-10 节深度精读 + 8 维模拟审稿审核
│           └── 2025-Smith-Demo_AdvisorQA.md  # 导师关键提问 + 潜台词解码 + 救场攻略
├── 02_My_Ideas/                      # 【核心库 2：我的想法库 — 我可以做什么（人类主权区）】
│   ├── README_我的想法库指南.md        # 闪念快记 vs 立题深挖用法与模板指引
│   ├── Inbox/                        # 一句话零负担闪念速记
│   ├── Sparks/                       # 带先例排雷与 E0 量级判定的立题卡（双链挂回论文）
│   └── Questions/                    # 待向导师请教的学术困惑（带初步猜测）
├── 03_Daily_Logs/                    # 【核心库 3：每日推进与周结库 — 我推进了什么】
│   ├── README_每日工作与周复盘指南.md  # 对话即归档三问法、状态动词规范与周复盘说明
│   ├── 2026-12-01 主题名称.md         # 对话即归档日结（按具体推进事项命名，日期后空一格）
│   └── 2026-W49 周复盘与周报草稿.md    # 周末汇总复盘（入库后必须在聊天窗口向用户报备）
└── 99_Templates/                     # 【手动模板区：原生核心模板插件即插即用】
    └── README_模板使用指南.md          # 6 份模板用途与零插件设置步骤
```

> **为什么文件名要带前缀 `<Stem>_Brief.md` 而不只叫 `Brief.md`？**
> Obsidian 的双链 `[[...]]` 和快速跳转（`Cmd+O`）按全局文件名索引。带上统一前缀 `YYYY-FirstAuthor-ShortTitle_` 后，全库零重名、跳转精准，同时在论文文件夹内依然整齐成组。
>
> **关于 `01_AI_Papers/Briefs/`（Stage 1R 前沿雷达简报）**：
> 与 `Domains/`、`Concepts/`、`Notes/` 并列，默认存放 `radar_brief.py` 生成的 `<stem_prefix>_YYYY-MM-DD.md`（默认前缀 `weekly-radar`）Markdown 索引、配对 `.html` 阅读版，以及位于 `_data/` 下的结构化 JSON 单一真源与 `ledger.json`；路径可通过 `obsidian.config.local.json` 的 `folders.ai_briefs` 或 `radar.config.local.json` 中 profile 的 `output_dir` 自定义。重渲染已存在的 `.md` 索引时，脚本会自动保留 `<!-- USER-NOTES-START --> ... <!-- USER-NOTES-END -->` 手写保护区内容（详见 [weekly-radar.md](./weekly-radar.md)）。

---

## 二、严格 YAML Properties Schema（含论文身份字段与写前强校验）

`save_to_obsidian.py` 在写任何文件前执行**零依赖严格 YAML 语法与类型校验**（拒绝未闭合引号、Tab 缩进、未加引号的 `: `、重复键、字符串形式的 `year`/`rating`、非法日期以及「仅摘要却带录用评级」）；**任一错误直接中止且零文件落盘**。

同时，所有论文文件通过 **`doi`**、**`arxiv_id`**（比较时自动忽略 `v1/v2` 版本号）及规范化标题识别唯一身份；若本地启用可选 Zotero 桥接（详见 [zotero-workflow.md](./zotero-workflow.md)），则优先以父条目 **`zotero_key`**（8 位 Key，可选配 `pdf_key` / `zotero_pdf_uri` / `zotero_collection` / `zotero_sync_status`）作为最高权威身份真源并全库去重复用目录。**两篇不同论文即便 `<Stem>` 同名，脚本也会自动追加 `-zotero-<KEY>` / `-arxiv-<ID>` / `-doi-<hash>` 后缀并重写内部互链，绝不覆盖原正文，绝不串用另一篇论文的 `<!-- USER-NOTES-START -->` 手写保护区。**

### 1. `<Stem>_Brief.md`（速览：1 分钟简介 + 导师定性 + 引用）
```yaml
---
title: "论文完整标题"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "brief"
doi: ""                         # 有则必填（如 "10.1109/TAC.2025.123456"），无则留空 ""
arxiv_id: "2504.12345"          # 有则必填（如 "2504.12345" 或 "2504.12345v1"），无则留空 ""
input_scope: "full-text"        # full-text | abstract-only | partial
authors:
  - "First Author"
  - "Second Author"
year: 2025
venue: "IEEE TAC / NeurIPS / AER"
domain: "[[Model-Predictive-Control]]"
citekey: "smith2025demo"
user_research_field: ""         # 仅用户明确告知自身研究领域或激活课题记忆时填写；未说留空
reading_priority: ""            # 仅填 "A" / "B" / "C"；未明确研究领域时必须留空 ""
status: "skimmed"               # 规范生命周期：skimmed (速览默认) -> deep-read (精读自动升级) -> cited (已入自稿) | dropped (放弃)
rating: 4
date_read: 2026-11-30
source: "https://arxiv.org/abs/2504.12345"
pdf_file: ""                    # 可选：本地 PDF 绝对路径或 Obsidian 附件双链（如 "[[2025-Smith-Demo.pdf]]"）
zotero_uri: ""                  # 可选：Zotero 跳转链接（如 "zotero://select/library/items/ABCD1234"）
code_url: ""
notes_link: "[[2025-Smith-Demo_Notes]]"
qa_link: "[[2025-Smith-Demo_AdvisorQA]]"
tags:
  - paper
  - paper/brief
---
```

### 2. `<Stem>_Notes.md`（精读：贡献→方法→证据溯源 + 模拟审稿）
```yaml
---
title: "论文完整标题 — 精读与审稿审核"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "notes"
doi: ""
arxiv_id: "2504.12345"
input_scope: "full-text"        # 若为 "abstract-only"，reviewer_decision 必须为 "Deferred (Abstract-Only)" 或 ""
year: 2025
venue: "IEEE TAC / NeurIPS / AER"
domain: "[[Model-Predictive-Control]]"
concepts:
  - "[[Lyapunov-Stability]]"
citekey: "smith2025demo"
user_research_field: ""
reading_priority: ""
status: "deep-read"             # 保存全文/部分精读 _Notes 时脚本自动升级为 deep-read（同步更新同目录 _Brief 与领域 MOC）
reviewer_decision: "Borderline (Major Revision)"
reviewer_confidence: "High"
rating: 4
date_read: 2026-11-30
pdf_file: ""
zotero_uri: ""
brief_link: "[[2025-Smith-Demo_Brief]]"
qa_link: "[[2025-Smith-Demo_AdvisorQA]]"
tags:
  - paper
  - paper/notes
  - peer-review
---
```

### 3. `<Stem>_AdvisorQA.md`（组会准备：导师关键提问）
```yaml
---
title: "论文完整标题 — 导师关键提问与组会答辩"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "advisor-qa"
doi: ""
arxiv_id: "2504.12345"
input_scope: "full-text"
year: 2025
domain: "[[Model-Predictive-Control]]"
status: "skimmed"               # 若同目录已有全文 _Notes 则自动同步为 deep-read
date_read: 2026-11-30
pdf_file: ""
zotero_uri: ""
brief_link: "[[2025-Smith-Demo_Brief]]"
notes_link: "[[2025-Smith-Demo_Notes]]"
tags:
  - paper
  - paper/advisor-qa
---
```

---

## 三、三份文件的干净 Obsidian 排版骨架（去 Emoji 堆砌）

### 文件 1：`<Stem>_Brief.md`（主笔：⚔️ 大将军）
```markdown
---
# (Brief YAML Properties)
---

# <论文简称>：论文简介与规范引用

> [!info] 三文档导航
> **简介与引用（当前 · ⚔️ 大将军）** | [[<Stem>_Notes|深度精读与审稿]] | [[<Stem>_AdvisorQA|导师关键提问]] | [[<Domain>|所属领域地图]]

## 1. 基本信息
| 字段 | 内容 |
| :--- | :--- |
| 原标题 | ... |
| 中文译名 | ... |
| 作者与单位 | ... |
| 年份与出处 | ... |
| 所属领域 | [[<Domain>]] |
| 原文与代码链接 | ... |
| 核心关键词 | ... |

## 2. 核心内容概览（约 300–450 字）
（4 段平实严谨的学术书面语：研究背景与核心问题 → 核心方法与设计权衡 → 实验设置与主要结论 → 主要局限与适用边界；紧跟 **🦊 老狐狸 · 学术定位与研读建议**；**仅当用户明确说明自身研究方向或课题记忆已激活时**，补充「精读适配评级（A / B / C）」；开启跨专业模式时补充「跨专业最小前置知识清单」与悬停词条链接）

## 3. 规范引用（Citation Hub）
### BibTeX
### GB/T 7714
### IEEE / APA 7th
### 行内引用键
`[@citekey]`
```

### 文件 2：`<Stem>_Notes.md`（🦸 superhero 精读 ＋ 👨‍🍳 掌勺大厨主审 ＋ 🎭 显眼包立题）
```markdown
---
# (Notes YAML Properties)
---

# <论文完整标题>

> [!info] 三文档导航
> [[<Stem>_Brief|简介与引用]] | **深度精读与审稿（当前）** | [[<Stem>_AdvisorQA|导师关键提问]] | [[<Domain>|所属领域地图]]

## 0. 核心摘要与学术定性（🦸 superhero ＋ 🦊 老狐狸）
## 1. 基本信息与读取置信度（🦸 superhero · L1–L3）
## 2. 第一遍阅读：领域背景与论文地图（⚔️ 大将军 / 🦊 小狐狸 / 🐋 鲸鱼 / 🥫 午餐肉）
### 2.1 研究领域与技术演进脉络
### 2.2 核心术语界定与跨学科同构映射
### 2.3 作者声称贡献与关键图表导读
### 2.4 论文定位与重点研读章节（仅明确课题方向时附 A/B/C 评级）
## 3. 第二遍阅读：问题与动机
### 3.1 研究问题
### 3.2 为什么这个问题重要（Who cares & why now）
### 3.3 现有方法的不足与本文切入点
## 4. 方法解析（🦸 superhero）
### 4.1 方法总览（Input / Processing / Output / 显式假设 A1–An）
### 4.2 方法流程与 Toy Example
### 4.3 关键公式与核心机制核验
## 5. 实验与结果（🦸 superhero）
### 5.1 实验对象、设置与平台
### 5.2 对比方法与评价指标
### 5.3 主要结果与交叉核算
### 5.4 消融、鲁棒性与失败边界
### 5.5 贡献-方法-实验三联溯源与归因审计
## 6. 审稿人式评价（👨‍🍳 掌勺大厨主审）
### 6.0 综合录用建议与抓大放小判词
### 6.1 严重度分级问题清单（CRITICAL / MAJOR / MINOR）
### 6.2 八维度逐项评级（Problem Value ... Overall Credibility）
### 6.3 给作者的 Rebuttal 必答题
## 7. 创新点、分层局限性与导师级立题指南
### 7.1 真实创新点
### 7.2 分层局限性（汇总表 + 逐层深挖）
### 7.3 未来工作（作者该补 / 开放问题 / 🎭 显眼包×🦊 老狐狸 五维诊断与 P0–P2 立题）
## 8. 可借鉴之处与引用定位（能当什么引 / 不能当什么引）
## 9. 🦊 老狐狸 · 导师最终交代（重点章节 / 引用避坑 / 复现投入产出比 / 立题止损）
## 10. 后续行动

---

<!-- USER-NOTES-START -->
## 我的精读随记（手写保护区）

- 关联我的想法卡片：
- 精读心得与疑问：
```

### 文件 3：`<Stem>_AdvisorQA.md`（🦊 老狐狸出题 ＋ 🦊 小狐狸解码救场 ＋ 🐋 鲸鱼排雷）
```markdown
---
# (Advisor QA YAML Properties)
---

# <论文简称>：导师关键提问与组会备考

> [!info] 三文档导航
> [[<Stem>_Brief|简介与引用]] | [[<Stem>_Notes|深度精读与审稿]] | **导师关键提问（当前）** | [[<Domain>|所属领域地图]]

## 0. 5 分钟组会汇报讲稿骨架（4–5 页 PPT 节奏 · 🦊 小狐狸 × 🦊 老狐狸）
| 页码与建议时长 | 页面核心任务 | 必讲关键内容与原文图表锚点 | 汇报禁忌提示（🐋 鲸鱼） |
| :--- | :--- | :--- | :--- |
| Slide 1（~45s）· 背景痛点 | ... | ... | ... |
| Slide 2（~1.5min）· 核心机制 | ... | ... | ... |
| Slide 3（~1.5min）· 结果与归因 | ... | ... | ... |
| Slide 4（~1.2min）· 局限与取舍 | ... | ... | ... |

## 1. 导师高频关键提问（🦊 老狐狸出题，点击折叠自测）

> [!question]- Q1（动机与定位）：<具体问题>
> - **[🦊 小狐狸 · 潜台词解码]**：……
> - **[高分回答骨架]**：结论先行 → 原文依据 `[Sec/Fig/Tab]` → 个人判断
> - **[🐋 鲸鱼 · 千万别这么答]**：……

## 2. 递进追问链预演（🦊 老狐狸提问 ＋ 🦊 小狐狸应答示范）
## 3. 组会临场应对策略（🦊 小狐狸）

---

<!-- USER-NOTES-START -->
## 模拟导师实战复盘与个人记录（手写保护区）

- 本次汇报最怕被问到的 1 个问题：
```

---

## 四、克制双链与人机保护红线

1. **克制打双链**：`authors` 存纯文本列表不打双链；仅对 `domain`、3–5 个核心概念、2–3 篇前置/对比论文、同篇三文档互链及 `02_My_Ideas/` 想法卡打双链。
2. **领域 MOC 双表联动与「读完即消项」闭环**：`01_AI_Papers/Domains/<Domain>.md` 同时维护两张表：
   - **已读核心论文演进表**（`<!-- PAPER-TABLE-END -->`）：每篇占 1 行；仅存 `_Brief` 时默认状态为 `skimmed`，后续补存全文 `_Notes` 时自动原地升级为 `deep-read`（写作引用后可传 `--status cited` 标记已引用，放弃可传 `--status dropped`）；
   - **待读候选文献队列**（`<!-- CANDIDATE-TABLE-END -->`）：由 Stage 1 调用 `save-candidates` 写入经真实 API 核验的候选论文；**每当通过 `save-doc` 或 `save-bundle` 落盘已读笔记时，脚本按 DOI / arXiv ID / 规范化标题自动将待读候选队列中的对应行移除并重排顺位（读完即消项）**；
   - **跨库筛选与引文一键导出**：文献积累增多后，可用 `query-papers`（如 `--priority A --missing-role notes` 筛出高优待精读论文）排定计划，写论文时用 `export-bib --domain <Domain> --out references.bib` 自动去重合并 BibTeX（撞键自动加后缀消歧）。
3. **身份隔离与人机保护红线**：`save-doc` / `save-bundle` 仅在 DOI / arXiv ID / 规范化标题确认为**同一篇论文**时才允许原地更新并保留 `<!-- USER-NOTES-START -->` 之后的手写内容；一旦检测到不同论文同名碰撞，自动分目录且绝不继承另一篇论文的手写区；`02_My_Ideas/` 永远只新建不覆盖。
