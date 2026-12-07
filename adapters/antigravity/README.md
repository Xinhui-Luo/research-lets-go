# Antigravity（反重力）接入说明

Antigravity 原生支持 `SKILL.md` 开放标准与渐进式加载（Progressive Disclosure），直接软链指向根目录的 `research-lets-go` 即可使用。

## 一键安装（Windows / macOS / Linux 全支持）

```bash
# 推荐：跨平台 Python 安装器（Windows 免管理员权限自动创建目录联接；加 --with-pdf-tools 可顺手装轻量 pymupdf）
python scripts/install.py --target antigravity --scope global

# Windows PowerShell 包装脚本：
# powershell -ExecutionPolicy Bypass -File scripts/install.ps1 --target antigravity --scope global

# macOS / Linux 亦支持 Bash 软链脚本（全局 / 项目级）：
bash ./scripts/install.sh --target antigravity --scope global
bash ./scripts/install.sh --target antigravity --scope project --project-dir /path/to/your-project
```

## 常用开箱口令

- **Stage 1 · 多 Agent 找文献与验真**：`用 research-lets-go 调研【方向】近 3 年核心文献，主线综述和反面批评都要，核验后存进 Obsidian 领域待读队列`
- **Stage 2 · 按需速览 / 精读 / 组会准备**：`用 research-lets-go 速览 /path/to/paper.pdf`（或指定「精读」「组会准备」；明确说「完整精读三件套」时一次出齐 3 文件）
- **Stage 3 · 开启模拟导师过招**：`模拟导师`（默认 🦊 老狐狸，可指定 4 种真实导师心态）
- **Stage 4 · 跨论文找 Gap 与立题 MVP**：`基于 Obsidian 里【领域名】已读论文做跨论文横评，帮我找 1–2 个能做 2–3 天证伪探针的立题方向`（也可按需追问公式/审自己初稿）
