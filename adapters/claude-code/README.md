# Claude Code（CC）接入说明

Claude Code 原生扫描 `~/.claude/skills/`（全局）与 `.claude/skills/`（项目级）下的 `SKILL.md`，并通过 `~/.claude/agents/` 注册 4 位只读专家子智能体（`rlg-attribution-auditor`、`rlg-blind-peer-reviewer`、`rlg-literature-critic`、`rlg-baseline-hunter`），在文献调研、逆向降维与深度精读时真正并发运行。

## 一键安装

```bash
# 全局安装（推荐，在仓库根目录运行）
bash ./scripts/install.sh --target claude-code --scope global

# 项目级安装
bash ./scripts/install.sh --target claude-code --scope project --project-dir /path/to/your-project
```

## 推荐权限配置（可选，减少重复确认）

在 `~/.claude/settings.json` 或 `.claude/settings.local.json` 的 `permissions.allow` 中放行本地落盘脚本（将 `<SKILL_DIR>` 替换为本机克隆路径）：

```json
{
  "permissions": {
    "allow": [
      "Bash(python3 <SKILL_DIR>/scripts/search_papers.py*)",
      "Bash(python3 <SKILL_DIR>/scripts/save_to_obsidian.py*)",
      "Bash(python3 <SKILL_DIR>/scripts/init_obsidian_vault.py*)"
    ]
  }
}
```
