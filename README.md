# 科研-现在就出发（Research, Let's Go!）

<p align="center">
  <strong>AI 深度读论文 × Obsidian 本地 Markdown 科研知识库管理 Agent Skill</strong><br/>
  <sub>让 AI 替你查真文献、拆「贡献→方法→证据」归因、练组会问答；让 Obsidian 用纯本地 <code>.md</code> 双链与免插件看板，把每一篇论文和每天的科研想法沉淀成你自己的知识库。</sub>
</p>

<p align="center">
  简体中文 | <a href="./README_EN.md">English</a>
</p>

<p align="center">
  <img alt="AI Paper Reading + Obsidian Markdown" src="https://img.shields.io/badge/Workflow-AI_Paper_Reading_%C3%97_Obsidian_Markdown-7c3aed" />
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Zero_Plugins_Native_Bases-6f42c1" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

## 为什么做这个 Skill？

做这个项目的初衷，一方面是观察到身边很多同学在科研起步时反复卡在同样的痛点上：
1. **在聊天框里读论文“读完就散”**：方向模糊时搜不准文献，AI 总结完一堆话留在网页历史里，看不清结论背后到底有多少真实证据支撑，过两周写开题或准备组会时根本翻不到；
2. **自己管 Obsidian 库“太重难坚持”**：手动排版 `.md` 笔记太费时间，不知道每天怎么记科研进展，AI 生成的内容还容易覆盖手写心得、或者跟自己的原创想法混成一团。

把这些痛点，加上我自己之前搜集整理的一批科研 Skills 和日常真实使用体验攒在一起，我就想干脆做一套真正顺手好用的开源工作流：**让 AI 在前面负责硬核查文献、拆证据归因、陪练导师提问；让零依赖脚本在后面当“图书管理员”，把所有产出干净安全地管进本地 Obsidian `.md` 知识库里**，一套 `SKILL.md` 真源同步跑通 **Antigravity、Claude Code、OpenAI Codex CLI 与 ChatGPT**。

至于为什么叫**「科研-现在就出发」**——碰巧我自己特别喜欢看综艺《现在就出发》，看的时候总觉得里面几位的性格分工和互怼默契，简直天生就是一套互补的“科研协作团”（有人老谋深算把控大局、有人把关硬菜质量、有人情绪稳定专核细节、有人敢唱反调打破滤镜、也有人替新手问出最朴素的疑惑）。于是我把这些鲜明的性格特质提炼总结成 8 个科研角色代号，再融合身边同学与我自己的科研经验，最终磨出了这一个 Skill。

> [!note] 粉丝向非盈利声明
> 我本人纯粹是《现在就出发》的节目粉丝。本项目中所有角色均仅借用趣味代号承载科研分工方法论（全程零真实人名），项目以 MIT 协议完全免费开源，**纯粹出于科研交流与用爱发电，绝不通过本项目进行任何商业盈利**。

**快速文档入口**：[完整使用指南（USER_GUIDE.md）](./docs/USER_GUIDE.md) ｜ [Obsidian 建库与老库接入教程（OBSIDIAN_SETUP.md）](./docs/OBSIDIAN_SETUP.md)

---

## 一、AI × Obsidian 是如何分工协作的？

```mermaid
flowchart LR
    A["你发一句指令<br/>给方向 / 丢 PDF / 聊实验"] --> B["AI 8人科研出发团<br/>找真文献 · 拆证据归因 · 模拟审稿 · 理日结"]
    B --> C["save_to_obsidian.py 安全闸门<br/>写前严校 YAML · DOI/arXiv 防撞名 · 保护手写区"]
    C --> D["你的本地 Obsidian (.md 纯文本库)<br/>自动织双链 · 原生 Bases 看板 · 100% 本地数据主权"]
```

### 落进你 Obsidian 里的 `.md` 目录长什么样？（一区冲刺工作台：一中枢 · 三核心库）

运行一次初始化脚本，即可在任意空白目录（或你已有的老库子目录）建立零插件开箱即用的 Markdown 工作台，**每个目录内均自带专属 `README` 新手使用指南与模板**：

```text
<你的 Obsidian Vault>/
├── 00_Dashboard/                       # 【总控中枢：全景导航、课题记忆与免插件看板】
│   ├── Welcome_Home.md                 # 开箱总导航（含 Skill 玩法、8 人分工与高频口令速查）
│   ├── Research_Memory.md              # 课题主线与硬约束记忆卡（AI 跨对话自动对齐，永不误覆盖）
│   ├── Paper_Dashboard.base            # 原生 Bases 看板 1：按领域/优先级/审稿结论筛查论文与概念卡
│   ├── Ideas_Dashboard.base            # 原生 Bases 看板 2：集中管理原创点子与待问导师问题
│   └── WorkLog_Dashboard.base          # 原生 Bases 看板 3：按日期与项目查看每日推进与周复盘
├── 01_AI_Papers/                       # 【核心库 1：别人做了什么 — AI 论文阅读库】
│   ├── README_论文阅读库指南.md
│   ├── Domains/                        # 领域知识地图 MOC（上方已读演进表 ＋ 下方待读候选队列）
│   ├── Concepts/                       # 按需沉淀的跨论文核心概念词卡
│   └── Notes/
│       └── 2026-Wu-SpaceMind/          # 每篇论文独立成包，按需生成 1–3 份互链 .md：
│           ├── 2026-Wu-SpaceMind_Brief.md      # 1 分钟概览 + 导师定性 + BibTeX/国标引用
│           ├── 2026-Wu-SpaceMind_Notes.md      # 贡献→方法→证据归因审计 + 顶刊模拟审稿
│           └── 2026-Wu-SpaceMind_AdvisorQA.md  # 导师高频提问折叠自测 + 救场口语攻略
├── 02_My_Ideas/                        # 【核心库 2：我可以做什么 — 人类原创主权区】
│   ├── README_我的想法库指南.md
│   ├── Inbox/                          # 一句话零负担闪念速记
│   ├── Sparks/                         # 带先例排雷与 E0 量级判定的立题卡（自动双链回论文）
│   └── Questions/                      # 待请教导师的困惑（附初步猜测）
├── 03_Daily_Logs/                      # 【核心库 3：我推进了什么 — 每日工作与周复盘】
│   ├── README_每日工作与周复盘指南.md
│   ├── 2026-12-01 多终端耦合建模.md     # 对话即归档：收工前一句指令生成主题式日结
│   └── 2026-W49 周复盘与周报草稿.md    # 周末汇总近 7 天进展入库，并在对话框向你汇报
└── 99_Templates/                       # 【手动模板工具箱：Obsidian 原生模板即插即用】
    └── README_模板使用指南.md
```

### 专为 Obsidian Markdown 打磨的 5 项硬核保障

1. **100% 本地纯文本 `.md` ＋ 零第三方插件依赖**：基于标准 YAML Properties、`[[Wikilinks]]`、Callout、Mermaid 与 Obsidian 原生 **Bases（`.base`）数据库看板**，不装 Dataview / Templater 也能跑满全套体验；老库只需改 3 行路径映射即可无损接入。
2. **AI 笔记与个人原创物理隔离**：`01_AI_Papers/`（他山之石）与 `02_My_Ideas/`（原创主权）严格分家，未经你明确指令 AI 绝不改删想法库文件。
3. **手写批注保护锁（`<!-- USER-NOTES-START -->`）**：每篇 `.md` 笔记底部都预留手写保护区，AI 重新生成或升级同一篇论文时，你在保护区写的心得、吐槽和复盘**原封不动保留**。
4. **DOI / arXiv ID 论文唯一身份防撞 ＋ 写前严校 YAML 与跨模型文风/结构门禁**：两篇不同论文哪怕同年同姓撞了简称，脚本也会自动追加 `-arxiv-<ID>` 或 `-doi-<hash>` 分目录并重写内部 `[[双链]]`，**绝不覆盖旧正文、绝不串用手写笔记**；同时内置确定性 **Style & Slot-Contract Linter**，在写盘前自动拦截坏 YAML、公关套话（赋能/抓手等）、随意俚语、标题装饰 Emoji 以及部分模型偷懒缩水的残缺大纲，确保不同同学使用不同 AI 模型也能产出质量一致的严谨 `.md` 笔记。
5. **跨对话课题记忆 ＋ 跨专业鼠标悬停术语词典（ScholarPhi 风格）**：`Research_Memory.md` 不仅记录研究方向与实验约束（自动触发 **A/B/C 精读优先级**），还支持记录**本科/前置学科背景**——阅读跨领域论文时，自动给出严谨的核心机制输入输出界定与前置学科同构映射（附类比适用边界与同名异义辨析），沉淀至 `01_AI_Papers/Concepts/`；在 Obsidian 阅读笔记时**将鼠标悬停于双链词条即可浮窗查阅**，配合只读 `vault-status` 体检确保全库双链完整。

---

## 二、AI 读论文与全前半程科研核心能力

- **招牌能力：「贡献 → 方法 → 证据」三联溯源与归因审计**：不写公关腔水词摘要，将作者声称的每条贡献直接拉线到方法模块与消融实验表，帮初学者看清结论有多少真凭实据、涨点究竟来自核心机制还是大底座外围红利（未剥离一律直标**「归因未验证」**）。
- **四阶段按需串联，绝不强塞长文**：
  - **Stage 1 · 四步漏斗找文献与点子查重（`scripts/search_papers.py`）**：免 API Key 直连 **OpenAlex + arXiv + Crossref + Semantic Scholar** 四源——`probe` 把模糊中文说法锚定到英文学术真名 → `--blocks` 正交概念块双路检索（分新方向摸底与组合点子拆块排雷） → `snowball` 双向引文滚雪球 → 四源去重验真（灰区一律踢出，还可导出**中国知网专业检索 / WOS** 布尔检索式），写入领域页待读队列。
  - **Stage 2 · 单篇按需速览 / 精读 & 仅摘要护栏**：默认只出轻量 `_Brief.md`；按需展开 `_Notes.md` 深度精读与 `CRITICAL/MAJOR/MINOR` 审稿；**仅提供摘要时（`input_scope: "abstract-only"`）强制只拆作者主张与待核查清单，暂缓一切审稿评级**。
  - **Stage 3 · 组会准备与模拟导师一对一过招**：生成折叠自测问答 `_AdvisorQA.md`，支持 4 种真实导师心态单题追问（每次 1 题）与复盘归档。
  - **Stage 4 · 跨论文找 Gap、立题 MVP 与每日科研管家**：跨多篇已读 `.md` 织横向对比矩阵 → `E0` 最小量级估算与 2–3 天证伪探针 → F1–F10 止损审查；收工前一句指令把当天工作对话压成 `YYYY-MM-DD 主题.md`，周末一键汇总周报草稿。
- **按需调度的 8 位协作角色 ＋ 单一真源跨端同步**：
  - 全程采用带专属图标角色代号、零真实人名（**🦊 老狐狸、👨‍🍳 掌勺大厨、🦸 superhero、⚔️ 大将军、🦊 小狐狸、🎭 显眼包、🐋 鲸鱼、🐰 纯良小白兔**），单轮仅按需调度最对口的 2–3 位，章节标题清爽不堆装饰 Emoji；
  - 支持轻量单点细节答疑（直答带原文锚点，不强制写盘）；本地与 ChatGPT 共享单一真源（`build_chatgpt_pack.py --check` CI 强制零漂移校验，仅 10 份核心知识文件）。

---

## 三、3 分钟快速开始

### 1. 克隆仓库并初始化你的 Obsidian `.md` 知识库

```bash
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go

# 复制本地路径配置（已在 .gitignore 忽略，绝不泄露本机隐私路径）
cp obsidian.config.example.json obsidian.config.local.json
# 打开 obsidian.config.local.json，把 vault_path 填成你的 Obsidian 库绝对路径

# 一键生成「一中枢 · 三核心库」、各目录 README 指南与原生 Bases 看板（绝不覆盖已有文件）
python3 scripts/init_obsidian_vault.py
```

### 2. 挂载到你常用的 AI 客户端

```bash
# 本地 Agent：一键软链到 Antigravity + Claude Code + Codex CLI
bash scripts/install.sh --target all --scope global

# ChatGPT 网页端（Custom GPT / Projects）：一键生成指令与 10 份知识库上传包
python3 scripts/build_chatgpt_pack.py
```

分平台详细图文与老库接入说明见：[完整使用指南](./docs/USER_GUIDE.md) ｜ [Obsidian 配置教程](./docs/OBSIDIAN_SETUP.md) ｜ [Antigravity](./adapters/antigravity/README.md) ｜ [Claude Code](./adapters/claude-code/README.md) ｜ [GPT (Codex & ChatGPT)](./adapters/gpt/README.md)

### 3. 直接复制这几句口令开跑

- **建课题记忆卡（建好后读论文自动打 A/B/C 优先级）**：
  `帮我建立课题记忆：我的研究方向是【填写你的方向】，硬件/实验约束是【填写约束】`
- **模糊方向找真文献（自动验真写入 Obsidian 领域待读队列）**：
  `用 research-lets-go 帮我调研【模糊方向或点子】，主线综述和反面先例都要，核验通过后写进 Obsidian 领域待读队列`
- **精读本地 PDF 并归档 `.md` 笔记**：
  `用 research-lets-go 精读 /path/to/paper.pdf，重点拆贡献-方法-证据归因并存进我的 Obsidian 库`
- **每天收工归档日结 & 周末汇总周报**：
  `把咱们今天推进的内容整理成科研日结存进 Obsidian` ／ `帮我做本周科研复盘和知识库体检`

---

## 四、仓库结构

```text
research-lets-go/
├── SKILL.md                           # 通用核心 Skill（agentskills.io 标准，本地与 ChatGPT 单一真源）
├── docs/
│   ├── USER_GUIDE.md                  # 完整使用指南与全场景口令速查
│   └── OBSIDIAN_SETUP.md              # Obsidian 建库、老库映射与落盘命令教程
├── references/
│   ├── cross-disciplinary-bridge.md   # 跨专业衔接：核心机制输入输出、前置学科同构映射、同名异义辨析与悬停概念卡
│   ├── daily-log-and-vault.md         # Obsidian 日常管家：课题记忆卡、主题日结、想法演进与周复盘体检
│   ├── literature-search.md           # Stage 1：术语探针、概念块检索、双向滚雪球、四源去重与检索式导出
│   ├── cross-paper-ideation.md        # Stage 4：跨论文对比矩阵、E0 量级判定、F1-F10 止损与 MVP 提案
│   ├── supervisor-mindset.md          # 导师心法：定性、L0-L4 证据、归因纪律、CRITICAL/MAJOR、五维立题
│   ├── humanizer-style.md             # 去 AI 味写作约束
│   ├── agents-roster.md               # 8 人科研出发团花名册与阶段路由表
│   ├── reading-workflow.md            # 速览 / 精读 / 组会准备 / 完整三件套内容规范（含仅摘要护栏）
│   ├── obsidian-format.md             # Obsidian 目录结构、DOI/arXiv 身份与严格 YAML Schema 规范
│   └── advisor-qa-playbook.md         # 9 类质疑、4 种提问风格、组会演练与研究设想评估手册
├── scripts/
│   ├── search_papers.py               # 零依赖四源检索/术语探针/引文滚雪球/去重/知网与WOS检索式导出
│   ├── init_obsidian_vault.py         # 初始化 Obsidian 一中枢三核心库、各目录 README 与原生 Bases 看板
│   ├── save_to_obsidian.py            # 严校 YAML 与文风结构门禁、DOI/arXiv 防撞、日结/周复盘/只读体检
│   ├── install.sh                     # 一键软链安装到 Antigravity / Claude Code / Codex CLI
│   └── build_chatgpt_pack.py          # 自动抽取同步并校验 ChatGPT Custom GPT / Projects 上传包
├── adapters/                          # Antigravity / Claude Code / GPT 平台适配说明与打包产物
├── obsidian.config.example.json       # Obsidian 路径与自定义目录映射配置模板
├── CONTRIBUTING.md                    # 贡献指南
├── CHANGELOG.md                       # 版本变更日志
└── LICENSE                            # MIT License
```

---

## 参与贡献与致谢

- 欢迎提 Issue 或 PR 参与完善规则、脚本与多端适配，详见 [CONTRIBUTING.md](./CONTRIBUTING.md)。
- **方法论灵感致谢**：
  - S. Keshav (*How to Read a Paper*) 与 Andrew Ng (CS230) 论文阅读方法；
  - [HKUSTDial/Supervisor-Skills](https://github.com/HKUSTDial/Supervisor-Skills) 的资深导师评审、立题评估与 Rebuttal 心态框架；
  - 开源学术检索与知识库社区的探索-验真分离、概念块检索及课题记忆思路（[OpenAlex](https://openalex.org/) / Crossref / arXiv / Semantic Scholar 开放元数据生态）；
  - [blader/humanizer](https://github.com/blader/humanizer) 与中文社区去 AI 味写作实践；
  - [Agent Skills Open Specification](https://agentskills.io/)。

---

## License

本项目采用 [MIT License](./LICENSE) 开源。
