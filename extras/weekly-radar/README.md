# 可选扩展：前沿雷达（Stage 1R）定时自动化薄壳模板

> **核心原则：Skill ≠ Bot**
> `research-lets-go` 主线始终保持**跨平台、本地优先、按需触发**，不内置常驻守护进程，也不绑定任何单一聊天软件或调度器。定时推送属于**完全可选的外层「薄壳（thin shell）」**——只在预定时间拉起 Stage 1R 并传入你的本地 Profile；不使用本目录中的任何模板，对主流程无任何影响。

---

## 使用前准备与占位符约定

1. 已在 `<SKILL_DIR>/radar.config.local.json` 配好至少一个 Profile（可从 [`extras/radar-presets/`](../radar-presets/) 复制起步）。
2. 已**手动完整跑通至少一次** `mode: "light"`，确认 ISSN 召回、RSS 连通性、去重与简报输出路径均符合预期，再开启定时任务。
3. 下文所有模板均使用通用占位符，复制后请替换为**你本机的真实路径与标识**，切勿将包含个人路径、用户 ID 或房间 ID 的文件提交进公开仓库：

| 占位符 | 含义 |
| :--- | :--- |
| `<SKILL_DIR>` | `research-lets-go` 安装/克隆根目录 |
| `<VAULT_DIR>` | Obsidian 知识库根目录 |
| `<BRIEF_DIR>` | 简报输出目录（默认 `<VAULT_DIR>/01_AI_Papers/Briefs`） |
| `<AUTOMATION_DIR>` | 存放你本地薄壳脚本的独立目录（建议放在 `<SKILL_DIR>` 之外） |
| `<RUN_DIR>` | 单次运行的临时 JSON 输出目录（如系统临时目录下的子文件夹） |
| `<LOG_DIR>` | 本地运行日志目录 |
| `<PROFILE_ID>` | `radar.config.local.json` 中的 Profile 名称（如 `ai-ml`） |
| `<DOMAIN>` | 可选同步到 Obsidian 候选池的目标领域名（用于 `--sync-domain`） |
| `<USER_UID>` / `<ROOM_ID>` | 聊天平台接收人 UID 与目标房间/频道 ID |
| `<AGENT_CLI>` | 你本机使用的命令行智能体启动命令（如 `claude`、`codex` 等，按实际参数调整） |

---

## 模板一：Mirasim（助手 `job` + 定时任务提示词）

在 Mirasim 中创建一个周期性助手 `job`（例如每周一早上执行一次），绑定目标房间 `<ROOM_ID>`，并将下方提示词填入该 `job` 的任务指令中。

> **Windows PowerShell 特别提醒**：
> - **不要**在 Windows PowerShell 中直接调用无扩展名的 `mirasim-chat`（易因缺少可执行扩展名导致执行失败或弹出打开方式）。
> - **不要**在 `MIRASIM_CHAT_TOOL` 环境变量约定的官方入口之外自行调用 `post`。
> - 在 Mirasim 智能体定时 `job` 内部，请**直接调用内置的 `chat_reply` MCP 工具**回传消息，并通过 `attachments` 附上生成的简报文件、通过 `mentions` 提醒 `<USER_UID>`。

**建议的助手 `job` 参数示例**（以你当前 Mirasim 版本的定时任务表单字段为准）：

```yaml
name: weekly-radar-<PROFILE_ID>
schedule: "0 8 * * 1"   # 每周一 08:00（本地时区）
room_id: "<ROOM_ID>"
```

**可直接复制的定时任务提示词（Prompt）**：

```text
请以 `research-lets-go` 的 Stage 1R（Weekly Radar）流程，使用配置文件 `<SKILL_DIR>/radar.config.local.json` 中的 profile `<PROFILE_ID>` 执行本期每周前沿雷达，严格遵守 `references/weekly-radar.md` 的核验、去重与 N1/N2 信源门禁：

1. 使用该 profile 默认设置（推荐 `mode: "light"` 仅按 L2 摘要拆解以控 Token；除非我明确要求 `deep`，否则不要下载全文 PDF）。
2. 先执行 `search_papers.py scan-venues --config "<SKILL_DIR>/radar.config.local.json" --profile "<PROFILE_ID>"`（不传 `--to-date`）与 `fetch_news.py --config "<SKILL_DIR>/radar.config.local.json" --profile "<PROFILE_ID>" --ledger "<BRIEF_DIR>/_data/ledger.json"`（若并发派发只读子智能体，子智能体内禁止传 `--cache`）。
3. 遇付费墙、登录墙或验证码一律跳过并在 `verification.sources_summary` 说明；N3 线索必须溯源至 N1/N2 或原论文，严禁直接入稿。
4. 逐条用 `search_papers.py verify` 核验候选论文的 DOI 或 arXiv ID，并将本期结果保存为 `<BRIEF_DIR>/_data/YYYY-MM-DD.json`。
5. 仅在主线程依次执行：
   - `python -B scripts/radar_brief.py check-dedup --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json"`（如需联合去重，可按需附加 `--vault "<VAULT_DIR>" --include-vault-notes --include-zotero`）
   - `python -B scripts/radar_brief.py validate --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json"`
   - `python -B scripts/radar_brief.py render --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json" --update-ledger`
   - （可选，仅在明确需要回写候选池时附加：`--sync-candidates --sync-domain "<DOMAIN>" --sync-tiers "A"`）
6. 完成后调用内置 `chat_reply` MCP 工具回复本房间：正文给 3–5 句本期核心摘要（含 A 级篇数、状态更新与重要动态），在 `attachments` 中附上新生成的 HTML 简报路径（可同时附 Markdown 索引），在 `mentions` 中填入 `["<USER_UID>"]`。
   （Windows 环境提醒：严禁调用无扩展名的 `mirasim-chat`，也不要在 `MIRASIM_CHAT_TOOL` 之外调用 `post`。）
```

**关键开关与成本权衡**：
- **`--update-ledger`**：渲染完成后自动更新 `_data/ledger.json`，供下期跨期去重与预印本转正检测（`STATUS_UPGRADE`）。
- **`--sync-candidates`**：**默认关闭（opt-in）**；仅当显式传入（配合 `--sync-domain` / `--sync-tiers`）时，才会通过 `save_to_obsidian.py save-candidates` 将非撤稿候选论文写入 Obsidian 领域候选池。
- **`light` vs. `deep`**：定时周报强烈建议用 **`light`**（省 Token、耗时稳、不易触及额度上限）；**`deep`** 会尝试抓取并解析 A 级开放获取 PDF 全文，Token 与运行时间显著增加，更适合按需手动触发或月度精扫。

---

## 模板二：Windows Task Scheduler（PowerShell 5.1+）

将下方脚本保存为 `<AUTOMATION_DIR>\run-weekly-radar.ps1`（使用 UTF-8 编码）。脚本先用 `python -B` 完成零 Token 预抓取，再拉起 CLI 智能体。

```powershell
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"

$SkillDir   = "<SKILL_DIR>"
$BriefDir   = "<BRIEF_DIR>"
$ProfileId  = "<PROFILE_ID>"
$ConfigPath = Join-Path $SkillDir "radar.config.local.json"
$RunDir     = Join-Path $env:TEMP ("weekly-radar-" + (Get-Date -Format "yyyyMMdd"))

New-Item -ItemType Directory -Force -Path $RunDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $BriefDir "_data") | Out-Null

$VenuesOut = Join-Path $RunDir "radar_venues.json"
$NewsOut   = Join-Path $RunDir "radar_news.json"
$Ledger    = Join-Path $BriefDir "_data\ledger.json"
$Cache     = Join-Path $BriefDir "_data\feed_cache.json"

Push-Location $SkillDir
try {
    # 1. 预抓取（Windows 请用 python 或 py -3，避免 Microsoft Store 的 0 字节 python3 占位符）
    python -B scripts\search_papers.py scan-venues --config $ConfigPath --profile $ProfileId --out $VenuesOut
    if ($LASTEXITCODE -ne 0) { throw "scan-venues failed with exit code $LASTEXITCODE" }

    python -B scripts\fetch_news.py --config $ConfigPath --profile $ProfileId --ledger $Ledger --cache $Cache --out $NewsOut
    if ($LASTEXITCODE -ne 0) { throw "fetch_news failed with exit code $LASTEXITCODE" }

    # 2. 唤醒 CLI 智能体完成核验、撰稿与渲染（按实际 <AGENT_CLI> 参数替换）
    $Prompt = "使用 profile '$ProfileId' 执行 research-lets-go Stage 1R。已预抓取文件：$VenuesOut 与 $NewsOut。请按 references/weekly-radar.md 核验候选论文，生成 JSON 并运行 check-dedup、validate 与 render --update-ledger。"
    & "<AGENT_CLI>" $Prompt
    if ($LASTEXITCODE -ne 0) { throw "agent CLI failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
```

**注册每周一 08:00 计划任务**（在 PowerShell 中运行）：

```powershell
schtasks /Create /TN "ResearchLetsGo-WeeklyRadar" /SC WEEKLY /D MON /ST 08:00 /TR "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"<AUTOMATION_DIR>\run-weekly-radar.ps1`""
```

---

## 模板三：macOS `launchd` 与 Linux `cron`

### 1. 共用 Shell 包装脚本（`<AUTOMATION_DIR>/run-weekly-radar.sh`）

保存后执行 `chmod +x "<AUTOMATION_DIR>/run-weekly-radar.sh"`：

```bash
#!/usr/bin/env bash
set -euo pipefail

export PYTHONUTF8=1
export PYTHONDONTWRITEBYTECODE=1

SKILL_DIR="<SKILL_DIR>"
BRIEF_DIR="<BRIEF_DIR>"
PROFILE_ID="<PROFILE_ID>"
PYTHON_BIN="${PYTHON_BIN:-python3}"
CONFIG_PATH="${SKILL_DIR}/radar.config.local.json"
RUN_DIR="$(mktemp -d "${TMPDIR:-/tmp}/weekly-radar.XXXXXX")"
trap 'rm -rf "${RUN_DIR}"' EXIT

mkdir -p "${BRIEF_DIR}/_data"

VENUES_OUT="${RUN_DIR}/radar_venues.json"
NEWS_OUT="${RUN_DIR}/radar_news.json"
LEDGER="${BRIEF_DIR}/_data/ledger.json"
CACHE="${BRIEF_DIR}/_data/feed_cache.json"

cd "${SKILL_DIR}"
"${PYTHON_BIN}" -B scripts/search_papers.py scan-venues \
  --config "${CONFIG_PATH}" --profile "${PROFILE_ID}" --out "${VENUES_OUT}"

"${PYTHON_BIN}" -B scripts/fetch_news.py \
  --config "${CONFIG_PATH}" --profile "${PROFILE_ID}" \
  --ledger "${LEDGER}" --cache "${CACHE}" --out "${NEWS_OUT}"

PROMPT="使用 profile '${PROFILE_ID}' 执行 research-lets-go Stage 1R。已预抓取文件：${VENUES_OUT} 与 ${NEWS_OUT}。请按 references/weekly-radar.md 核验候选论文，生成 JSON 并运行 check-dedup、validate 与 render --update-ledger。"
"<AGENT_CLI>" "${PROMPT}"
```

### 2. macOS `launchd`（`.plist`）

保存到 `~/Library/LaunchAgents/com.example.research-lets-go.weekly-radar.plist`（注意：`launchd` 不会展开 `~`，请将下方示例 XML 中已转义为 `&lt;AUTOMATION_DIR&gt;` / `&lt;LOG_DIR&gt;` 的占位符替换为你的绝对路径）：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.example.research-lets-go.weekly-radar</string>

  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>&lt;AUTOMATION_DIR&gt;/run-weekly-radar.sh</string>
  </array>

  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHONUTF8</key>
    <string>1</string>
    <key>PYTHONDONTWRITEBYTECODE</key>
    <string>1</string>
    <key>PATH</key>
    <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>

  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key>
    <integer>1</integer>
    <key>Hour</key>
    <integer>8</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>

  <key>StandardOutPath</key>
  <string>&lt;LOG_DIR&gt;/weekly-radar.out.log</string>
  <key>StandardErrorPath</key>
  <string>&lt;LOG_DIR&gt;/weekly-radar.err.log</string>
</dict>
</plist>
```

加载任务（请提前创建 `<LOG_DIR>`）：

```bash
launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/com.example.research-lets-go.weekly-radar.plist
```

### 3. Linux `cron`

执行 `crontab -e` 添加以下两行（`cron` 默认 `PATH` 较精简，请确保包含 `python3` 与 `<AGENT_CLI>` 所在目录）：

```cron
PATH=/usr/local/bin:/usr/bin:/bin
0 8 * * 1 "<AUTOMATION_DIR>/run-weekly-radar.sh" >> "<LOG_DIR>/weekly-radar.log" 2>&1
```

---

## 可选模式：预抓取与 AI 拆分（Pre-Fetch + AI Split）

将**确定性抓取**交给操作系统定时器中的 Python 脚本，把**核验、判断与写作**交给智能体，可显著降低智能体在线等待时间（wall-time）与 Token 消耗：

```bash
# 阶段 A：确定性预抓取（零 LLM Token，可安全使用 --cache）
python -B scripts/search_papers.py scan-venues \
  --config "<SKILL_DIR>/radar.config.local.json" \
  --profile "<PROFILE_ID>" \
  --out "<RUN_DIR>/radar_venues.json"

python -B scripts/fetch_news.py \
  --config "<SKILL_DIR>/radar.config.local.json" \
  --profile "<PROFILE_ID>" \
  --ledger "<BRIEF_DIR>/_data/ledger.json" \
  --cache "<BRIEF_DIR>/_data/feed_cache.json" \
  --out "<RUN_DIR>/radar_news.json"

# 阶段 B：智能体读取上述两份 JSON -> 逐条 verify -> 产出 <BRIEF_DIR>/_data/YYYY-MM-DD.json -> 主线程后处理
python -B scripts/radar_brief.py check-dedup --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json"
python -B scripts/radar_brief.py validate    --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json"
python -B scripts/radar_brief.py render      --profile "<PROFILE_ID>" --input "<BRIEF_DIR>/_data/YYYY-MM-DD.json" --update-ledger
```

> 如需在渲染阶段将 A 级候选同步入 Obsidian 候选池，可在 `render` 末尾追加 `--sync-candidates --sync-domain "<DOMAIN>" --sync-tiers "A"`；如需在 `check-dedup` / `render` 中联合比对已有 Obsidian 笔记与本地 Zotero 库（只读），可追加 `--vault "<VAULT_DIR>" --include-vault-notes --include-zotero`。

---

## Token、额度与并发卫生清单

- **先 `light` 后 `deep`**：始终以 `mode: "light"` 起步，确认每周输出量与开销可控后再考虑对个别重要期次启用 `deep`。
- **先手动验证一次**：切勿在未手动成功跑通前直接开启定时任务或聊天室推送，避免把配置错误反复刷屏或白耗额度。
- **严禁并发写 `--cache`**：`fetch_news.py --cache` 会读写同一份 ETag / Last-Modified 缓存文件；**不要**在多个并发子智能体或同时触发的定时任务中共享 `--cache`（请仅在单线程预抓取或主线程中传入）。
- **错峰与单写入门禁**：若维护多个 Profile，建议在调度器中错开执行时间（如间隔 10–15 分钟），并始终仅在主线程执行 `radar_brief.py render --update-ledger`（及可选 `--sync-candidates`）。
- **保持透明跳过**：遇 401/403/429、登录墙、付费墙或验证码时一律跳过并记录缺口，不尝试绕过任何访问限制。

---

## English Quick Note

**Skill ≠ Bot**: `research-lets-go` stays cross-platform and on-demand with no built-in daemon. This document collects optional thin-shell scheduling templates for **Mirasim** (using the built-in `chat_reply` MCP tool with `attachments` and `mentions`; on Windows PowerShell, do not invoke extensionless `mirasim-chat` or call `post` outside `MIRASIM_CHAT_TOOL`), **Windows Task Scheduler**, **macOS `launchd`**, and **Linux `cron`**, plus a **pre-fetch + AI split** pattern (`scan-venues` + `fetch_news.py` before waking the agent). Replace all `<PLACEHOLDER>` tokens with your own local values, start with `mode: "light"`, verify once manually before enabling schedules, and never pass `fetch_news.py --cache` concurrently across parallel subagents.
