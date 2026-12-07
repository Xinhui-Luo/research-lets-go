# Claude Code（CC）接入说明

Claude Code 原生扫描 `~/.claude/skills/`（全局）与 `.claude/skills/`（项目级）下的 `SKILL.md`，并通过 `~/.claude/agents/` 注册 4 位只读专家子智能体（`rlg-attribution-auditor`、`rlg-blind-peer-reviewer`、`rlg-literature-critic`、`rlg-baseline-hunter`），在文献调研、逆向降维与深度精读时真正并发运行。

## 一键安装（Windows / macOS / Linux 全支持）

```bash
# 推荐：跨平台 Python 安装器（Windows 免管理员权限自动创建目录联接与硬链；加 --with-pdf-tools 可装轻量 pymupdf）
python scripts/install.py --target claude-code --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target claude-code --scope global

# macOS / Linux 亦支持 Bash 软链脚本（全局 / 项目级）：
bash ./scripts/install.sh --target claude-code --scope global
bash ./scripts/install.sh --target claude-code --scope project --project-dir /path/to/your-project
```

## 推荐权限配置（可选，减少重复确认）

在 `~/.claude/settings.json` 或 `.claude/settings.local.json` 的 `permissions.allow` 中放行本地落盘脚本（将 `<SKILL_DIR>` 替换为本机克隆路径）：

```json
{
  "permissions": {
    "allow": [
      "Bash(python3 <SKILL_DIR>/scripts/search_papers.py*)",
      "Bash(python3 <SKILL_DIR>/scripts/extract_pdf.py*)",
      "Bash(python3 <SKILL_DIR>/scripts/save_to_obsidian.py*)",
      "Bash(python3 <SKILL_DIR>/scripts/init_obsidian_vault.py*)"
    ]
  }
}
```
