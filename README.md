# 科研-现在就出发（Research, Let's Go!）

<p align="center">
  <strong>一套「AI 深度读论文 × Obsidian 本地知识库」共同管理方法与开源 Agent Skill</strong><br/>
  <sub>不止于单篇论文解读，也不止于静态笔记模板——让每一次文献检索、归因精读、术语破壁与组会复盘，实时生长为你本地 Obsidian 库中结构严谨、双链互通的个人学术资产。</sub>
</p>

<p align="center">
  简体中文 | <a href="./README_EN.md">English</a>
</p>

<p align="center">
  <img alt="Co-Management: Paper Reading x Obsidian Vault" src="https://img.shields.io/badge/Methodology-Paper_Reading_%C3%97_Obsidian_Co--Management-7c3aed" />
  <img alt="Agent Skills Spec" src="https://img.shields.io/badge/Agent_Skills-SKILL.md_Spec-2ea44f" />
  <img alt="Platforms" src="https://img.shields.io/badge/Platforms-DeepSeek_Harness_%7C_Kimi_Code_%7C_ZCode_%7C_Antigravity_%7C_Claude_Code_%7C_Codex_%7C_ChatGPT-0969da" />
  <img alt="Obsidian" src="https://img.shields.io/badge/Obsidian-Zero_Plugins_Native_Bases-6f42c1" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-blue" />
</p>

---

## 为什么做这个 Skill？（项目初衷）

在科研起步和日常文献积累中，「怎么用 AI 读透论文」和「怎么用 Obsidian 管好知识库」往往被割裂成两件孤立的事，身边很多同学（包括我自己）反复卡在三类痛点上：

1. **只靠聊天框读论文——“读时觉得全懂，合上网页就散，组会一问就慌”**：
   - 方向模糊时搜不准文献，还时刻担心 AI 编造假引用；
   - AI 默认生成的总结充斥套话，看不出作者声称的贡献背后到底有多少真实消融证据支撑；
   - 本硕跨专业转方向时，面对陌生领域术语与局部符号无从下手；
   - 不同同学使用的 AI 模型不同，产出的笔记文风与详略参差不齐，过两周写开题或准备组会时，散落在几十个网页会话里的记录根本无法横向对比与复盘。
2. **只靠手动维护 Obsidian 库——“建库一时爽，排版归档难坚持”**：
   - 许多同学认同本地纯文本 `.md` 和双链网络最适合做长线学术积累，但装插件、调语法、手填 YAML 属性的维护成本太高，一忙实验就断更；
   - 直接把 AI 回复复制进 Obsidian，不仅格式混乱、断链频发，重跑更新同一篇论文时还极易覆盖自己手写的批注心得，或者把“别人的文献结论”与“自己的原创想法”混成一团，最终让知识库沦为只进不出的收藏夹。
3. **缺少一套「读」与「管」一体演进的工作法**：
   - 市面上常见要么是只管单次输出的“读论文 Prompt”，要么是不管内容生产的“空壳 Obsidian 模板库”，两者之间缺少标准化的数据契约与安全落盘机制。

基于这些真实的科研痛点，我将自己长期搜集打磨的科研方法论与日常实践整合成这套**「读论文 × Obsidian 知识库共同管理方法」**：

- **在「读论文」一端建立学术标尺**：覆盖四源真文献检索、跨专业术语衔接、「贡献 → 方法 → 证据」归因审计、模拟审稿、导师组会追问与跨论文立题对比，让每次阅读都有据可查；
- **在「管 Obsidian 库」一端筑牢工程护栏**：用零依赖 Python 脚本充当“知识库守门员”，在落盘前自动完成严格 YAML 校验、跨模型学术文风与结构门禁、DOI/arXiv 同名防撞、手写批注保护锁与双链织网，并把研究方向记忆、概念悬停词典与每日/每周科研推进统一纳入纯本地 `.md` 体系。
- **一套 `SKILL.md` 单一真源跨平台通用（含国产三大智能体生态原生适配）**：无论你使用 **DeepSeek Harness (`dsh`)、Kimi Code (`kimi`)、ZCode（智谱 GLM），还是 Antigravity、Claude Code、OpenAI Codex CLI 与 ChatGPT**，都能按同一套规范持续喂养同一个本地 Obsidian 知识库——**把流水的 AI 对话，真正沉淀为铁打的个人科研体系。**

至于项目名称与内部 8 个协作角色代号，仅借用了综艺《现在就出发》中性格互补、敢于互怼求真的团队分工意象，将其抽象为把控全局、深挖细节、唱反调排雷与新手破壁等学术审视视角。

> [!note] 开源与非盈利说明
> 本项目仅借用趣味角色代号承载科研分工方法论（全程零真实人名），基于 MIT 协议完全免费开源，仅供科研方法交流，无任何商业盈利行为。

**快速文档入口**：[完整使用指南（USER_GUIDE.md）](./docs/USER_GUIDE.md) ｜ [Obsidian 建库与老库接入教程（OBSIDIAN_SETUP.md）](./docs/OBSIDIAN_SETUP.md)

---

## 一、核心方法论：「读论文」与「管 Obsidian 库」如何共同管理？

这套方法的核心不是把聊天记录简单导出成文件，而是让 **AI 阅读分析流** 与 **Obsidian 本地知识库结构** 一一咬合、双向闭环：

- **从知识库反哺阅读（库 → AI）**：Obsidian 中的 `Research_Memory.md`（课题主线、硬件约束、前置学科背景）和 `Domains/<Domain>.md`（领域已读矩阵）为 AI 提供持久上下文，决定每篇新论文的 **A/B/C 精读投入度**、跨专业术语类比基准与横向对比坐标；
- **从阅读沉淀回知识库（AI → 库）**：单篇速览/精读、跨论文通用术语卡、组会问答、原创灵感与每日推进，全部经过 `save_to_obsidian.py` 的结构与文风校验后，精准分流至对应的本地目录并自动建立双向链接。

```mermaid
flowchart LR
    M["00_Dashboard 课题记忆与领域地图<br/>提供课题方向 · 前置专业 · 已读坐标"] --> B
    A["日常科研输入<br/>查方向 / 读 PDF / 问细节 / 记进展"] --> B["AI 论文精读与科研分析引擎<br/>验真文献 · 归因审计 · 术语破壁 · 模拟组会"]
    B --> C["save_to_obsidian.py 质量与安全门禁<br/>严校 YAML · 跨模型文风门禁 · 身份防撞 · 护手写区"]
    C --> D["本地 Obsidian 纯文本 .md 知识库<br/>论文库 · 原创库 · 日结台账 · 悬停词典 · 原生看板"]
    D -. "持续累积跨论文认知" .-> M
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
│   ├── Briefs/                         # Stage 1R 前沿雷达简报（weekly-radar_*.md/.html 与 _data/ JSON 真源，可自定义路径）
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
  - **Stage 1 · 单篇精准定位（`locate`）与四步精准找文献（`scripts/search_papers.py`）**：免 API Key 直连 **OpenAlex + arXiv + Crossref + Semantic Scholar** 四源——找特定某篇论文时直走 `locate`（锁标题字段 + 首字母缩写对齐，一步命中不绕弯）；调研方向时走 `probe` 锚定英文真名 → `--blocks` 正交概念块（默认锁死 OpenAlex `title_and_abstract.search` 严交集、跨源 `block_coverage` 硬筛与 `--exclude` 负向排噪，彻底告别“先搜出一堆跨界废论文”）→ `snowball` 双向滚雪球 → 四源去重验真（附**中国知网专业检索 / WOS** 检索式），写入领域待读队列。
  - **Stage 1R · 前沿雷达（每周论文推荐与学术新闻，[weekly-radar.md](./references/weekly-radar.md)）**：按 `7–14` 天窗口对外巡检顶刊 ISSN / arXiv 新论文与 RSS/Atom、GitHub Releases 学术动态，严守 `L1–L3` 证据分级、撤稿核验与 **`N1/N2` 信源门禁**（`N3` 社区热榜仅作线索禁直引），输出**双格式简报**（HTML 深度阅读版 ＋ Obsidian Markdown 索引版 ＋ `_data/` JSON 真源，重渲染自动保留手写保护区）。支持对话式 3 步订阅向导与 `search_papers.py lookup-venue` 反查期刊 `issn_l`、可选 Obsidian Notes / 只读 Zotero 联合去重（`--include-vault-notes` / `--include-zotero`，`IN_ZOTERO` 状态），以及显式 `--sync-candidates` 将精选条目经 `save-candidates` 同步至领域待读队列；提供跨学科起点预设 [extras/radar-presets/](./extras/radar-presets/) 与可选定时自动化模板 [extras/weekly-radar/](./extras/weekly-radar/README.md)。
  - **从零开题逆向降维 · 找最基础数据/标准算例与《L0 底层最小仿真规格书》（`baseline-hunt`）**：当所选前沿论文被导师评价“太复杂、先找最基础的数据做最底层仿真”时，自动砍除非核心耦合层，逆向溯源高被引基石原型文献，并准确界定课题属于 `Type-A 公开最小标准数据集`、`Type-B 标准机理参数与典型工况算例`（避免在控制/机器人等机理课题里盲找不存在的 `.csv` 数据包）还是 `Type-C 已知真值合成信号`，输出含三条跑通验收判据的《L0 底层最小仿真规格书》归入 `02_My_Ideas/Sparks/`。
  - **Stage 2 · 单篇按需速览 / 精读 & 仅摘要护栏**：默认只出轻量 `_Brief.md`；按需展开 `_Notes.md` 深度精读与 `CRITICAL/MAJOR/MINOR` 审稿；**仅提供摘要时（`input_scope: "abstract-only"`）强制只拆作者主张与待核查清单，暂缓一切审稿评级**。
  - **Stage 3 · 组会准备与模拟导师一对一过招**：生成折叠自测问答 `_AdvisorQA.md`，支持 4 种真实导师心态单题追问（每次 1 题）与复盘归档。
  - **Stage 4 · 跨论文找 Gap、立题 MVP 与每日科研管家**：跨多篇已读 `.md` 织横向对比矩阵 → `E0` 最小量级估算与 2–3 天证伪探针 → F1–F10 止损审查；收工前一句指令把当天工作对话压成 `YYYY-MM-DD 主题.md`，周末一键汇总周报草稿。
- **轻重分离的真多智能体并发编排 ＋ 单一真源跨端同步**：
  - 全程采用带专属图标角色代号、零真实人名（**🦊 老狐狸、👨‍🍳 掌勺大厨、🦸 superhero、⚔️ 大将军、🦊 小狐狸、🎭 显眼包、🐋 鲸鱼、🥫 午餐肉**），章节标题清爽不堆装饰 Emoji；
  - **真并行 Subagent 扇出（UI 可见）＋ 国产主力底座专项校准**：在 **DeepSeek Harness (`dsh` 原生 `subagent`)、Kimi Code（`Agent` + `rlg-*` 禁写子代理）、ZCode（`.zcode/agents/rlg-*`）、OpenAI Codex（`spawn_agent`/`wait_agent` + `.codex/agents/rlg-*.toml` + `agents/openai.yaml`）、Claude Code（`Task` + `rlg-*`）、Antigravity（`invoke_subagent`）** 中，文献调研、逆向降维、深度精读（上下文物理隔离独立盲审，防自我放水）与跨论文立题会**真正并发拉起 2–3 个只读子智能体**（主线程独占调用 `save_to_obsidian.py` 安全落盘）；同时内置针对 DeepSeek、Kimi、智谱 GLM 的**防 `<think>` 掏空正文、防长文审稿温和化、防 `_Brief` 列表碎片化、防基金申报书公文套话及 Heredoc 零转义写盘**校准（`build_chatgpt_pack.py --check` CI 强制零漂移校验，共 15 份核心知识文件）。

---

## 三、3 分钟快速开始

### 1. 克隆仓库并初始化你的 Obsidian `.md` 知识库

```bash
git clone https://github.com/Xinhui-Luo/research-lets-go.git
cd research-lets-go

# 方式 A：标准零插件建库（原生 Bases 看板 + 自动保存本地路径配置，已在 .gitignore 忽略）
python3 scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config

# 方式 B：一步装齐「出发山海启动台 + 交互式论文控制台 + 官方 Dataview 插件（自动开启 JS 查询并固定启动台）」
python3 scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config --with-extras
```

### 2. 挂载到你常用的 AI 客户端（Windows / macOS / Linux 全支持）

```bash
# 推荐（Windows / macOS / Linux 通用，Windows 免管理员权限自动创建目录联接与硬链）
# 加 --with-pdf-tools 可顺手安装约 15MB 轻量 pymupdf，配合 scripts/extract_pdf.py 省 65%–85% 读 PDF Token
# 若同级目录已克隆姊妹技能（journal-presets / cite-guard / eq2word / tab2word），追加 --with-suite 可一键装齐 5 技能全家桶
python scripts/install.py --target all --scope global --with-pdf-tools

# Windows PowerShell 也可直接运行包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target all --with-pdf-tools

# macOS / Linux 亦兼容原 Bash 安装脚本（也可单装：--target deepseek-harness | kimi | zcode | antigravity | claude-code | codex；同样支持 --with-suite）
bash scripts/install.sh --target all --scope global

# 检查本机安装链接、Obsidian 配置与省 Token PDF 解析后端就绪状态
python scripts/install.py --check-env

# 网页端与国产 API 客户端（ChatGPT Projects & Plugins / Cherry Studio / Kimi+ / 智谱清言）：
# 一键生成指令与 15 份知识库上传包（加 --plugin-zip 导出单技能插件 ZIP；加 --suite-plugin-zip 导出 5 技能全家桶插件 ZIP）
python scripts/build_chatgpt_pack.py
```

分平台详细图文与老库接入说明见：[完整使用指南](./docs/USER_GUIDE.md) ｜ [Obsidian 配置教程](./docs/OBSIDIAN_SETUP.md) ｜ **[DeepSeek Harness](./adapters/deepseek-harness/README.md)** ｜ **[Kimi Code](./adapters/kimi/README.md)** ｜ **[ZCode (智谱 GLM)](./adapters/zcode/README.md)** ｜ [Antigravity](./adapters/antigravity/README.md) ｜ [Claude Code](./adapters/claude-code/README.md) ｜ [GPT (Codex & ChatGPT)](./adapters/gpt/README.md)

### 3. 直接复制这几句口令开跑

- **建课题记忆卡（建好后读论文自动打 A/B/C 优先级）**：
  `帮我建立课题记忆：我的研究方向是【填写你的方向】，硬件/实验约束是【填写约束】`
- **从零开题被嫌“论文太复杂”时逆向降维找基础数据/标准算例**：
  `老师说这篇 /path/to/paper.pdf 太复杂，让我找最基础的数据做最底层的仿真，请帮我做逆向降维并生成 L0 底层仿真规格书`
- **模糊方向找真文献（自动验真写入 Obsidian 领域待读队列）**：
  `用 research-lets-go 帮我调研【模糊方向或点子】，主线综述和反面先例都要，核验通过后写进 Obsidian 领域待读队列`
- **配置/运行每周前沿雷达（新论文推荐 + `N1/N2` 学术新闻双格式简报）**：
  `用 research-lets-go 帮我走 3 步订阅向导配置前沿雷达（我关注【方向】和【3–5 本期刊】），或按现有配置跑本周前沿简报`
- **精读本地 PDF 并归档 `.md` 笔记**：
  `用 research-lets-go 精读 /path/to/paper.pdf，重点拆贡献-方法-证据归因并存进我的 Obsidian 库`
- **每天收工归档日结 & 周末汇总周报**：
  `把咱们今天推进的内容整理成科研日结存进 Obsidian` ／ `帮我做本周科研复盘和知识库体检`

---

## 四、仓库结构

```text
research-lets-go/
├── SKILL.md                           # 通用核心 Skill（agentskills.io 标准，本地与 ChatGPT 单一真源）
├── agents/
│   └── openai.yaml                    # OpenAI Codex 官方技能界面配置与快捷触发指令
├── docs/
│   ├── USER_GUIDE.md                  # 完整使用指南与全场景口令速查
│   └── OBSIDIAN_SETUP.md              # Obsidian 建库、老库映射与落盘命令教程
├── references/
│   ├── deepseek-domestic-tuning.md    # DeepSeek Harness (dsh) 与国产推理模型防 <think> 缩水、防申报书腔及 Heredoc 写盘规范
│   ├── subagent-orchestration.md      # 跨平台真并行 Subagent 扇出协议、隔离盲审与单写者落盘规范
│   ├── baseline-deconstruction.md     # 从零开题降维：复杂论文剥洋葱、Type-A/B/C 基础数据寻源与 L0 底层仿真规格书
│   ├── cross-disciplinary-bridge.md   # 跨专业衔接：核心机制输入输出、前置学科同构映射、同名异义辨析与悬停概念卡
│   ├── daily-log-and-vault.md         # Obsidian 日常管家：课题记忆卡、主题日结、想法演进与周复盘体检
│   ├── literature-search.md           # Stage 1：术语探针、概念块检索、双向滚雪球、四源去重与检索式导出
│   ├── weekly-radar.md                # Stage 1R：前沿雷达 3 步订阅向导、ISSN 巡检、N1/N2 新闻与 HTML/MD 双格式简报
│   ├── cross-paper-ideation.md        # Stage 4：跨论文对比矩阵、E0 量级判定、F1-F10 止损与 MVP 提案
│   ├── supervisor-mindset.md          # 导师心法：定性、L0-L4 证据、归因纪律、CRITICAL/MAJOR、五维立题
│   ├── humanizer-style.md             # 去 AI 味写作约束
│   ├── agents-roster.md               # 8 人科研出发团花名册与阶段路由表
│   ├── reading-workflow.md            # 速览 / 精读 / 组会准备 / 完整三件套内容规范（含仅摘要护栏）
│   ├── obsidian-format.md             # Obsidian 目录结构、DOI/arXiv 身份与严格 YAML Schema 规范
│   ├── zotero-workflow.md             # 可选本地 Zotero 只读唯一身份桥接与官方 JS 集合同步核验规范
│   └── advisor-qa-playbook.md         # 9 类质疑、4 种提问风格、组会演练与研究设想评估手册
├── scripts/
│   ├── search_papers.py               # 零依赖四源检索/单篇定位/术语探针/引文滚雪球/ISSN 反查与巡检/去重/检索式导出
│   ├── fetch_news.py                  # Stage 1R：RSS 2.0 / Atom 学术新闻与 GitHub Releases 只读抓取与 N1–N3 门禁
│   ├── radar_brief.py                 # Stage 1R：前沿雷达跨期/Notes/Zotero 联合去重、校验、双格式渲染与可选候选同步
│   ├── extract_pdf.py                 # 轻量省 Token PDF 预处理（outline/brief/去参考文献保附录/按页出图）
│   ├── zotero_bridge.py               # 可选只读 Zotero 身份桥接（锁库快照兜底、个人库限定、官方 JS 集合同步与核验）
│   ├── init_obsidian_vault.py         # 初始化 Obsidian 一中枢三核心库、各目录 README 与原生 Bases 看板
│   ├── save_to_obsidian.py            # 严校 YAML 与文风结构门禁、Zotero/DOI/arXiv 防撞、日结/周复盘/只读体检
│   ├── install.py                     # Windows / macOS / Linux 跨平台安装器（Windows 免管理员目录联接 + 可选轻量 PDF 依赖）
│   ├── install.ps1                    # Windows PowerShell 快捷安装包装脚本
│   ├── install.sh                     # macOS / Linux Bash 一键软链脚本
│   └── build_chatgpt_pack.py          # 自动抽取同步并校验 ChatGPT / DeepSeek 专属提示词与知识库包
├── extras/
│   ├── departure-home/                # 可选进阶扩展：Obsidian DataviewJS「出发山海」4 套日夜透明像素场景启动台 + 随手灵感速记
│   ├── paper-console/                 # 可选进阶扩展：Obsidian DataviewJS 交互式论文控制台（页内可视化自定义 + 拖拽分栏）
│   ├── radar-presets/                 # 可选跨学科前沿雷达起点预设（ai-ml / robotics-control / biomed-life-sciences）
│   └── weekly-radar/                  # 可选定时自动化模板（Mirasim 薄壳、Task Scheduler、launchd、cron 与预抓取）
├── tests/
│   └── run_regression.py              # 跨平台 18 组离线回归测试（支持 --list / --group / --filter 独立单跑）
├── adapters/                          # DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / GPT 平台适配说明与打包产物
├── obsidian.config.example.json       # Obsidian 路径与自定义目录映射配置模板
├── radar.config.example.json          # 前沿雷达多 Profile 订阅配置模板（本地复制为 radar.config.local.json，已 gitignore）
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

## 科研 Skill 矩阵（Research Skill Suite）

| 项目 | 定位 | 状态 |
| :--- | :--- | :--- |
| **research-lets-go**（本仓库） | 科研前半程：文献检索验真、归因精读、逆向降维开题、Obsidian 知识库 | ✅ 已开源 |
| [eq2word](https://github.com/Xinhui-Luo/eq2word) | 论文公式截图/文本/整篇 PDF → Word 原生可编辑 OMML 公式 | ✅ 已开源 |
| [tab2word](https://github.com/Xinhui-Luo/tab2word) | 论文表格截图/LaTeX/CSV → Word 原生标准学术三线表（零依赖） | ✅ 已开源 |
| [journal-presets](https://github.com/Xinhui-Luo/journal-presets) | 控制·机器人·航空航天 27 个中英文期刊机器可读排版规范底座 | ✅ 已开源 |
| [cite-guard](https://github.com/Xinhui-Luo/cite-guard) | 参考文献防幻觉验真 + 元数据补全 + GB/T 7714 / 期刊格式与 Word `.docx` 导出 | ✅ 已开源 |

> **全家桶一键整合（独立仓库、零上下文膨胀）**：将上述仓库克隆至同一父目录后，本地 CLI 运行 `python scripts/install.py --target all --scope global --with-suite` 一键全部挂载；ChatGPT 端运行 `python scripts/build_chatgpt_pack.py --suite-plugin-zip` 导出单份 **Agent Plugins 1.0 多技能插件 ZIP**（5 个技能各自按需独立加载，`export-bib` 与写作阶段无缝接力）。

---

## License

本项目采用 [MIT License](./LICENSE) 开源。
