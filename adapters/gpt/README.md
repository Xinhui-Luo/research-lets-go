# GPT 生态接入说明（Codex CLI + ChatGPT Custom GPT / Projects）

## 方案 A：OpenAI Codex CLI（原生直读 `SKILL.md`，支持直写 Obsidian）

```bash
# 推荐：跨平台 Python 安装器（Windows / macOS / Linux 全支持，Windows 免管理员权限）
python scripts/install.py --target codex --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target codex --scope global

# macOS / Linux 亦支持 Bash 软链脚本：
bash ./scripts/install.sh --target codex --scope global
```

安装后在 Codex（桌面端 / CLI / IDE）中用 `$research-lets-go` 或自然语言即可触发完整流程（仓库自带官方规范 `agents/openai.yaml`，重型任务自动通过 `spawn_agent` 拉起多个可视并行子智能体，轻量问答单线程秒回）。

---

## 方案 B：ChatGPT 网页端（Custom GPT / Projects）

运行一键打包脚本同步最新角色花名册与核心工作流到 `adapters/gpt/chatgpt-dist/`：

```bash
python3 ./scripts/build_chatgpt_pack.py
```

### 30 秒配置
1. 在 ChatGPT 新建 Custom GPT（建议命名：`科研-现在就出发 · Research, Let's Go!`）或新建 Project；
2. 将 `adapters/gpt/chatgpt-dist/CUSTOM_GPT_INSTRUCTIONS.md` 全文粘贴到 **Instructions**；
3. 将 `adapters/gpt/chatgpt-dist/knowledge/` 里的全部 **13 个 `.md` 文件**全选上传到 **Knowledge / Files**；
4. 勾选 **Web Search**（支持 Stage 1 找文献实时检索验真）与 **Code Interpreter**（可选，支持打包下载 `.md` 文件拖入 Obsidian）。
