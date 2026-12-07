# DeepSeek Harness (`dsh`) 与国产大模型专属接入说明

本目录为 **DeepSeek Harness（`deepseek-ai/deepseek-harness`，命令行 `dsh`）** 以及 **DeepSeek-V3 / V4 / R1、Kimi、Qwen、GLM** 等国产主力模型提供**原生一等公民适配**——无需退而求其次套用海外模型的通用模板。

---

## 方案 A：DeepSeek Harness (`dsh` CLI / Web 工作台) 原生接入（推荐）

DeepSeek Harness 基于 Cordis 插件微内核构建，原生支持扫描 `~/.dsh/skills/`（全局）与 `<项目根目录>/.dsh/skills/`（项目级最高优先级）下的 `SKILL.md`，并通过 `@deepseek-ai/dsh-tool-subagent` 提供上下文隔离的真并行子智能体。

### 1. 一键安装 Skill 到 `~/.dsh/skills/`（Windows / macOS / Linux 全支持）

在克隆下来的仓库根目录运行：

```bash
# 推荐：跨平台 Python 安装器（Windows 免管理员权限自动建目录联接；加 --with-pdf-tools 可装轻量 pymupdf）
python scripts/install.py --target deepseek-harness --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target deepseek-harness --scope global

# macOS / Linux 亦支持 Bash 软链脚本（自动软链至 ~/.dsh/skills/research-lets-go 与 ~/.agents/skills/research-lets-go）
bash ./scripts/install.sh --target deepseek-harness --scope global

# 若仅需在单个科研项目目录生效（install.py 与 install.sh 参数一致）：
python scripts/install.py --target deepseek-harness --scope project --project-dir /path/to/your-project
```

同时执行一次本地 Obsidian 知识库绑定（若尚未初始化）：

```bash
python3 ./scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config
```

### 2. 开启 `dsh` 真并行子智能体（`cordis.patch.yml`）

为了让 `research-lets-go` 在执行**四步找文献、从零开题逆向降维、深度精读独立盲审**时真正并发拉起 2–3 个隔离的后台子智能体（在 `dsh` 轨迹面板实时显示 `Tool call · subagent · 👨‍🍳 Blind-Peer-Reviewer` 等并行状态），请确保你的 Profile 已启用 `subagent` 插件族：

1. 参考本目录下的 [cordis.patch.example.yml](./cordis.patch.example.yml)，将配置合并进 `~/.dsh/profiles/<你的profile>/cordis.patch.yml`（**切勿直接修改 `cordis.yml`**，`dsh` 启动时会自动重写 `cordis.yml`）；
2. 终端运行以下命令确认插件树已生效：
   ```bash
   dsh --profile web --dump-config
   ```
3. **推理模型参数建议**：若底层挂载 `deepseek-reasoner`（R1）或深度思考模式，建议在模型路由配置中将 `maxTokens` 设为 **`12288` 或 `16384`**（防止 `<think>` 思维链占满输出窗口导致 `_Notes.md` 尾部截断），精读审稿 `temperature` 设为 **`0.2–0.3`**。

---

## 方案 B：Kimi Code / Qwen Code / Cline / Roo Code 等本地国产 Agent 接入

- 支持 `.agents/skills/` 标准目录的客户端（如 Kimi Code / OpenCode 等）：运行上面的 `--target deepseek-harness` 或 `--target all` 后即可自动识别 `~/.agents/skills/research-lets-go/SKILL.md`；
- 专项针对国产推理模型的**「防 `<think>` 思维链掏空正文」「防基金申报书公文套话」「Shell Heredoc 零转义损耗写盘」**校准细则已内置于 `references/deepseek-domestic-tuning.md`，本地 Agent 按需自动加载。

---

## 方案 C：Cherry Studio / Chatbox / DeepSeek 网页与国产 API 知识库接入

如果你在没有本地终端工具的桌面客户端（如 **Cherry Studio、Chatbox、Dify、Kimi+ 智能体**）中调用 DeepSeek-V3 / R1、Qwen 或 GLM API：

1. 运行同步打包脚本（确保与根仓库 `SKILL.md` 零漂移同步）：
   ```bash
   python3 ./scripts/build_chatgpt_pack.py
   ```
2. **系统提示词（System Prompt）**：打开本目录下自动生成的 **[DEEPSEEK_SYSTEM_PROMPT.md](./DEEPSEEK_SYSTEM_PROMPT.md)**（已专门注入国产推理模型防 `<think>` 正文缩水与防申报书公文腔硬约束，且不受海外 8000 字符裁剪限制），全文粘贴到助手的「系统提示词 / 角色设定」；
3. **挂载本地知识库（RAG / Files）**：将 `adapters/gpt/chatgpt-dist/knowledge/` 下的全部 `.md` 参考规范拖入客户端知识库，开启联网搜索（用于找文献验真），设 `max_tokens >= 12288`、`temperature = 0.25` 即可开箱使用。
