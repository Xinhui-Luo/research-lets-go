# ZCode（Z.ai / 智谱 GLM 原生智能体工作台）专属接入说明

本目录为 **ZCode（Z.ai / 智谱面向 GLM-5.x / GLM-4.x 系列模型打造的智能体开发环境 ADE 与 CLI）** 提供**原生一等公民适配**——支持 `~/.zcode/skills/` 技能挂载、`~/.zcode/agents/` 4 位独立子智能体注册以及针对 GLM 系列模型的段落与格式定向校准。

---

## 方案 A：ZCode 桌面工作台（ADE）与本地环境一键接入（推荐）

ZCode 原生扫描个人级 `~/.zcode/skills/<skill-name>/SKILL.md` 与项目级 `<repo-root>/.zcode/skills/<skill-name>/SKILL.md`，并通过 `~/.zcode/agents/<name>.md`（对应界面 **Settings → Subagents**）管理隔离上下文的并行子智能体。

### 1. 一键安装 Skill 与 4 位 ZCode 子智能体（Windows / macOS / Linux 全支持）

在克隆下来的仓库根目录运行：

```bash
# 推荐：跨平台 Python 安装器（Windows 免管理员权限自动建目录联接与硬链；加 --with-pdf-tools 可装轻量 pymupdf）
python scripts/install.py --target zcode --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target zcode --scope global

# macOS / Linux 亦支持 Bash 软链脚本（自动软链至 ~/.zcode/skills/research-lets-go 并注册 4 位 rlg-* 子智能体）
bash ./scripts/install.sh --target zcode --scope global

# 若仅需在单个项目仓库内作为团队规范生效（install.py 与 install.sh 参数一致）：
python scripts/install.py --target zcode --scope project --project-dir /path/to/your-project
```

绑定并初始化本地 Obsidian 知识库（若尚未执行）：

```bash
python3 ./scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config
```

### 2. 在 ZCode 中启用与触发

1. 打开 ZCode 桌面端，进入 **Settings → Skills** 与 **Settings → Subagents**（若刚执行完软链，点刷新即可看到 `research-lets-go` 及 4 位 `rlg-*` 专家子智能体）；
2. 在对话框输入 `/research-lets-go` 或 `$research-lets-go`（或直接用中文描述你的科研需求，ZCode 会按 Progressive Disclosure 自动按需加载 `SKILL.md`）；
3. **运行模式提示**：由于 Z.ai Coding Plan 鉴权策略限制，建议直接在 **ZCode 桌面端会话**中触发多智能体文献调研与精读落盘（而非在未挂载桌面会话态的纯裸无头 CLI 下直接拉起模型生成）。

### 3. 已注册的 4 位 ZCode 专属子智能体（`~/.zcode/agents/`）

- `rlg-attribution-auditor`（`🦸 superhero`）：只读核查局部符号、前提假设 `A1–An`、表格算术与「贡献→方法→证据」归因表；
- `rlg-blind-peer-reviewer`（`👨‍🍳 掌勺大厨`）：在独立干净上下文中执行 `CRITICAL/MAJOR/MINOR` 盲审与五维立题切口诊断；
- `rlg-literature-critic`（`🎭 显眼包`）：调用 `search_papers.py` 拆块排查先例威胁与反面局限；
- `rlg-baseline-hunter`（`🦸 superhero`）：调用 `baseline-hunt` 逆向溯源基石原型论文与 `Type-A/B/C` 基础数据算例。

---

## 方案 B：智谱清言智能体 / 开放平台 GLM API（Cherry Studio / Chatbox）接入

若在外部客户端调用 `glm-5` / `glm-4-plus` / `glm-z1` API：
1. 运行 `python3 ./scripts/build_chatgpt_pack.py` 同步最新提示词；
2. 复制 `adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md`（通用国产主力模型精调系统提示词，已内置针对 GLM 模型“防把 `_Brief` 概览拆成纯序号列表导致门禁拦截”及“防 `<think>` 正文缩水”的校准规则）作为系统提示词；
3. 上传 `adapters/gpt/chatgpt-dist/knowledge/` 下的全部 15 份 `.md` 规范文件（含 Stage 1R 前沿雷达指南 [weekly-radar.md](../../references/weekly-radar.md)）即可。
