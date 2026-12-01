# 科研-现在就出发（Research, Let's Go!）

<p align="center">
  <strong>面向科研入门同学的全前半程科研协作团 Agent Skill：多 Agent 找文献与验真 → 论文精读与归因审计 → 组会导师过招 → 跨论文找 Gap 与立题 MVP（零插件 Obsidian 双库）</strong>
</p>

<p align="center">
  简体中文 | <a href="./README_EN.md">English</a>
</p>

<p align="center">
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Native_Bases_Zero_Plugins-7c3aed" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

大多数论文工具只停在“给单篇 PDF 出中文摘要”：新方向不知道先读哪几篇、搜出来的引用真假难辨、读完分不清真创新还是大底座红利、上组会一被导师追问就卡壳，更串不起从文献到自己立题的闭环。

**科研-现在就出发（`research-lets-go`）** 基于开放的 `SKILL.md` 规范，用一套轻量可移植的 **8 人纯外号科研协作团** 串起科研前半程 4 大阶段（**找文献 → 速览/精读与归因审计 → 组会过招 → 跨论文横评找 Gap 与立题 MVP**），融汇资深导师心法、零依赖学术 API 检索验真、去 AI 味写作约束与 Obsidian 人机双库隔离，一次配置即可在 **Antigravity、Claude Code、OpenAI Codex CLI 和 ChatGPT（Custom GPT / Projects）** 四端同步使用。

> **上手文档直达**：[完整使用指南（USER_GUIDE.md）](./docs/USER_GUIDE.md) ｜ [Obsidian 双库配置教程（OBSIDIAN_SETUP.md）](./docs/OBSIDIAN_SETUP.md)

---

## 核心特性

- **招牌能力：「贡献 → 方法 → 证据」三联溯源与归因审计**：把作者声称的每条贡献直接拉线到方法模块与消融实验，帮初学者判断结论有多少真实证据支撑、性能提升能否归因于核心机制（未剥离大底座/外围因素直标「归因未验证」）。
- **4 阶段科研前半程闭环，按需供给绝不强塞全套**：
  - **Stage 1 · 四步漏斗找文献与零幻觉验真**：针对“方向模糊搜不准”，先跑 `probe` 锚定英文学术真名与种子论文（自动剥离“顶刊/Q1/一区”修饰词）→ 并行派 ⚔️ 大将军（主线/综述）与 🎭 显眼包（反面批评 / 拆开组合点子查先例排雷）跑 `--blocks` 概念块检索 → `snowball` 双向追引文打捞跨学派同构论文 → 🦸 superhero 融合 OpenAlex / arXiv / Crossref / Semantic Scholar 四源去重剔噪（可一键导出知网 CNKI / WOS 专业检索式），写入 `01_AI_Papers/Domains/<Domain>.md` 待读队列。
  - **Stage 2 · 单篇按需速览 / 精读**：默认轻量出 **`_Brief.md`**（1 分钟概览 + 导师定性 + 联动课题记忆卡的条件式 A/B/C + 规范引用）；按需出 **`_Notes.md`**（方法拆解、A1–An 假设、表格反算、贡献-证据归因、`CRITICAL/MAJOR/MINOR` 审稿）；**仅明确要求完整精读/三件套时**才一次产出互链 3 文件。
  - **Stage 3 · 组会准备与模拟导师过招**：按需出 **`_AdvisorQA.md`**（9 类质疑折叠自测 + 连环追问链 + 卡壳三连招），支持 4 种真实导师心态单题实战与复盘追加。
  - **Stage 4 · 跨论文横评找 Gap、立题 MVP 与自稿预审**：`list-domain` 盘点同领域已读 `_Notes.md` → 🦸 superhero 织横向对比矩阵 → 🎭 显眼包设计 `E0` 量级判定与 2–3 天最小证伪探针 → 🦊 老狐狸跑 F1–F10 止损审查（确认后存入 `02_My_Ideas/Sparks/`）；也可切 👨‍🍳 掌勺大厨 ＋ 🦸 superhero 预审自己的实验方案或初稿。
  - **日常管家 · 课题记忆、对话即归档日结与周复盘**：`00_Dashboard/Research_Memory.md` 跨对话记住你的主线与硬约束；收工前一句指令把当天工作压成 `03_Daily_Logs/YYYY-MM-DD 主题.md`（回答推进了什么、证据支持什么、下一步做什么）；周末自动汇总存入 `03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md`（并在对话框明确向你汇报）＋ 只读断链体检。
- **仅摘要与找文献硬护栏**：
  - 未经公开 API / 实时检索核实的论文直接剔除，候选清单仅属 `L2/L3`，**绝不给未读全文的候选打审稿评级**；
  - 单篇仅有摘要时标 `input_scope: "abstract-only"`，只拆作者主张与待核查证据清单，**强制暂缓审稿评级与录用建议**（代码层同步拦截）。
- **Obsidian 写前严格 YAML 校验 ＋ DOI/arXiv 论文身份消歧**：`save_to_obsidian.py` 写盘前先做零依赖严格 YAML 语法与类型校验（非法 YAML 零文件写入）；按 `doi` / `arxiv_id` / 规范化标题识别唯一论文，**不同论文同名撞车自动分目录并重写互链，绝不覆盖正文、绝不串用另一篇论文的 `<!-- USER-NOTES-START -->` 手写保护区**；零插件自带原生 Bases 看板。
- **本地与 ChatGPT 单一真源（Zero-Drift SSOT）**：ChatGPT 指令由 `scripts/build_chatgpt_pack.py` 直接从 `SKILL.md` 的 `SHARED-CORE` 区块自动抽取（控制在 8000 字符与 20 个知识文件红线内），配合 `--check` 在 CI 中强制校对两端一致。
- **按阶段动态调度的 8 人科研出发团**（全员纯外号、零真实人名，单轮只出动 2–3 位，不刷屏）：
  - **🦊 老狐狸**（资深导师：一眼定性、组会拷打、新手先读路线、F1–F10 立题止损）
  - **👨‍🍳 掌勺大厨**（顶刊主审稿人：`CRITICAL/MAJOR/MINOR` 抓大放小、8 维审稿、Rebuttal 必答题与自稿预审）
  - **🦸 superhero**（极度 real、情绪极其稳定的逻辑核验官：T1 API 验真三层去重、L1–L3 证据分级、A1–An 假设、表格反算、归因审计与跨论文矩阵）
  - **⚔️ 大将军**（探路先锋：Stage 1 主线/综述/SOTA 检索、1 分钟 Brief、规范引用、领域演进图）
  - **🦊 小狐狸**（机灵救场王：考场口诀、潜台词解码、四步口语嘴替、卡壳三连招）
  - **🎭 显眼包**（拆台立题手：Stage 1 反面批评/跨界检索、打破顶刊滤镜、五维改进轴与 2–3 天证伪探针立题）
  - **🐋 鲸鱼**（避坑警报器：专抓空洞“未来工作”敷衍、防御性顶嘴与新手常见误解）
  - **🐰 纯良小白兔**（萌新代言人：零基础防劝退质检、整理待请教困惑）
- **插件式 8 大大学学院透镜**（暂不含医学）：`cs-ai`、`ee-info`、`automation-control`、`mechanical-energy`、`materials-chem`、`math-physics`、`econ-management`、`interdisciplinary`（仅用于评审标准与 YAML `school` 字段，不在 Obsidian 建学院目录）。

---

## 快速开始

### 1. 克隆仓库并绑定 Obsidian 库

```bash
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go

# 复制本地配置（该文件已在 .gitignore 中，不会泄露本机路径）
cp obsidian.config.example.json obsidian.config.local.json
# 编辑 obsidian.config.local.json，将 vault_path 改为你的 Obsidian Vault 绝对路径

# 初始化双库目录与原生 Bases 看板（绝不覆盖已有文件）
python3 scripts/init_obsidian_vault.py
```

### 2. 安装到你使用的 AI 平台

```bash
# 本地 Agent：一键软链到 Antigravity + Claude Code + Codex CLI
bash scripts/install.sh --target all --scope global

# ChatGPT 网页端（Custom GPT / Projects）：一键打包指令与 18 份知识库文件
python3 scripts/build_chatgpt_pack.py
```

详细配置说明见：[完整使用指南](./docs/USER_GUIDE.md) ｜ [Obsidian 配置教程](./docs/OBSIDIAN_SETUP.md) ｜ [Antigravity](./adapters/antigravity/README.md) ｜ [Claude Code](./adapters/claude-code/README.md) ｜ [GPT (Codex & ChatGPT)](./adapters/gpt/README.md)

### 3. 按科研阶段发第一条口令试试

- **Stage 1 · 多 Agent 找文献（写入领域待读队列）**：
  `用 research-lets-go 帮我调研【填写你的方向】近 3 年的核心文献，主线综述和反面批评都要，把核验通过的存进 Obsidian 领域待读队列`
- **Stage 2 · 按需速览或精读**（说明研究方向自动触发条件式 A/B/C 评级）：
  `我的研究方向是【填写你的方向】。用 research-lets-go 精读 /path/to/paper.pdf，重点拆贡献-证据归因并存进 Obsidian`
- **Stage 3 · 开启模拟导师过招**（支持 4 种真实导师心态）：
  `模拟导师`
- **Stage 4 · 跨论文找 Gap 与立题 MVP**：
  `基于我 Obsidian 库里【领域名】已读的几篇论文笔记，做一次跨论文横向对比，帮我找 1–2 个能做 2–3 天证伪探针的立题方向`

---

## 仓库结构

```text
research-lets-go/
├── SKILL.md                           # 通用核心 Skill（agentskills.io 标准，本地三端直读）
├── docs/
│   ├── USER_GUIDE.md                  # 完整使用指南与日常口令速查
│   └── OBSIDIAN_SETUP.md              # Obsidian 双库配置教程（新库 & 老库接入）
├── references/
│   ├── daily-log-and-vault.md         # 日常管家：课题记忆卡、YYYY-MM-DD 主题日结、想法演进与周复盘体检
│   ├── literature-search.md           # Stage 1：术语探针、概念块检索、双向滚雪球、四源去重与检索式导出
│   ├── cross-paper-ideation.md        # Stage 4：跨论文对比矩阵、五维空位、F1-F10 止损与 MVP 探针提案
│   ├── supervisor-mindset.md          # 导师心法：定性、L0-L4 证据、归因、CRITICAL/MAJOR、五维立题、F1-F10
│   ├── humanizer-style.md             # 去 AI 味写作约束
│   ├── agents-roster.md               # 8 人科研出发团花名册与全 4 阶段调度表
│   ├── reading-workflow.md            # 单模式与完整三件套内容规范（含仅摘要护栏）
│   ├── obsidian-format.md             # Obsidian 双库、DOI/arXiv 身份、领域候选队列与 YAML 规范
│   ├── advisor-qa-playbook.md         # 9 类质疑、4 种导师心态、过招与新点子体检手册
│   └── disciplines/                   # 插件式大学学院透镜（_INDEX.md + _TEMPLATE.md + 8 大学院）
├── scripts/
│   ├── search_papers.py               # 零依赖免费 T1 检索/验真/三层去重脚本（OpenAlex + arXiv + Crossref）
│   ├── init_obsidian_vault.py         # 初始化双库与原生 Bases 看板
│   ├── save_to_obsidian.py            # 严校 YAML、DOI/arXiv 防撞、单文件/三件套/候选队列/跨论文盘点
│   ├── install.sh                     # 一键软链安装到 Antigravity / Claude Code / Codex
│   └── build_chatgpt_pack.py          # 自动打包与校验 ChatGPT Custom GPT / Projects 上传包
├── adapters/                          # Antigravity / Claude Code / GPT 平台适配说明与打包产物
├── obsidian.config.example.json       # Obsidian 路径与目录映射配置模板
├── CONTRIBUTING.md                    # 贡献指南（欢迎 PR 新增大学学院透镜）
├── CHANGELOG.md                       # 版本变更日志
└── LICENSE                            # MIT License
```

---

## 参与贡献与致谢

- 欢迎提 Issue 或 PR 新增更多大学学院/细分专业透镜，详见 [CONTRIBUTING.md](./CONTRIBUTING.md)。
- **方法论灵感致谢**：
  - S. Keshav (*How to Read a Paper*) 与 Andrew Ng (CS230) 论文阅读方法；
  - [HKUSTDial/Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills) 的资深导师评审、立题评估与 Rebuttal 心态框架；
  - 开源学术检索社区的探索-验真分离思路（如 [OpenAlex](https://openalex.org/) / Crossref / arXiv 开放元数据与三层去重实践）；
  - [blader/humanizer](https://github.com/blader/humanizer) 与中文社区去 AI 味写作实践；
  - [Agent Skills Open Specification](https://agentskills.io/)。

---

## License

本项目采用 [MIT License](./LICENSE) 开源。
