# Kimi Code (`kimi-cli` / `kimi-code`) 与 Kimi 智能体专属接入说明

本目录为 **Kimi Code（`kimi` / `kimi-cli` 及桌面端 `kimi-code` 工作台）** 与 **Kimi k2 / Kimi-Thinking** 系列长上下文推理模型提供**原生一等公民适配**（包含独立技能软链、4 位权限受限的只读专家子智能体 `.md` 定义与长上下文审稿校准）。

---

## 方案 A：Kimi Code CLI / 工作台原生接入（推荐）

Kimi Code 原生支持分层扫描 `~/.kimi/skills/`、`~/.kimi-code/skills/`（全局）与项目级 `.kimi/skills/`、`.kimi-code/skills/` 下的 `SKILL.md`，并支持通过 `agents/*.md` 注册带精细工具白名单/黑名单（`tools` / `disallowedTools`）的自定义子智能体。

### 1. 一键安装 Skill 与 4 位专属子智能体（Windows / macOS / Linux 全支持）

在克隆下来的仓库根目录运行：

```bash
# 推荐：跨平台 Python 安装器（Windows 免管理员权限自动建目录联接与硬链；加 --with-pdf-tools 可装轻量 pymupdf）
python scripts/install.py --target kimi --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target kimi --scope global

# macOS / Linux 亦支持 Bash 软链脚本（自动软链至 ~/.kimi/skills、~/.kimi-code/skills 并注册 4 位 rlg-* 只读子智能体）
bash ./scripts/install.sh --target kimi --scope global

# 若仅需在单个科研项目目录生效（install.py 与 install.sh 参数一致）：
python scripts/install.py --target kimi --scope project --project-dir /path/to/your-project
```

绑定并初始化本地 Obsidian 知识库（若尚未执行）：

```bash
python3 ./scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config
```

### 2. 在 Kimi Code 中触发与真并行子智能体协同

- **快捷指令触发**：在 Kimi Code 会话中输入 `/skill:research-lets-go` 或 `/research-lets-go`，也可直接用自然语言发指令（启动时已自动注入技能目录）；
- **4 位已自动注册的只读专家子智能体**（位于 `~/.kimi-code/agents/` 与 `~/.kimi/agents/`，均通过 `disallowedTools: [Write, Edit]` 从底层锁死写权限，防止子代理误改知识库）：
  1. `rlg-attribution-auditor`（`🦸 superhero`）：独立核验公式符号、假设 `A1–An`、表格算术与「贡献→方法→证据」归因表；
  2. `rlg-blind-peer-reviewer`（`👨‍🍳 掌勺大厨`）：在隔离上下文中独立盲审 `CRITICAL/MAJOR/MINOR` 硬伤（克服 Kimi 超长上下文顺着作者行文“过度温和客气”的倾向）；
  3. `rlg-literature-critic`（`🎭 显眼包`）：调用 `search_papers.py` 拆块排查反面局限与最接近先例威胁；
  4. `rlg-baseline-hunter`（`🦸 superhero`）：调用 `baseline-hunt` 逆向溯源基石原型论文与 `Type-A/B/C` 基础数据算例；
- **可选 `config.toml` 子智能体超时配置**：精读超长附录 PDF 时，可参考本目录下的 [config.example.toml](./config.example.toml) 检查 `[subagent]` 超时配置。

---

## 方案 B：Kimi 网页版（Kimi+ 智能体 / 常用语知识库）与 Moonshot API 接入

如果你在 Kimi 网页版或 **Cherry Studio / Chatbox** 中调用 `kimi-k2` / `kimi-thinking` API：
1. 先在仓库根目录运行 `python3 ./scripts/build_chatgpt_pack.py` 确保单一真源同步；
2. 将 `adapters/deepseek-harness/DEEPSEEK_SYSTEM_PROMPT.md`（通用国产推理模型精调系统提示词，已内置针对 Kimi 超长上下文防审稿温和化与防 `<think>` 缩水规则）粘贴为系统提示词；
3. 将 `adapters/gpt/chatgpt-dist/knowledge/` 下的全部 15 份 `.md` 规范（含 Stage 1R 前沿雷达指南 [weekly-radar.md](../../references/weekly-radar.md)）上传至知识库并开启联网搜索即可。
