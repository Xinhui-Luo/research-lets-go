# Obsidian 双库与三文件排版规范（Obsidian Integration Spec）

本规范专为科研入门同学设计：**目录极简（不在库里拆多层学院文件夹，靠 YAML `school` 字段在看板筛选）**、**每篇论文整齐打包 3 份互链 Markdown**、**严格隔离 AI 论文阅读库与人类想法库**，并且**零第三方插件即可开箱用**（原生 Properties + Callouts + Mermaid + 原生 Bases 看板）。

全部标题与行文严格遵守 [humanizer-style.md](./humanizer-style.md)：**章节标题不堆装饰 Emoji，仅在 8 位角色代号前保留专属表情，排版干净耐看，高信息密度。**

---

## 一、目录结构：极简双核心隔离区

```text
<ObsidianVault>/
├── 00_Dashboard/
│   ├── Welcome_Home.md               # 导航首页（双核心入口与使用说明）
│   ├── Paper_Dashboard.base          # 原生 Bases 三视图论文看板（Brief / Notes / AdvisorQA）
│   └── Ideas_Dashboard.base          # 原生 Bases 我的想法与待问问题看板
├── 01_AI_Papers/                     # 【区 1：AI 论文阅读库 — Skill 主写入区】
│   ├── Domains/                      # 领域地图 MOC（一行挂齐 3 份文档入口与审稿结论）
│   ├── Concepts/                     # 按需沉淀的核心概念词卡
│   └── Notes/                        # 每篇论文一个小包，整齐存放 3 个独立 md：
│       └── 2025-Smith-Demo/
│           ├── 2025-Smith-Demo_Brief.md      # 1 分钟论文简介 + 规范引用
│           ├── 2025-Smith-Demo_Notes.md      # 0-10 节深度精读 + 8 维模拟审稿审核
│           └── 2025-Smith-Demo_AdvisorQA.md  # 导师关键提问 + 潜台词解码 + 救场攻略
├── 02_My_Ideas/                      # 【区 2：我的想法库 — 纯人类主权区，AI 绝不擅自覆写】
│   ├── Inbox/                        # 闪念与组会灵感速记
│   ├── Sparks/                       # 读论文催生的 Research Idea（反向双链挂回论文）
│   └── Questions/                    # 待向导师请教的学术困惑
└── 99_Templates/                     # 可选：手动新建笔记时的复用模板（不用可删，不影响脚本）
```

> **为什么文件名要带前缀 `<Stem>_Brief.md` 而不只叫 `Brief.md`？**
> Obsidian 的双链 `[[...]]` 和快速跳转（`Cmd+O`）按全局文件名索引。带上统一前缀 `YYYY-FirstAuthor-ShortTitle_` 后，全库零重名、跳转精准，同时在论文文件夹内依然整齐成组。

---

## 二、三份文件的严格 YAML Properties Schema

严守字段类型（`year`/`rating` 必须为纯数字、`date_read` 必须为 `YYYY-MM-DD`、`authors`/`concepts`/`tags` 必须为 YAML 列表），避免 Obsidian Bases 排序筛选失效。

### 1. `<Stem>_Brief.md`（1 分钟简介 + 引用）
```yaml
---
title: "论文完整标题"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "brief"
authors:
  - "First Author"
  - "Second Author"
year: 2025
venue: "IEEE TAC / NeurIPS / AER"
school: "automation-control"
domain: "[[Model-Predictive-Control]]"
citekey: "smith2025demo"
user_research_field: ""         # 仅用户明确告知自身研究领域时填写；未说留空
reading_priority: ""            # 仅填 "A" / "B" / "C"；用户未说明研究领域时必须留空 ""
status: "reading"
rating: 4
date_read: 2026-11-29
source: "https://arxiv.org/abs/xxxx.xxxxx"
code_url: ""
notes_link: "[[2025-Smith-Demo_Notes]]"
qa_link: "[[2025-Smith-Demo_AdvisorQA]]"
tags:
  - paper
  - paper/brief
  - school/automation-control
---
```

### 2. `<Stem>_Notes.md`（深度精读 + 8 维模拟审稿）
```yaml
---
title: "论文完整标题 — 精读与审稿审核"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "notes"
year: 2025
venue: "IEEE TAC / NeurIPS / AER"
school: "automation-control"
domain: "[[Model-Predictive-Control]]"
concepts:
  - "[[Lyapunov-Stability]]"
citekey: "smith2025demo"
user_research_field: ""         # 仅用户明确告知自身研究领域时填写；未说留空
reading_priority: ""            # 仅填 "A" / "B" / "C"；用户未说明研究领域时必须留空 ""
status: "reading"
reviewer_decision: "Borderline (Major Revision)"
reviewer_confidence: "High"
rating: 4
date_read: 2026-11-29
brief_link: "[[2025-Smith-Demo_Brief]]"
qa_link: "[[2025-Smith-Demo_AdvisorQA]]"
tags:
  - paper
  - paper/notes
  - peer-review
  - school/automation-control
---
```

### 3. `<Stem>_AdvisorQA.md`（导师关键提问）
```yaml
---
title: "论文完整标题 — 导师关键提问与过招"
short_title: "简短名称"
paper_id: "2025-Smith-Demo"
doc_role: "advisor-qa"
year: 2025
school: "automation-control"
domain: "[[Model-Predictive-Control]]"
status: "prep"
date_read: 2026-11-29
brief_link: "[[2025-Smith-Demo_Brief]]"
notes_link: "[[2025-Smith-Demo_Notes]]"
tags:
  - paper
  - paper/advisor-qa
  - school/automation-control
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
| 匹配学院 / 领域 | ... / [[<Domain>]] |
| 原文与代码链接 | ... |
| 核心关键词 | ... |

## 2. 一分钟读懂这篇论文（约 300–450 字）
（4 段实在人话：背景与具体问题 → 核心做法与取舍 → 实验规模与关键数字 → 主要局限与适用边界；紧跟 **🦊 老狐狸 · 导师一眼定性** 2–3 句大实话；**仅当用户明确说明了自己的研究领域时**，再追加 1 小段「精读适配评级（A / B / C）」；未说明则不做评级判断）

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

## 0. 一句话总结与导师一眼定性（🦸 superhero ＋ 🦊 老狐狸）
## 1. 基本信息与读取置信度（🦸 superhero · L1–L3）
## 2. 第一遍阅读：领域背景与论文地图（⚔️ 大将军 / 🦊 小狐狸 / 🐋 鲸鱼 / 🐰 纯良小白兔）
### 2.1 研究领域与演进脉络
### 2.2 核心术语速查（含考场口诀与常见误解）
### 2.3 作者声称的贡献与图表快速观察
### 2.4 论文定位与核心阅读焦点（仅用户说明自身领域时附 A/B/C 评级）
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

## 1. 导师高频关键提问（🦊 老狐狸出题，点击折叠自测）

> [!question]- Q1（动机与定位）：<具体问题>
> - **[🦊 小狐狸 · 潜台词解码]**：……
> - **[高分回答骨架]**：结论先行 → 原文依据 `[Sec/Fig/Tab]` → 个人判断
> - **[🐋 鲸鱼 · 千万别这么答]**：……

## 2. 连环追问链预演（🦊 老狐狸补刀 ＋ 🦊 小狐狸示范）
## 3. 组会卡壳保命三连招（🦊 小狐狸）

---

<!-- USER-NOTES-START -->
## 模拟导师实战复盘与个人记录（手写保护区）

- 本次汇报最怕被问到的 1 个问题：
```

---

## 四、克制双链与人机保护红线

1. **克制打双链**：`authors` 存纯文本列表不打双链；仅对 `domain`、3–5 个核心概念、2–3 篇前置/对比论文、同篇三文档互链及 `02_My_Ideas/` 想法卡打双链。
2. **领域 MOC 挂齐三入口**：`01_AI_Papers/Domains/<Domain>.md` 每篇只占 1 行，同时链接 `[[<Stem>_Brief|简介]] · [[<Stem>_Notes|精读]] · [[<Stem>_AdvisorQA|导师QA]]`。
3. **人机分区保护**：`save-bundle` 更新 AI 区域时完整保留 `<!-- USER-NOTES-START -->` 之后的手写内容与过招复盘；`02_My_Ideas/` 永远只新建不覆盖。
