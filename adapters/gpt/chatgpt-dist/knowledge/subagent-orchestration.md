# 自适应多智能体并发编排协议（Native Parallel Subagent Orchestration）

本规范解决「单主线程扮演多视角导致审稿自我放水、文献正反视角互染、长任务串行缓慢」的核心问题。当运行于支持原生子智能体（Subagents）的宿主环境时，主模型担任**总协调官（Main Coordinator）**，在重型科研阶段**真正并发拉起 2–3 个上下文物理隔离的子智能体**协同作业；当处于轻量交互或无子智能体工具的网页端时，自动平滑切换为单线程执行。

---

## 一、跨宿主工具映射表（Host Capability Mapping）

执行任务前，先检测当前会话可用工具集，按以下优先级映射子智能体派生能力：

| 运行平台 / 宿主环境 | 原生子智能体派生工具 | UI 并发状态展示方式 | 降级策略 |
| :--- | :--- | :--- | :--- |
| **DeepSeek Harness (`dsh`)**（CLI / Web 工作台，Cordis 架构） | 在同一轮并发调用 `@deepseek-ai/dsh-tool-subagent` 暴露的 `subagent` 工具（显式传入 `description: "<角色图标+职责>"`、`prompt` 自包含任务书与 `run_in_background: true`，详见 [deepseek-domestic-tuning.md](./deepseek-domestic-tuning.md)） | 会话轨迹实时展示多条 `Tool call · subagent · <description>` 并行执行状态 | 若当前 Profile 未挂载 `dsh-tool-subagent` 则单线程顺序执行 |
| **Kimi Code (`kimi` / `kimi-code`)** | 在同一轮通过 `Agent` 工具并发委派已注册至 `~/.kimi-code/agents/` 的 `rlg-*` 只读专家子智能体（均已配置 `disallowedTools: [Write, Edit]`） | 终端与工作台实时展示多个隔离 Subagent 并行运行进度 | 若禁用子代理则单线程顺序执行 |
| **ZCode（Z.ai / 智谱 GLM 工作台）** | 在同一轮并发委派已注册至 `~/.zcode/agents/`（Settings → Subagents）的 `rlg-*` 只读专家子智能体或 `Explore` 代理 | ZCode 界面实时显示多个子智能体并行分析卡片 | 同上 |
| **OpenAI Codex**（ChatGPT 桌面端 Codex / CLI / IDE 插件） | 在同一轮并发调用 `spawn_agent`（优先委派已注册至 `~/.codex/agents/` 或 `.codex/agents/` 的 `rlg-*.toml` 专家子智能体，配合 `wait_agent` 收集结果） | 输入框上方与 `/subagents` 面板实时显示多个独立线程工作 | 若当前沙箱禁用子代理则单线程顺序执行 |
| **Claude Code**（CLI / IDE） | 在同一条响应中并发调用多个 `Task` / `Agent` 工具（优先调用已注册的 `rlg-*` 只读专家代理或 `general-purpose`） | 终端实时显示多个并行 `Task (...)` 进度条与各自工具流 | 同上 |
| **Antigravity** | 在同一轮并发调用多个 `invoke_subagent`（只读分析用 `TypeName="research"`，需运行检索脚本用 `TypeName="self"`，显式设置清晰的 `Role` 名称） | 界面实时展示多个命名子智能体并发运行卡片 | 同上 |
| **ChatGPT 普通网页端**（ChatGPT Projects / Plugins） | 无原生多子线程运行时 | 单窗口输出 | 自动按同样隔离顺序在主线程依次完成各视角分析，零报错 |

---

## 二、轻重分离门禁：何时单线程秒回，何时真并发扇出？

**严禁“一刀切”滥用子智能体**（避免简单问题重复读取全文浪费数倍 Token）。严格按任务重量分级调度：

### 1. 轻量快速通道（强制 `0` 子智能体，主线程直接完成）
以下场景**禁止派生子智能体**，由主线程直接读取上下文高效响应：
- **单点细节答疑**（问单个公式推导、某行表格数据、某个局部符号）；
- **Stage 2A 速览模式**（仅生成单篇 `<Stem>_Brief.md`）；
- **Stage 3 一对一模拟导师单题过招**（每轮仅 1 道追问与点评）；
- **日常轻量记录**（记一条 `Inbox` 闪念、更新 `Research_Memory.md`、生成当日 `save-daily` 日结）。

### 2. 重型并发通道（检测到子智能体工具时，**必须**在同一轮并发拉起 2–3 个独立子智能体）

| 触发阶段 | 并发派生的独立只读子智能体（Role 命名与职责边界） | 主线程（Coordinator）汇总与独占落盘职责 |
| :--- | :--- | :--- |
| **Workflow A · Stage 1 四步找文献与查重** | 主线程先跑 `probe` 锚定英文术语后，**并发拉起 2 个子智能体**：<br/>1. `⚔️ Mainstream-Scout`：跑主线/综述/高引检索（`--angle mainstream`）与种子 `snowball`，写临时文件 `/tmp/rlg_main_<id>.json`；<br/>2. `🎭 PriorArt-Critic`：拆解技术子模块检索反面局限与最接近先例（`--angle prior-art-check`），写 `/tmp/rlg_critic_<id>.json`。 | **🦸 superhero × 🦊 老狐狸**：运行 `dedup` 合并去重、人工剔除跨领域噪音、提炼 3 步先读路线，统一调用 `save_to_obsidian.py save-candidates` 写入领域待读队列。 |
| **Workflow B · 从零开题逆向降维与底层仿真定规** | **并发拉起 2 个子智能体**：<br/>1. `🦊 Kernel-Deconstructor`：精读复杂参考论文（或拆解大题目），剥离非核心耦合模块，输出剥洋葱矩阵与最小控制/算子方程内核；<br/>2. `🦸 Baseline-Data-Hunter`：运行 `search_papers.py baseline-hunt`，核验基石原型文献并界定 `Type-A / Type-B / Type-C` 基础数据源或标准机理参数表。 | **👨‍🍳 掌勺大厨**：整合两路结果，补齐底层跑通三条硬性验收判据与 `L0→L1→L2` 路线图，经确认后统一调用 `save-idea --kind baseline-spec` 落盘。 |
| **Workflow C · 深度精读 `_Notes.md` 或完整三件套 `save-bundle`** | **精读 `_Notes` 并发拉起 2 个上下文隔离的子智能体**（若为**完整三件套**则同时拉起第 3 个）：<br/>1. `🦸 Attribution-Auditor`（证据与归因审计官）：只专注核查局部符号表、显式假设 `A1–An`、表格算术交叉复核与「贡献→方法→证据」三联归因表；<br/>2. `👨‍🍳 Blind-Peer-Reviewer`（**独立盲审主审官**）：在完全隔离、不受正面摘要引导的干净上下文中，独立审查 `CRITICAL/MAJOR/MINOR` 硬伤、8 维评审、Rebuttal 必答题与五维立题 `P0–P2`；<br/>3. *(仅完整三件套增派)* `🦊 AdvisorQA-Bridge`（组会质询与术语破壁官）：独立构建 `_AdvisorQA` 7 道折叠问答、追问链与跨专业概念解析。 | **主协调官**：核对各子智能体引用的 `[Sec/Tab/Eq]` 原文锚点无冲突，组装符合 `humanizer-style.md` 规范的完整文档，统一调用 `save-doc` 或 `save-bundle`（及可选 `save-concept`）原子落盘。 |
| **Workflow D · Stage 4 跨多篇论文找 Gap 与立题 MVP** | 主线程跑 `list-domain` 后，**并发拉起 2 个子智能体**：<br/>1. `🦸 Matrix-Extractor`：遍历已读 `_Notes.md` 提取横向对比矩阵与集体盲区；<br/>2. `🦊 KillSwitch-Critic`：独立对照 `Research_Memory.md` 约束与先例执行 F1–F10 致命硬伤筛查与 `E0` 量级证伪探针设计。 | **主协调官**：汇成 1 页立题与 MVP 提案，确认后调用 `save-idea --kind spark` 存入 `02_My_Ideas/Sparks/`。 |
| **Workflow E · Stage 1R 前沿雷达（每周论文推荐与学术新闻）** | **并发拉起 2 个只读子智能体**：<br/>1. `⚔️ Radar-Paper-Scout`：调用 `search_papers.py scan-venues`（可显式传 `--config`）与 `search`，写临时文件 `/tmp/rlg_radar_papers_<id>.json`；<br/>2. `🎭 Radar-News-Scout`：只读调用 `fetch_news.py`（**严禁传 `--cache`**，防并发写坏缓存；可传 `--ledger` 只读过滤），并对 `N3` 线索溯源至 `N1/N2`，写 `/tmp/rlg_radar_news_<id>.json`。 | **🦸 superhero × 🦊 老狐狸**：统一运行 `search_papers.py verify`、保存 `_data/YYYY-MM-DD.json`，依次执行 `radar_brief.py check-dedup` → `validate` → `render --update-ledger` 独占写盘。 |

---

## 三、多智能体安全协同三条铁律（防冲突与防幻觉）

1. **子智能体绝对只读，主线程独占写盘（Single-Writer Vault Rule）**：
   - 严禁任何子智能体直接调用 `save_to_obsidian.py` 或修改 Obsidian 库内的任何 `.md` / `.base` 文件（检索型子智能体仅允许读取文件、调用 `search_papers.py` 或只读调用 `fetch_news.py`（**严禁传 `--cache`**），并将中间 JSON 写入带唯一后缀的 `/tmp/rlg_*.json`）；
   - 所有 Obsidian 与简报写盘操作（`save-doc`、`save-bundle`、`save-candidates`、`save-idea`、`save-concept`、`save-daily`、`save-weekly`、`radar_brief.py render`、`radar_brief.py build-ledger`，以及任何会写盘的并发 `fetch_news.py --cache`）**必须且只能由主线程在汇总校验后统一执行一次**，从根源杜绝多进程并发写坏 YAML、双链、台账或缓存文件。
2. **子智能体任务书必须自包含（Zero Implicit Context Assumption）**：
   - 派出的子智能体拥有全新空白上下文，看不到此前主对话历史！调用 `spawn_agent` / `Task` / `invoke_subagent` 时，Prompt 中必须显式传入：
     - 目标 PDF 或 `.md` 文件的**绝对路径**；
     - 当前输入范围 `input_scope`（`full-text` / `abstract-only` / `partial`——若为 `abstract-only`，明确告知盲审子智能体禁止输出审稿结论与打分）；
     - 来自 `Research_Memory.md` 的用户研究方向、`prior_background` 前置学科背景与硬件约束；
     - 平实严谨的学术书面语文风要求（禁止公关套话与口水俚语，结论须带 `[Sec/Tab/Eq]` 锚点）。
3. **主线程交叉质检（Coordinator Cross-Check）**：
   - 收到各子智能体返回报告后，若 `🦸 Attribution-Auditor` 的表格复核结果推翻了 `👨‍🍳 Blind-Peer-Reviewer` 的某条假设批评（即论文实验数据已正面回应），主线程必须在合成终稿时按「防数据打脸护栏」予以修正或降级，绝不机械拼接矛盾结论。
4. **推理档位与持久模式配额控制（适配 GPT-6.3 Astra 等多档位推理模型）**：
   - **轻量通道**：使用 `medium`（或 `low`）推理深度，关闭 Persistent Mode（$\infty$），直接由主线程秒回；
   - **重型并发通道**：主协调官与精读盲审/归因审计子智能体（`rlg-attribution-auditor.toml`、`rlg-blind-peer-reviewer.toml`，均锁死 `sandbox_mode = "read-only"`）推荐 `high` 推理深度，文献/基石检索子智能体使用 `medium`；仅在一次批量综合多篇论文或复杂 `L0` 底层仿真建模时再按需开启 Persistent Mode，并以主线程 `save_to_obsidian.py` 返回 `"status": "ok"` 作为明确终止判据。
