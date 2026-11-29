# 科研-现在就出发（Research, Let's Go!）

<p align="center">
  <strong>面向科研入门同学的导师级多角色论文精读、顶刊审稿模拟、组会过招与 Obsidian 双库管理 Agent Skill</strong>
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

大多数论文总结工具只做到“把论文翻成中文摘要”，读完依然看不懂领域脉络、分不清论文真创新还是大底座红利、上组会一被导师追问就卡壳。

**科研-现在就出发（`research-lets-go`）** 基于开放的 `SKILL.md` 规范，把 **8 位纯外号科研搭子**、**资深导师心法**（一眼定性、L0–L4 证据分级、归因纪律、`CRITICAL/MAJOR/MINOR` 审稿、五维立题与 F1–F10 止损早筛）、**去 AI 味写作约束** 与 **Obsidian 人机双库隔离** 打包成一套真源，一次配置即可在 **Antigravity、Claude Code、OpenAI Codex CLI 和 ChatGPT（Custom GPT / Projects）** 四端同步使用。

> **上手文档直达**：[完整使用指南（USER_GUIDE.md）](./docs/USER_GUIDE.md) ｜ [Obsidian 双库配置教程（OBSIDIAN_SETUP.md）](./docs/OBSIDIAN_SETUP.md)

---

## 核心特性

- **每篇论文产出 3 份互链 `.md` 资产**（打包在 `01_AI_Papers/Notes/<论文简称>/`）：
  1. **`<Stem>_Brief.md`**：全景信息表 + **1 分钟读完版概览** + 导师一眼定性 + **条件式 A/B/C 精读评级**（仅在你明确告知自身研究领域时输出，未说绝不乱猜）+ 核验过的 **BibTeX / GB/T 7714 / IEEE / APA** 规范引用；
  2. **`<Stem>_Notes.md`**：0–10 节深度精读（L1–L3 读取置信度声明、领域演进图、显式假设 A1–An、公式与表格算术独立反算、贡献-方法-实验三联归因审计、**`CRITICAL/MAJOR/MINOR` 顶刊模拟审稿＋8 维评分＋Rebuttal 必答题**、五维轴＋范式探针＋F1–F10 止损立题、引用边界与导师最终交代）；
  3. **`<Stem>_AdvisorQA.md`**：6–8 道带 9 类质疑标签的折叠自测提问（潜台词解码 + 正面回应/证据锚定/受控让步四步骨架 + 排雷提醒）+ 2 条连环追问链 + 组会卡壳保命三连招。
- **按阶段动态调度的 8 人科研出发团**（全员纯外号、零真实人名，单轮追问只出动 2–3 位，不刷屏）：
  - **🦊 老狐狸**（资深导师：一眼定性、组会拷打、F1–F10 立题止损）
  - **👨‍🍳 掌勺大厨**（顶刊主审稿人：`CRITICAL/MAJOR/MINOR` 抓大放小、8 维审稿、Rebuttal 必答题）
  - **🦸 superhero**（极度 real、情绪极其稳定的逻辑核验官：L1–L3 证据分级、A1–An 假设、表格算术反算、归因审计）
  - **⚔️ 大将军**（探路先锋：1 分钟 Brief、规范引用、领域演进图）
  - **🦊 小狐狸**（机灵救场王：考场口诀、潜台词解码、四步口语嘴替、卡壳三连招）
  - **🎭 显眼包**（拆台立题手：打破顶刊滤镜、五维改进轴与反常识 P0–P2 立题）
  - **🐋 鲸鱼**（避坑警报器：专抓空洞“未来工作”敷衍、防御性顶嘴与新手常见误解）
  - **🐰 纯良小白兔**（萌新代言人：零基础防劝退质检、整理待请教困惑）
- **插件式 8 大大学学院透镜**（暂不含医学）：`cs-ai`、`ee-info`、`automation-control`、`mechanical-energy`、`materials-chem`、`math-physics`、`econ-management`、`interdisciplinary`。分类只留在 Skill 内部和 YAML `school` 字段中供看板筛选，**绝不在 Obsidian 建多层学院文件夹**。
- **Obsidian 零插件双库隔离**：严格分开 `01_AI_Papers/`（AI 论文库）与 `02_My_Ideas/`（我的想法库），脚本更新笔记时自动保护 `<!-- USER-NOTES-START -->` 之后的人类手写区，且自带原生 Bases（`.base`）三视图看板。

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

# ChatGPT 网页端（Custom GPT / Projects）：一键打包指令与 15 份知识库文件
python3 scripts/build_chatgpt_pack.py
```

详细配置说明见：[完整使用指南](./docs/USER_GUIDE.md) ｜ [Obsidian 配置教程](./docs/OBSIDIAN_SETUP.md) ｜ [Antigravity](./adapters/antigravity/README.md) ｜ [Claude Code](./adapters/claude-code/README.md) ｜ [GPT (Codex & ChatGPT)](./adapters/gpt/README.md)

### 3. 发第一条口令试试

- **客观精读（不做 A/B/C 主观评级）**：
  `用 research-lets-go 精读 /path/to/paper.pdf，存进我的 Obsidian 库`
- **结合自身方向精读（自动在 Brief 末尾输出 A/B/C 三级评级）**：
  `我的研究方向是【填写你的方向】。用 research-lets-go 精读 /path/to/paper.pdf，判断适不适合精读并给 A/B/C 评级`
- **开启模拟导师过招**（支持 4 种真实导师心态）：
  `模拟导师`

---

## 仓库结构

```text
research-lets-go/
├── SKILL.md                           # 通用核心 Skill（agentskills.io 标准，本地三端直读）
├── docs/
│   ├── USER_GUIDE.md                  # 完整使用指南与日常口令速查
│   └── OBSIDIAN_SETUP.md              # Obsidian 双库配置教程（新库 & 老库接入）
├── references/
│   ├── supervisor-mindset.md          # 导师心法：定性、L0-L4 证据、归因、CRITICAL/MAJOR、五维立题、F1-F10
│   ├── humanizer-style.md             # 去 AI 味写作约束
│   ├── agents-roster.md               # 8 人科研出发团花名册与动态调度表
│   ├── reading-workflow.md            # 三文档内容规范
│   ├── obsidian-format.md             # Obsidian 双库与 YAML / Callout / MOC 规范
│   ├── advisor-qa-playbook.md         # 9 类质疑、4 种导师心态、过招与新点子体检手册
│   └── disciplines/                   # 插件式大学学院透镜（_INDEX.md + _TEMPLATE.md + 8 大学院）
├── scripts/
│   ├── init_obsidian_vault.py         # 初始化双库与原生 Bases 看板
│   ├── save_to_obsidian.py            # 安全落盘三文档（保护手写区）、追加复盘、写入想法库/概念卡
│   ├── install.sh                     # 一键软链安装到 Antigravity / Claude Code / Codex
│   └── build_chatgpt_pack.py          # 自动打包 ChatGPT Custom GPT / Projects 上传包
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
  - [blader/humanizer](https://github.com/blader/humanizer) 与中文社区去 AI 味写作实践；
  - [Agent Skills Open Specification](https://agentskills.io/)。

---

## License

本项目采用 [MIT License](./LICENSE) 开源。
