# GPT 生态接入说明（OpenAI Codex + GPT-6.3 Astra / ChatGPT Projects & Plugins）

## 方案 A：OpenAI Codex（桌面端 / CLI / IDE 插件，原生直读 `SKILL.md` 与直写 Obsidian）

```bash
# 推荐：跨平台 Python 安装器（Windows / macOS / Linux 全支持，Windows 免管理员权限）
# 自动挂载 SKILL.md 至 ~/.codex/skills 与 ~/.agents/skills，并安装 4 位 .codex/agents/rlg-*.toml 子智能体
python scripts/install.py --target codex --scope global

# 若同级目录已克隆姊妹技能（journal-presets / cite-guard / eq2word / tab2word），加 --with-suite 一键装齐 5 技能全家桶：
python scripts/install.py --target codex --scope global --with-suite

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target codex --scope global

# macOS / Linux 亦支持 Bash 软链脚本：
bash ./scripts/install.sh --target codex --scope global

# 若仅需在单个科研项目目录生效（安装至 .agents/skills 与 .codex/agents）：
python scripts/install.py --target codex --scope project --project-dir /path/to/your-project
```

安装后在 Codex（桌面端 / CLI / IDE）中用 `$research-lets-go` 或自然语言即可触发完整流程（仓库自带官方规范 `agents/openai.yaml`）。

### 1. 已自动注册的 4 位 Codex 专属子智能体（`~/.codex/agents/rlg-*.toml`）
重型科研任务自动通过 `spawn_agent` / `wait_agent` 并发拉起，可在输入框上方与 `/subagents` 面板实时查看并行状态：
1. `rlg-attribution-auditor.toml`（`🦸 superhero`，`sandbox_mode = "read-only"`，`model_reasoning_effort = "high"`）：沙箱级只读锁死，独立核验局部符号、显式假设 `A1–An`、表格算术与「贡献→方法→证据」三联归因表；
2. `rlg-blind-peer-reviewer.toml`（`👨‍🍳 掌勺大厨 × 🎭 显眼包`，`sandbox_mode = "read-only"`，`model_reasoning_effort = "high"`）：沙箱级只读隔离盲审，独立产出 `CRITICAL/MAJOR/MINOR` 缺陷分级与五维立题方向；
3. `rlg-literature-critic.toml`（`🎭 显眼包`，`model_reasoning_effort = "medium"`）：调用 `search_papers.py` 拆块排查先例威胁与反面局限，严禁写入 Obsidian 库；
4. `rlg-baseline-hunter.toml`（`🦸 superhero`，`model_reasoning_effort = "medium"`）：调用 `baseline-hunt` 逆向溯源基石原型论文与 `Type-A/B/C` 基础数据算例，严禁写入 Obsidian 库。

### 2. GPT-6.3 Astra 推理档位、Persistent Mode 与多模态使用建议
- **推理档位匹配（GPT-6.3 不再使用 `temperature` / `top_p`）**：
  - **轻量通道**（单点公式答疑 / `locate` 单篇定位 / `_Brief.md` 速览 / `save-daily` 日结）：推荐主会话使用 `medium`（或 `low`），**不要开启 Persistent Mode（∞）**，以保持秒回并节省额度；
  - **重型通道**（深度 `_Notes.md` 归因审计 / 完整三件套 / 逆向降维 / Stage 4 跨论文综合）：推荐主会话使用 `high`；仅在一次批量综合 5–10 篇论文或推导复杂 `L0` 底层仿真规格时按需开启 Persistent Mode，并以 `save_to_obsidian.py` 返回 `"status": "ok"` 作为明确终止判据。
- **PDF 省 Token 策略**：继续优先调用 `scripts/extract_pdf.py`（`brief` / `text --strip-references`）避免单次输入越过 GPT-6.3 的 272k 阶梯计费阈值；排查复杂架构图、误差棒或消融热力图时再用 `extract_pdf.py render --pages` 交由 GPT-6.3 视觉直读。
- **可选原生音视频素材（GPT-6.3 Astra）**：可直接将组会录音/录屏、顶会 Oral/Poster 讲解视频或机器人/仿真 Demo 视频附入会话，结合时间戳按 `L1/L2` 证据分级生成导师质询记录、日结或审稿补充依据。
- **防日常写代码会话误触发（可选）**：若同一 Codex 环境常用于纯工程开发且希望仅手动 `$research-lets-go` 触发，可将仓库根目录 [agents/openai.yaml](../../agents/openai.yaml) 中的 `allow_implicit_invocation` 改为 `false`。

---

## 方案 B：ChatGPT 网页端（ChatGPT Plugins & Projects）

> **说明**：OpenAI 已于 **2026-12-11** 正式下线标准版 Custom GPTs（部分延期企业/FedRAMP 工作区延至 2027-02-28），官方迁移路径为 **ChatGPT Plugins** 与 **ChatGPT Projects**。

### 方式 B1：ChatGPT Plugins 一键 ZIP 导入（推荐，支持单技能或 5 技能全家桶）

运行打包脚本导出符合 **Agent Plugins 1.0** 标准的 ZIP 包：

```bash
# 仅打包 research-lets-go（内置 plugin.json、SKILL.md、openai.yaml 与全部 15 份 references/*.md）
python3 ./scripts/build_chatgpt_pack.py --plugin-zip

# 全家桶多技能插件包（自动打包同级目录中的 research-lets-go + journal-presets + cite-guard + eq2word + tab2word，
# 5 个技能按需独立加载、互不污染上下文；可用 --suite-root 指定自定义父目录）
python3 ./scripts/build_chatgpt_pack.py --suite-plugin-zip
```

随后在 ChatGPT 进入 **Plugins → Upload ZIP**，上传生成的 `adapters/gpt/research-lets-go-chatgpt-plugin.zip` 或 `adapters/gpt/research-skill-suite-plugin.zip` 即可直接启用（无需手工复制指令或逐个上传参考文件）。

### 方式 B2：ChatGPT Projects（快速手工配置）

运行一键打包脚本同步最新指令与全部参考文档到 `adapters/gpt/chatgpt-dist/`：

```bash
python3 ./scripts/build_chatgpt_pack.py
```

随后按 4 步配置：
1. 在 ChatGPT 新建 **Project**（建议命名：`科研-现在就出发 · Research, Let's Go!`）；
2. 将 `adapters/gpt/chatgpt-dist/CHATGPT_PROJECT_INSTRUCTIONS.md` 全文粘贴到 **Project Instructions**（兼容说明：同目录仍同步保留内容一致的 `CUSTOM_GPT_INSTRUCTIONS.md` 供延期至 2027-02-28 的企业工作区使用）；
3. 将 `adapters/gpt/chatgpt-dist/knowledge/` 里的全部 **15 个 `.md` 文件**（含 Stage 1R 前沿雷达指南 [weekly-radar.md](../../references/weekly-radar.md)）全选上传到 **Project Files**；
4. 开启 **Web Search**（支持 Stage 1 找文献实时检索验真与 Stage 1R 前沿雷达网页端巡检）与 **Code Interpreter**（可选，支持打包下载 `.md` 文件拖入 Obsidian）。
