# 科研-现在就出发（Research, Let's Go!）· 完整使用指南

面向科研入门同学的**全前半程科研协作团 Skill**（找文献 → 速览/精读与归因审计 → 组会导师过招 → 跨论文找 Gap 与立题 MVP）。本指南带你从安装到日常使用，把 **「4 阶段闭环 + 8 人科研出发团 + 导师心法 + Obsidian 双库」** 真正跑顺。

> 如果你还没配置好 Obsidian 库，建议先看配套的 [Obsidian 库配置教程](./OBSIDIAN_SETUP.md)。

---

## 一、5 分钟上手全景：科研前半程 4 阶段闭环

整个工作流以 **「贡献 → 方法 → 证据」三联溯源与归因审计** 为核心，通过 Obsidian 领域地图与双库串联 4 个按需阶段：

1. **Stage 1 · 多 Agent 找文献与验真**：
   - 并行派 **⚔️ 大将军**（主线/综述/近 2 年 SOTA）＋ **🎭 显眼包**（反面批评/跨界方案）调用零依赖 `search_papers.py`（OpenAlex + arXiv + Crossref）实检索；
   - **🦸 superhero** 三层去重验真（无法确认真实存在的灰区一律踢出），**🦊 老狐狸** 给新手 3 步先读顺序；
   - 核验通过的 `L2/L3` 候选写入 `01_AI_Papers/Domains/<领域>.md` 的「待读候选文献队列」，**不在 `Notes/` 建空壳笔记，也不对未读全文的候选打审稿评级**。
   - **Stage 1R · 前沿雷达（每周论文推荐与学术新闻，详见 [weekly-radar.md](../references/weekly-radar.md)）**：区别于向内复盘的周复盘，按 `7–14` 天窗口巡检顶刊 ISSN / arXiv 新论文与 `N1/N2` 学术动态，输出配对 HTML/MD 简报至 `01_AI_Papers/Briefs/`；支持 3 步订阅向导（用 `search_papers.py lookup-venue` 自动查 `issn_l`）、跨学科预设 `extras/radar-presets/`、可选 Obsidian Notes / Zotero 联合去重与显式 `--sync-candidates` 候选同步，以及 `extras/weekly-radar/README.md` 定时模板。
2. **Stage 2 · 单篇按需速览 / 精读（不再强塞三件套）**：
   - **速览模式**（未指定模式时的默认轻量档）：仅产出 `_Brief.md`（1 分钟概览 + 导师一眼定性 + 条件式 A/B/C + 规范引用）；
   - **精读模式**：仅产出 `_Notes.md`（聚焦「贡献 → 方法 → 证据」溯源、归因审计、顶刊审稿与五维立题）；
   - **完整三件套**：仅当你明确要求「完整精读 / 全套 / 三件套」时，一次性产出全部 3 份互链文档；
   - **仅摘要输入护栏**：若只贴了摘要，只交代作者主张与待全文核查证据清单，**强制暂缓审稿评级**。
3. **Stage 3 · 组会准备与模拟导师过招**：
   - 单独产出 `_AdvisorQA.md`（9 类质疑折叠自测 + 连环追问 + 组会临场应对策略），随时开 4 种真实导师心态单题实战（每轮只派 2–3 位，不刷屏）。
4. **Stage 4 · 跨论文横评找 Gap、立题 MVP 与自稿预审**：
   - 读完同领域 2–5 篇 `_Notes.md` 后，自动盘点并织**跨论文横向对比矩阵**（**🦸 superhero**），用五维改进轴与四问探针设计 **1 页立题提案 ＋ 2–3 天最小证伪探针**（**🎭 显眼包**），再由 **🦊 老狐狸** 跑 F1–F10 止损审查（确认后存入 `02_My_Ideas/Sparks/`）；也可顺手让 **👨‍🍳 掌勺大厨 ＋ 🦸 superhero** 预审你自己的实验方案或初稿。

---

## 二、多平台安装教程（一套真源，全端同步）

所有文件真源都在你克隆下来的仓库根目录（下文统一用 `<SKILL_DIR>` 表示，例如 `./research-lets-go`）。改一处核心规范，本地 6 大客户端（DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / Codex）自动生效，ChatGPT 与国产 API 知识库端运行打包脚本即可同步。

### 1. DeepSeek Harness / Kimi Code / ZCode / Antigravity / Claude Code / Codex CLI（Windows / macOS / Linux 跨平台安装）

本地终端（Windows PowerShell / CMD、macOS、Linux 通用）直接运行：

```bash
# 推荐：跨平台一键安装到全部 6 大客户端（Windows 免管理员权限自动建目录联接；
# --with-pdf-tools 可选装约 15MB 轻量 pymupdf 省 PDF 读文 Token；
# --with-suite 可顺手把同级目录的 journal-presets / cite-guard / eq2word / tab2word 一并挂载）
python <SKILL_DIR>/scripts/install.py --target all --scope global --with-pdf-tools

# Windows PowerShell 也可直接运行：
powershell -ExecutionPolicy Bypass -File <SKILL_DIR>/scripts/install.ps1 --target all --with-pdf-tools

# macOS / Linux 同样支持原 Bash 软链脚本：
bash <SKILL_DIR>/scripts/install.sh --target all --scope global
```

> **提示**：检查安装状态与本机省 Token PDF 抽取后端可运行 `python <SKILL_DIR>/scripts/install.py --check-env`；卸载链接用 `--uninstall`。若读本地 PDF 想省 65%–85% Token，可配合 `python <SKILL_DIR>/scripts/extract_pdf.py brief <paper.pdf>` 或 `text --strip-references`（无需安装 1GB 重型 LibreOffice）。

如果只想装到单个平台，把 `--target` 换成对应名字即可（`install.py` 与 `install.sh` 参数一致）：

```bash
# 只装到 DeepSeek Harness（软链到 ~/.dsh/skills 和 ~/.agents/skills，详见 adapters/deepseek-harness/README.md）
bash <SKILL_DIR>/scripts/install.sh --target deepseek-harness --scope global

# 只装到 Kimi Code（软链技能到 ~/.kimi/skills、~/.kimi-code/skills 并注册 4 位禁写 rlg-* 子智能体）
bash <SKILL_DIR>/scripts/install.sh --target kimi --scope global

# 只装到 ZCode / 智谱 GLM（软链技能到 ~/.zcode/skills 并注册 4 位 rlg-* 子智能体到 ~/.zcode/agents）
bash <SKILL_DIR>/scripts/install.sh --target zcode --scope global

# 只装到 Antigravity（软链到 ~/.agents/skills 和 ~/.gemini/config/skills）
bash <SKILL_DIR>/scripts/install.sh --target antigravity --scope global

# 只装到 Claude Code（软链到 ~/.claude/skills 与 ~/.claude/agents）
bash <SKILL_DIR>/scripts/install.sh --target claude-code --scope global

# 只装到 Codex CLI（软链到 ~/.codex/skills、~/.agents/skills 并注册 4 位 ~/.codex/agents/rlg-*.toml 子智能体）
bash <SKILL_DIR>/scripts/install.sh --target codex --scope global
```

只想在**单个项目仓库**里生效，改用 `--scope project --project-dir /你的项目路径`。

- **Claude Code 可选权限放行**（减少每次检索、PDF 抽取与写 Obsidian 反复弹窗确认）：在 `~/.claude/settings.json` 的 `permissions.allow` 中加入：
  ```json
  "Bash(python3 <SKILL_DIR>/scripts/search_papers.py*)",
  "Bash(python3 <SKILL_DIR>/scripts/extract_pdf.py*)",
  "Bash(python3 <SKILL_DIR>/scripts/save_to_obsidian.py*)",
  "Bash(python3 <SKILL_DIR>/scripts/init_obsidian_vault.py*)"
  ```

### 2. ChatGPT 网页端（ChatGPT Plugins / Projects）

> OpenAI 已于 2026-12-11 下线标准版 Custom GPTs，现推荐通过 **ChatGPT Plugins（一键 ZIP 导入）** 或 **ChatGPT Projects** 使用：

- **方式 A · ChatGPT Plugins 一键导入（推荐）**：
  运行 `python3 <SKILL_DIR>/scripts/build_chatgpt_pack.py --plugin-zip`（或加 `--suite-plugin-zip` 一次性打入同级 5 技能全家桶），在 ChatGPT 的 **Plugins → Upload ZIP** 上传生成的 `adapters/gpt/research-lets-go-chatgpt-plugin.zip`（或 `research-skill-suite-plugin.zip`）即可。
- **方式 B · ChatGPT Projects 手工配置**：
  运行自动打包脚本生成上传包：

```bash
python3 <SKILL_DIR>/scripts/build_chatgpt_pack.py
```

随后按 4 步配置：
1. 在 ChatGPT 新建 **Project**（建议命名：`科研-现在就出发 · Research, Let's Go!`）；
2. 打开 `<SKILL_DIR>/adapters/gpt/chatgpt-dist/CHATGPT_PROJECT_INSTRUCTIONS.md`，全文粘贴到 **Project Instructions**（脚本已自动控制字数在 8000 字符以内，与本地 `SKILL.md` 严格同源；同目录同步保留 `CUSTOM_GPT_INSTRUCTIONS.md` 兼容延期企业工作区）；
3. 打开 `<SKILL_DIR>/adapters/gpt/chatgpt-dist/knowledge/`，将里面**全部 15 个 `.md` 文件**（含 Stage 1R 前沿雷达指南 `weekly-radar.md`）全选上传到 **Project Files**（低于 20 文件上限）；
4. 勾选 **Web Search**（用于 Stage 1 实时检索验真与 Stage 1R 前沿雷达网页端巡检）与 **Code Interpreter**（可选，支持直接打包下载 `.md` 文件拖进 Obsidian）。
5. **Cherry Studio / Chatbox / DeepSeek 与国产 API 知识库用户**：请直接使用自动同步生成的 `<SKILL_DIR>/adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md` 作为系统提示词（已内置国产推理模型防 `<think>` 缩水与防公文套话校准），详见 [DeepSeek Harness 与国产模型专属接入说明](../adapters/deepseek-harness/README.md)。

---

## 三、日常高频口令速查表（直接复制就能用）

### 场景 0：Stage 1 找文献与验真（先分清「找特定某篇」与「调研新方向」）

- **单篇精准定位（只记得半句标题、缩写、作者或年份，1 步直出目标论文，不倒一堆无关文献）**：
  > 帮我定位一下 Zhang 2026 年发的那篇多足空间机器人 `MADHP` 分层规划论文（或：帮我找一下 `LoRA` 原论文的 DOI 和 arXiv 链接）。
  *效果*：直走 `search_papers.py locate` 标题锁死与缩写首字母匹配快通道，秒回 Top 1–3 精确条目，绝不绕去跑宽搜拉回几十篇噪音。
- **深度调研一个新方向（并行子 Agent 检索 + `title_and_abstract` 严交集与 `--exclude` 跨界排噪）**：
  > 用 research-lets-go 帮我调研【在轨服务的视觉-语言智能体控制】近 3 年的核心文献：⚔️ 大将军搜综述和 SOTA，🎭 显眼包搜反面批评和跨界方案，核验后写进我的 Obsidian `On-Orbit-Servicing` 领域待读队列，并给一个新手 3 步先读顺序。
- **单篇引用验真（核实别人给的论文是不是幻觉）**：
  > 帮我用 research-lets-go 核验这篇引用是不是真实存在：`Wu et al., SpaceMind, arXiv:2604.14399`。
  *效果*：只放行 T1 学术 API 实查确认存在的论文，灰区直接剔除；候选队列只写进 `Domains/<领域>.md`，绝不污染 `Notes/`。

### 场景 0B：从零开新课题 · 复杂论文被嫌“太复杂”时的逆向降维与基础数据寻源（🦊 老狐狸 ＋ 🦸 superhero ＋ 👨‍🍳 掌勺大厨）

- **导师打回所选论文说“太复杂了，先找最基础的数据把最底层的仿真跑通”**：
  > 老师让我从头开这个题目，我找了这篇 `/path/to/paper.pdf`（或 DOI），老师说太复杂了，让我找最基础的数据做最底层的仿真。请帮我做逆向降维拆解，找出基石原型论文和最基础的数据集/标准算例，并整理成《L0 底层最小仿真规格书》存进 Obsidian。
  *效果*：**🦊 老狐狸** 砍除非核心耦合层；**🦸 superhero** 调 `baseline-hunt` 逆向溯源高被引基石模型，并准确界定课题属于 `Type-A 公开最小标准库`、`Type-B 标准机理参数与典型工况算例`（避免在控制/机器人课题里盲找不存在的 `.csv` 数据包）还是 `Type-C 已知解析真值合成信号`；**👨‍🍳 掌勺大厨** 输出最小控制方程、标准参数表与三条跑通验收判据，归入 `02_My_Ideas/Sparks/`（看板 `L0 Baseline Specs` 视图）。

### 场景 1：按需选择阅读模式（速览 / 精读 / 组会 / 完整三件套）

- **速览（只要 1 分钟简介 + 引用；未指定模式时的轻量默认）**：
  > 用 research-lets-go 速览这篇论文：`/path/to/paper.pdf`，存进我的 Obsidian 库。
- **结合自身研究方向速览（触发条件式 A / B / C 评级）**：
  > 我的研究方向是【星载轻量化具身控制】。用 research-lets-go 速览这篇论文：`/path/to/paper.pdf`，告诉我适不适合精读并给 A/B/C 评级。
- **深度精读（聚焦「贡献 → 方法 → 证据」溯源与审稿）**：
  > 用 research-lets-go 精读这篇论文：`/path/to/paper.pdf`，重点拆贡献-证据归因和审稿硬伤。
- **组会准备（只出导师关键提问与连环追问）**：
  > 明天开组会讲这篇：`/path/to/paper.pdf`，用 research-lets-go 帮我做组会 Q&A 准备。
- **明确要求完整精读三件套（一次生成 `_Brief` + `_Notes` + `_AdvisorQA`）**：
  > 用 research-lets-go 对这篇论文做**完整精读三件套**：`/path/to/paper.pdf`，写进我的 Obsidian 库。
- **只有摘要时**：
  > 我现在只有这篇论文的摘要（附上摘要文本），帮我先拆一下作者主张和拿到全文后最该核查哪些证据。
  *效果*：自动标注 `input_scope: "abstract-only"`，只拆作者主张与待核查证据清单，**暂缓审稿评级**。

### 场景 2：跨专业术语解析、公式推导与数据复核（🥫 午餐肉 ＋ 🦊 小狐狸 ＋ 🐋 鲸鱼 / 🦸 superhero）

- **本科跨专业读研，希望结合前置学科体系理解目标领域概念（并生成 Obsidian 鼠标悬停概念卡）**：
  > 我的前置专业背景是【机械工程与经典自动控制】，当前转向【大模型强化学习】方向，请结合我熟悉的理论体系解析文中的 `KL 散度约束`、`PPO Clip` 与 `Reward Hacking`，并将核心复用概念存为悬停概念卡。
  *效果*：**🦊 小狐狸** 给出「核心机制输入输出界定 ＋ 前置学科同构映射」，**🐋 鲸鱼** 明确「类比适用边界与跨学科同名异义辨析」，并将核心概念写入 `01_AI_Papers/Concepts/`；在 Obsidian 阅读笔记时**将鼠标悬停于双链词条即可浮窗查阅**，无需频繁跳出正文。（若已在 `Research_Memory.md` 中填写 `prior_background`，日常阅读论文将自动启用跨专业衔接提示。）
- **公式推导或实验表格数值复核（🦸 superhero 核验）**：
  > 请推导第 4.3 节 Eq.(2) 中各项符号的物理含义与量纲关系，并核查是否存在隐含假设。
  > 请独立复核 Table 5 与 Table 7 的分项均值与统计口径是否一致。

### 场景 3：想看审稿硬伤或练 Rebuttal（👨‍🍳 掌勺大厨 ＋ 🦸 superhero）

> 如果这篇投 IEEE TRO / NeurIPS，最可能因为哪两条 `CRITICAL` 直接被拒？
> 假如我是作者，第 6.3 节第 2 条 Rebuttal 必答题该怎么补实验才能翻盘？

### 场景 4：开启一对一「模拟导师过招」（🦊 老狐狸 / 👨‍🍳 掌勺大厨 ＋ 🐋 鲸鱼 ＋ 🦊 小狐狸）

直接发送：
> 模拟导师

或者显式指定 **4 种真实导师心态档位**之一：
- `模拟导师，用老狐狸权威挑剔型`（默认，短句直切漏洞，最练抗压）
- `模拟导师，让掌勺大厨用精准建设型带我练`（新手热身推荐，批评具体且给改法）
- `模拟导师，切温和质疑型`（表面客气提问，专测你能不能自信锚定原文不慌乱道歉）
- `模拟导师，切严厉否定型压力测试`（高阶抗压，逼你用硬证据和受控让步稳住阵脚）

**演练规则**：每轮仅提出 **1 道具体质询** → 用户作答 → 提问方评价论证深度 + 🐋 鲸鱼指出逻辑疏漏或失当表述（重点拦截空泛推诿至“未来工作”与过度外推）+ 🦊 小狐狸解析考察意图并按四步结构润色为严谨得体的组会汇报表达。演练结束后输入「结束复盘」，可将复盘摘要追加至 `<Stem>_AdvisorQA.md` 底部保护区。

### 场景 5：Stage 4 跨论文找 Gap、立题 MVP 与审自己草稿（🦸 superhero ＋ 🎭 显眼包 ＋ 🦊 老狐狸 / 👨‍🍳 掌勺大厨）

- **跨同领域多篇已读论文找 Research Gap 并出 1 页立题提案**：
  > 基于我 Obsidian 库里 `On-Orbit-Servicing` 领域已经精读过的论文，做一次跨论文横向对比，找 1–2 个能做 2–3 天最小证伪探针的立题方向，跑完 F1–F10 止损审查后给我看。
- **先让导师团给单个新 Idea 做体检（五维轴 + 四问范式探针 + F1–F10 致命硬伤早筛）**：
  > 顺着这篇论文，我有个想法：把大模型改成只管外环搜索和曝光，内环接 CBF 做防碰撞。帮我看看这题能不能做、最大的坑在哪？
- **确认值得留存后，写入你的想法库（AI 绝不未经允许乱写 `02_My_Ideas/`）**：
  > 把刚才那个双环控制立题提案记入想法库 Sparks，关联那几篇参考论文。
- **审自己的实验方案或论文初稿（👨‍🍳 掌勺大厨 ＋ 🦸 superhero）**：
  > 帮我预审一下这份实验方案/初稿（贴文本或路径），按 `CRITICAL/MAJOR/MINOR` 找出最可能被顶刊拒稿的硬伤，核一下我的核心贡献和消融设计能不能自洽。
- **把暂时没想通的疑问留给下次见导师问**：
  > 把“实机到底有没有用双目深度”这个困惑记入想法库 Questions，带上我的初步猜测。
- **按需沉淀跨论文概念卡**（只在你点名时才建，避免垃圾卡片）：
  > 帮我把「控制障碍函数 CBF」建一张概念卡存进 Concepts。

### 场景 5B：新手零负担日常科研记录与周复盘（🦸 superhero ＋ 🦊 老狐狸）

很多同学装好 Obsidian 后不知道每天怎么记进展——最省力的习惯是**白天照常跟 AI 讨论推导、调代码或读论文，收工前发一句话让它归档**：
- **第一次用先建一张「课题记忆卡」（以后读论文自动出 A/B/C 评级，不用每次重讲背景）**：
  > 帮我建立课题记忆：我的方向是【近距编队星间激光保链控制】，平台只有单卡 24G 和 Basilisk 仿真，单星常规分频协调已有先例不作创新点。
- **每天收工前「对话即归档」生成主题日结（自动存 `03_Daily_Logs/YYYY-MM-DD 主题.md`）**：
  > 把咱们今天讨论的仿真建模和文献边界整理成今天的科研日结，存进 Obsidian。
- **平时走路/开组会冒出半句话念头（零模板负担秒存 `Inbox`）**：
  > 记一条闪念到 Inbox：看看能不能把推力器点火计划提前通过星间链路发给对端做前馈。
- **每周末 10 分钟汇总周报 + 库体检（直接存入 `03_Daily_Logs/YYYY-Wxx 周复盘与周报草稿.md` 并在对话框汇报）**：
  > 帮我做本周科研复盘和知识库体检，周总结直接存进库里并在对话框告诉我一声。
- **跨库排定精读计划 & 写论文一键导出 `references.bib`**：
  > 帮我查一下库里所有评为 `A` 级但还没写精读笔记（`missing-role notes`）的论文，排一下这周的精读顺序。
  > 帮我把 `On-Orbit-Servicing` 领域已精读的论文去重导出成一份 `references.bib`。

### 场景 6：按需指定协作角色视角

| 角色代号 | 适用直接点名的场景 |
| :--- | :--- |
| **🦊 老狐狸** | 界定论文真实贡献类型、规划入门阅读顺序、开展模拟答辩提问、执行 F1–F10 立题可行性评估 |
| **👨‍🍳 掌勺大厨** | 按目标学科期刊标准划分 `CRITICAL/MAJOR/MINOR` 核心缺陷、拟定 Rebuttal 补充方案或预审个人初稿 |
| **🦸 superhero** | 四源 API 文献验真去重、公式推导与表格算术复核、审查归因完备性、构建跨论文横向对比矩阵 |
| **⚔️ 大将军** | 检索领域综述与代表作、生成结构化简介卡片、梳理技术演进脉络与规范引文格式 |
| **🦊 小狐狸** | 提炼核心机制输入输出定义、建立前置学科同构映射、解析提问考察意图并优化组会应答表达 |
| **🎭 显眼包** | 检索方法局限与跨学科先例、开展五维改进轴诊断、设计 `E0` 量级估算与最小证伪实验 |
| **🐋 鲸鱼** | 界定类比适用边界、辨析跨学科同名异义术语、核查组会汇报中的常见失当表述 |
| **🥫 午餐肉** | 识别跨专业阅读中的前置假设断层、梳理最小前置知识清单、归档待请教导师的研究问题 |

---

## 四、3 份产出文档怎么配合读最高效？

每篇论文都打包在 `01_AI_Papers/Notes/<YYYY-FirstAuthor-ShortTitle>/` 下：

- **平时精读动线（30–45 分钟）**：
  1. 先看 **`_Brief.md`**（1 分钟）：吃透四段速览和 🦊 老狐狸的一眼定性；
  2. 再看 **`_Notes.md`**（20 分钟）：重点盯第 0 节定性、第 4.1 节 A1–An 假设、第 5.5 节三联归因表、第 6.1 节 `CRITICAL/MAJOR` 清单和第 9 节导师最终交代；写开题或 Related Work 时直接看第 8 节「能当什么引 / 不能当什么引」；
  3. 有灵感就在 `_Notes.md` 底部手写区记两笔，或发口令存进 `02_My_Ideas/Sparks/`。
- **组会前 15 分钟急救动线**：
  1. 扫一遍 `_Brief.md` 记住关键数字和出处；
  2. 直接打开 **`_AdvisorQA.md`**，**先别点开折叠框**，把 7 道题自己默答一遍再点开核对潜台词和 🐋 鲸鱼排雷；
  3. 重点熟悉「2 条连环追问链」和「组会临场应对策略」，上台回应会更从容。

---

## 五、常见问题排障（FAQ）

1. **为什么生成的 `_Brief.md` 里没有 A / B / C 评级？**
   这是刻意设计的护栏：只有你在提问时明确说了自己的研究领域（例如“我的方向是 XX”），或本地 `00_Dashboard/Research_Memory.md` 已激活（`status: "active"`）时，才会触发适配判断与 A/B/C 评级；两者皆无则保持客观中立，绝不乱猜你的课题方向。
2. **如果 PDF 是扫描图片版，或者图表特别复杂怎么办？**
   🦸 superhero 会在 `_Notes.md` 第 1 节 `Reading Confidence` 里如实标明哪些属于 L1（文本直读）、哪些属于 L2（未做像素读数），并在第 10 节列出需要你亲眼回看 PDF 原页的 Checkbox，绝不替你编数字。
3. **重复跑同一篇论文，会不会把我之前在笔记底下写的心得和模拟复盘覆盖掉？不同论文撞名呢？**
   不会。脚本按 DOI / arXiv ID / 标题识别唯一论文：同一篇重跑会原地更新并完整保留 `<!-- USER-NOTES-START -->` 后的手写内容；**不同论文碰巧同名则自动加 `-arxiv-<ID>` 或 `-doi-<hash>` 隔离目录并重写互链，绝不覆盖、绝不串用笔记**。
4. **Stage 1 找出来的文献为什么存进 `Domains/<领域>.md` 而不是给每篇建笔记？**
   这是特意选的轻量队列设计：刚搜出来的文献只看过摘要或元数据（`L2/L3`），还没精读，如果每篇都建空壳文件会把 `Notes/` 和 Bases 看板弄得一团糟；放进领域 MOC 的「待读候选文献队列」，挑中哪篇再进入 Stage 2 速览或精读最清爽。
5. **科研诚信怎么把握？**
   出发团负责帮你实查候选、拆框架、反算表格、挑硬伤、练组会和跑立题早筛；但**真正要写进你论文里的每一个实验数字、每一条引用和最终立题判断，必须亲自回原文和原表核对一眼**。
