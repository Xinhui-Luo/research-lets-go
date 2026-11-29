# Antigravity（反重力）接入说明

Antigravity 原生支持 `SKILL.md` 开放标准与渐进式加载（Progressive Disclosure），直接软链指向根目录的 `research-lets-go` 即可使用。

## 一键安装

```bash
# 全局生效（推荐，在仓库根目录运行）
bash ./scripts/install.sh --target antigravity --scope global

# 项目级生效（写入目标仓库 .agents/skills/research-lets-go）
bash ./scripts/install.sh --target antigravity --scope project --project-dir /path/to/your-project
```

## 常用开箱口令

- **精读并生成 3 文件落盘 Obsidian**：`用 research-lets-go 精读 /path/to/paper.pdf，存进我的 Obsidian 库`
- **开启模拟导师过招**：`模拟导师`（默认 🦊 老狐狸，可指定「让 👨‍🍳 掌勺大厨温和指导」或「让 👨‍🍳 掌勺大厨按审稿人拷打」）
- **按阶段点名/追问**：`公式 3 没看懂，给我讲透`（自动唤出 🦸 superhero ＋ 🐰 纯良小白兔 ＋ 🦊 小狐狸） / `记入想法库：……`（自动唤出 🎭 显眼包 ＋ 🦊 老狐狸）
