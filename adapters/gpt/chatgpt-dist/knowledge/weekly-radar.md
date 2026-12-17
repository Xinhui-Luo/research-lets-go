# 前沿雷达：每周论文推荐与学术新闻跟踪指南（Stage 1R · Weekly Radar）

本手册驱动「科研-现在就出发」的 **Stage 1R（周期性前沿追踪）**，用于按周（或自定义时间窗）对外扫描**值得读的新论文**与**可核查的学术/工程动态**，并输出 JSON 单一真源、**HTML 深度阅读版**与 **Obsidian 极简 Markdown 索引版**。

> **与现有模式的边界**：
> - `Stage 1` 找文献 = **一次性**按需摸底、单篇定位或立题查重；
> - `save-weekly` 周复盘 = **向内**复盘“我本周推进了什么 + 库体检”；
> - `Stage 1R` 前沿雷达 = **向外**周期性追踪“学界/业界本周新发了什么论文与真实动态”。

---

## 一、三档渐进式配置（不把私有路径提交进公开仓）

1. **Level 0 · 零配置即跑**：若用户未建 `radar.config.local.json`，直接调用 `save_to_obsidian.py memory --action show` 读取 `Research_Memory.md` 的研究主线、硬约束与已排除死胡同，先跑一版 `light` 轻简报。
2. **Level 1 · 对话式 3 步订阅向导（或从跨学科预设起步）**：当用户首次想长期按周追踪、尚未创建 `radar.config.local.json`（已加入 `.gitignore` 与 `install.py` 忽略列表）时，优先按以下 3 步对话引导生成（**切勿让用户手查 ISSN**）：
   - **① 定方向与排噪**：询问 1–2 条核心追踪主线，以及需要排除的噪音关键词/跨界场景（映射为 `priorities`、`core_question`、`exclude_terms`）。
   - **② 定信源并用 `lookup-venue` 自动查 `issn_l`**：询问用户熟悉的 3–5 本期刊/会议/实验室或 arXiv 分类；对每本期刊/会议，先运行 `python scripts/search_papers.py lookup-venue --query "<期刊/会议名>"`（可选 `--type journal`、`--sort citations`），将候选的 `name`、`issn_l`、`publisher` 与 `works_count` 展示给用户确认后再写入 `venue_issns`，同时填入 `arxiv_categories`、`news_feeds` 与 `github_repos`。
   - **③ 定口径与预览落盘**：询问默认引文格式（`citation_style`，如 `gbt7714` / `bibtex` / `ieee`）、默认成本档位（`light` / `deep`）以及「论文 + 学术新闻」还是「仅论文」（仅论文时保持 `news_feeds` 为空或 `enabled: false`）；最后向用户展示完整配置预览，确认后再写入根目录 `radar.config.local.json`。
   - *快捷起步*：也可直接复制根目录 `radar.config.example.json` 为 `radar.config.local.json`，或参考 `extras/radar-presets/` 中的跨学科起点模板（`README.md`、`ai-ml.json`、`robotics-control.json`、`biomed-life-sciences.json`）。
3. **Level 2 · 多 Profile 进阶配置**：在 `radar.config.local.json` 的 `profiles` 下维护多条独立追踪线（支持自定义 `output_dir`、`priorities`、`core_question`、`concepts` 易混淆概念辨析、`vault_notes_dirs`、`pdf_dirs`、`legacy_lists`、`reference_lists`，以及可选联合去重与候选同步字段 `auto_include_vault_notes`、`include_zotero`、`zotero_data_dir`、`sync_to_obsidian_domain`、`sync_tiers`）。未指定 `output_dir` 时，优先使用 `obsidian.config.local.json` 的 `folders.ai_briefs` 或 `folders.ai_notes` 同级 `Briefs/`，默认落盘至 `<Vault>/01_AI_Papers/Briefs/`。

> **各脚本的配置读取契约**：
> - `search_papers.py scan-venues --config <path> [--profile <id>]`：**仅显式传参时加载**（不传 `--config` 不会自动读取 `radar.config.local.json`），读取 `venue_issns`、`arxiv_categories`、`window_days`（未传日期或 `--days` 时作为默认 `--days`）、`exclude_terms` 与 `exclude_venues`，并与命令行参数合并。
> - `fetch_news.py`：**自动加载**根目录 `radar.config.local.json`（除非传 `--no-config`、显式 `--config` / `RESEARCH_LETS_GO_RADAR_CONFIG`，或显式传 `--feed`）；读取 `window_days`（未传日期或 `--days` 时作为默认 `--days`）、`news_feeds`、`github_repos`、`news_include_keywords` 与 `news_exclude_keywords`。若已加载配置但 `enabled` 源为 `0` 且未传 `--feed`，返回 `status: "ok", items: []` 并以退出码 `0` 结束。
> - `radar_brief.py`：**自动加载**根目录 `radar.config.local.json`（可用 `--config` 覆盖或 `--no-config` 禁用）；`validate`、`check-dedup`、`build-ledger`、`render` 均支持 `--config` / `--profile` / `--no-config`。其中 `build-ledger` / `check-dedup` / `render` 读取 `auto_include_vault_notes`（默认 `false`）、`include_zotero`（默认 `false`）与 `zotero_data_dir`；`render` 读取 `sync_to_obsidian_domain` 与 `sync_tiers`（默认 `A`），但**仅在显式传入 `--sync-candidates` 时才执行候选队列写入**。

> **可选定时自动化模板**：若希望按周自动触发巡检与简报生成，详见 `extras/weekly-radar/README.md`（提供 Mirasim 薄壳模板含 `chat_reply`、Windows Task Scheduler、macOS `launchd`、Linux `cron` 及可选预抓取模式）。

---

## 二、论文推荐硬红线（Papers）

1. **诚实时间窗**：主窗口默认 `7–14 天`；若窄领域当周产量有限，须在 `coverage_note` 坦诚说明，**绝不把旧文伪装成本周新作**。每篇按权威接口实查日期标 `本周新作` / `近期补漏` / `年度顶刊补漏`。
2. **单刊 ISSN 扫描**：使用 `search_papers.py scan-venues --issns ... --from-date YYYY-MM-DD`，**默认不传 `--to-date`**（防止漏掉 Elsevier 等提前挂次年卷期的最新在线文章）。
3. **两档成本与证据分级（与全局 `L1–L3` 对齐）**：
   - **`light`（默认，省 Token）**：A 级精读也严格按 `L2` 摘要做结构化拆解，并在 `to_verify_in_fulltext` 列出待下全文核查项；
   - **`deep`（进阶）**：对 A 级先核查 OpenAlex `open_access_url` / arXiv PDF，若有开放全文则用 `scripts/extract_pdf.py text --strip-references` 通读关键方程与量化结果；闭源仍严格按摘要拆解。
   - **严禁 `L4` 模型记忆编造**；无摘要者标「据题名」，绝不编造方法细节或数值。
4. **发表平台层次**：按该学科公认层次标注（如航天控制顶刊、通信顶刊、预印本等），不机械套用计算机 CCF；无统一评级时如实写「专业期刊/会议」。
5. **100% 真实核验与撤稿检查**：
   - 期刊/会议走 Crossref 单条 DOI（`search_papers.py verify --doi ...`），严格区分 **`updated-by`**（挂在**被撤稿/勘误的原论文**上，用于判定 `retracted` / `expression_of_concern` / `updated`）与 **`update-to`**（挂在**撤稿/勘误声明本身**上，如 `retraction_notice`，提示勿把声明当作原研究引用）；
   - arXiv 走 HTTPS API + DataCite 双核验（`10.48550/arXiv.*` 不在 Crossref 注册，`verify` 会自动路由至 arXiv + DataCite），并核对 `journal_ref` 排查往年会议旧文后传；
   - 查无实据的条目一律剔除。
6. **跨期去重、Vault/Zotero 联合查重与预印本转正**：运行 `radar_brief.py check-dedup` 默认扫描 `_data/` 与配置目录并自动排除待检 JSON 自身；若启用 `--include-vault-notes` 或 `--include-zotero`（严格通过 `zotero_bridge.py` 只读访问，新增 `zotero_library` 桶；未配置或缺失时记录 warning 并优雅跳过），会同步比对 Obsidian 已读笔记与本地 Zotero 个人库。去重状态优先级为：
   `HARD_DUPLICATE > INTERNAL_DUPLICATE > STATUS_UPGRADE > IN_REFERENCE_LIST > IN_VAULT_NOTES > IN_ZOTERO > IN_LOCAL_LIBRARY > CLEAN`。
   若显式传 `--ledger <path>`，则会**覆盖**目录扫描；首次运行 `ledger.json` 缺失时按空台账优雅处理并附 `warnings`，同时排除来源文件名与待检 JSON 相同的条目。若往期推荐过的 arXiv 预印本本周**正式见刊或撤稿**（`STATUS_UPGRADE`），移入顶部 `status_updates` 卡片，不丢弃也不冒充新作。

---

## 三、学术新闻跟踪硬红线（Academic News & Signals）

建议每期精选 **3–6 条**，宁缺毋滥，拒绝营销号标题党。

### 1. 五类允许信号（`category`）
- `status`：论文状态变更（预印本转正、重磅撤稿/勘误/复现争议）
- `milestone`：重大科研与工程里程碑（真实实验、实机/在轨/临床进展）
- `release`：开源/数据集/基准/工具发布（支持 `github_repos` 自动盯 `releases.atom`）
- `event`：会议/征稿/专刊/奖项（顶会 CFP、DDL、放榜）
- `policy`：基金/政策/标准/产业风向（资助指南、监管审批、行业标准、算力动态）

### 2. 信源三级门禁（`source_tier`）
- **`N1` 一手官方源（可直接采用）**：高校/实验室官博、学会与会议官网、资助/监管机构、GitHub Releases、Crossref 撤稿记录。
- **`N2` 权威科学媒体（可采用，标注媒体名）**：如 *Nature News*、*ScienceInsider*、*IEEE Spectrum*、*Quanta*、*MIT Tech Review*、*ACM TechNews* 等。
- **`N3` 社区热榜与聚合（仅作线索，禁止直接入稿！）**：如 HuggingFace Daily Papers、AlphaXiv、Hacker News、Reddit。发现线索后**必须溯源到 `N1`/`N2` 或原论文**；`radar_brief.py validate` 会硬性拦截 `source_tier: "N3"`。

> `fetch_news.py` 中若显式填写了非法 `tier` 值，会 **fail-safe 降级为 `N3`** 并写入 `warnings`（省略 `tier` 仍默认 `N2`）；设置 `--days` / `--from-date` / `--to-date` 时默认丢弃无日期条目（可用 `--keep-undated` 保留）。

### 3. 反吹牛字段规范（硬校验 vs 软提示）
- **硬校验必填（`radar_brief.py validate` 缺失或非法即报错拦截）**：
  - `title`：简洁准确的事实性标题；
  - `event_date`：原始事件/论文日期（若与媒体报道日不同，另填 `reported_date`，防止翻炒旧闻）；
  - `verified_facts`：**已落地事实**（已开源、已发表、已获批、已实测的具体内容）；
  - `url`：可公开访问的一手 `http(s)` 链接；
  - `source_tier`（仅 `N1` / `N2`）与 `category`（上述五类之一）。
- **推荐填写（`validate` 缺失时仅给 soft warning，不阻塞渲染）**：
  - `claims_or_roadmap`：**宣称与蓝图**（愿景、路线图或待验证指标；纯事实可留 `""`）；
  - `impact`：**对用户课题的实际影响与边界**。

> 遇登录墙、付费墙、反爬/CAPTCHA 或 429 **一律跳过**，写入 `verification.sources_summary` 透明交代缺口，绝不绕过访问限制。

---

## 四、角色分工与本地命令速查

重型并发通道下，主线程可并发派 2 个只读子智能体：**⚔️ 大将军**（ISSN 巡检 + 主题检索）∥ **🎭 显眼包**（只读 RSS 抓取且**禁传 `--cache`** + 交叉/新闻线索溯源）；返回后主线程由 **🦸 superhero** 核验去重、**🦊 老狐狸** 定级，**仅由主线程写盘渲染与更新缓存/台账**。

```bash
# 0. （配置订阅时）按期刊/会议名称反查 OpenAlex ISSN-L 与出版商信息
#    返回 venues[]（name, issn_l, issns, type, publisher, works_count, cited_by_count, homepage_url）
python scripts/search_papers.py lookup-venue \
  --query "Journal of Guidance Control and Dynamics" \
  [--type journal] [--sort relevance|citations] [--limit 8] [--mailto ...] [--timeout 15] [--out /tmp/venues.json]

# 1. 按单本 ISSN 巡检顶刊 + arXiv 分类（不设 --to-date 保留预排次年卷期；也可显式传 --config radar.config.local.json）
python scripts/search_papers.py scan-venues \
  --issns 0731-5090 0018-9251 --arxiv-cats cs.RO cs.SY \
  --days 14 --exclude "medical|clinical" --exclude-venue "zenodo|figshare" \
  --out /tmp/radar_venues.json

# 2. 概念块补搜（支持精确日期窗与 --exclude-venue）
python scripts/search_papers.py search \
  --blocks "term a|synonym a" "term b|synonym b" \
  --days 14 --sources openalex,arxiv --sort recent --out /tmp/radar_search.json

# 3. 逐条核验 DOI（含 Crossref updated-by/update-to 撤稿区分）或 arXiv（含 DataCite）
python scripts/search_papers.py verify --doi "10.xxxx/xxxxx"
python scripts/search_papers.py verify --arxiv-id "2612.00001"

# 4. 抓取 RSS 2.0 / Atom 学术新闻与 GitHub Releases（自动加载 radar.config.local.json，子智能体内勿传 --cache；0 启用源返回空 items）
python scripts/fetch_news.py \
  --config radar.config.local.json --days 14 \
  --ledger <BRIEF_DIR>/_data/ledger.json --out /tmp/radar_news.json

# 5. 将精选结果保存为 <BRIEF_DIR>/_data/YYYY-MM-DD.json 后，去重 + 校验 + 渲染 + 更新台账
#    （若 --input 位于 _data/ 之外，render --update-ledger 会先快照至 _data/<stem>.json 再重建台账）
python scripts/radar_brief.py check-dedup --input <BRIEF_DIR>/_data/2026-12-21.json \
  --vault <VAULT> --include-vault-notes --include-zotero
python scripts/radar_brief.py validate    --input <BRIEF_DIR>/_data/2026-12-21.json
python scripts/radar_brief.py render      --input <BRIEF_DIR>/_data/2026-12-21.json --update-ledger \
  --vault <VAULT> --include-vault-notes --include-zotero \
  --sync-candidates --sync-domain <Domain> --sync-tiers A
```

**`radar_brief.py` 可选联动参数说明**：
- `build-ledger` / `check-dedup` / `render` 共用联合去重参数：
  - `--vault <path>`：显式指定 Obsidian Vault 路径（用于解析 `Notes/`、默认 `Briefs/` 与候选同步目标）；
  - `--include-vault-notes`：自动纳入当前 Vault 的 `Notes/` 目录参与去重（对应 profile 的 `auto_include_vault_notes`，默认 `false`）；
  - `--include-zotero` / `--zotero-data-dir <path>`：通过 `zotero_bridge.py` 严格只读纳入本地 Zotero 个人库（对应 profile 的 `include_zotero` 默认 `false` 与 `zotero_data_dir`；在台账中新增 `zotero_library` 桶并输出 `IN_ZOTERO` 状态；未配置或目录缺失时附 warning 优雅跳过）。
- `render` 专属显式候选同步参数（**仅显式 opt-in，未传 `--sync-candidates` 时绝不写入候选队列**）：
  - `--sync-candidates`：将精选条目委托给 `save_to_obsidian.py save-candidates` 写入对应领域 MOC 待读候选队列（严格守住单写者门禁，且自动跳过已撤稿论文 `is_retracted`）；
  - `--sync-domain <Domain>`：指定同步的目标领域（覆盖 profile 的 `sync_to_obsidian_domain`）；
  - `--sync-tiers <A,B,C>`：指定同步的推荐分级（覆盖 profile 的 `sync_tiers`，默认 `A`）。

*(跨平台与 Windows PowerShell 提示：Linux/macOS 可按需使用 `python3`；Windows 请使用 `python` 或 `py -3`（避开 Microsoft Store 0 字节 `python3` 占位符），将 `/tmp` 替换为 `$env:TEMP`、行尾续行符 `\` 替换为反引号 `` ` ``（或写成单行），并优先使用各脚本内置 `--out` 写入 UTF-8 文件，避免 PowerShell 5.1 的 `>` 重定向产生 UTF-16LE 编码。已存在的同名 `.md` 重渲染时会自动保留 `<!-- USER-NOTES-START --> ... <!-- USER-NOTES-END -->` 手写批注区。)*

---

## 五、最小 JSON 结构示例

```json
{
  "date": "2026-12-21",
  "mode": "light",
  "title": "每周前沿简报",
  "window_summary": "检索窗口：2026-12-07 至 2026-12-21",
  "coverage_note": "主窗口内核实 X 篇新作；若产量有限在此透明说明补漏口径。",
  "status_updates": [
    {
      "badge": "预印本转正",
      "title": "Previously Featured Preprint Now Published",
      "authors": "First A., Second B.",
      "meta": "Journal Name · 2026-12-16（原 arXiv:2611.12345）",
      "doi": "10.1000/published.12345",
      "arxiv_id": "2611.12345",
      "url": "https://doi.org/10.1000/published.12345",
      "link_label": "正式版原文",
      "paragraphs": [
        "该文曾在往期简报中以预印本收录，本周已正式见刊（或发生撤稿/勘误），此处汇总关键变化。"
      ],
      "caution": "请以正式版数值为准，不作为全新工作重复推荐。"
    }
  ],
  "tier_a": [
    {
      "title": "Verified Paper Title",
      "title_zh": "中文简译",
      "authors": "First A., Second B., et al.",
      "venue": "Journal Name",
      "venue_tier": "领域顶刊",
      "pub_date": "2026-12-18",
      "time_tag": "本周新作",
      "doi": "10.1000/example.1",
      "evidence_level": "闭环仿真",
      "read_basis": "L2 据摘要",
      "topics": ["专题A"],
      "summary": "一句话定位。",
      "relevance": "与当前课题的衔接点。",
      "risk_boundary": "适用边界与局限。",
      "deep_dive": {
        "problem_formulation": "...",
        "method_breakdown": ["模块一", "模块二"],
        "verification_evidence": ["真实指标（严禁编造）"],
        "actionable_takeaways": ["可借鉴切入点"],
        "to_verify_in_fulltext": ["下载全文后重点核查项"]
      },
      "citation": "FIRST A, SECOND B. Verified Paper Title[J]. Journal Name, 2026."
    }
  ],
  "tier_b": [],
  "tier_c": [],
  "news": [
    {
      "title": "Project X Releases v2.0 Benchmark",
      "source_name": "Project X Official Blog",
      "source_tier": "N1",
      "category": "release",
      "event_date": "2026-12-19",
      "reported_date": "2026-12-19",
      "url": "https://example.org/releases/v2",
      "topics": ["专题A"],
      "verified_facts": "已公开 v2.0 代码、评估脚本与基准数据集。",
      "claims_or_roadmap": "路线图计划明年支持更多评测场景（尚未发布）。",
      "impact": "可作为后续基线对比基准。"
    }
  ],
  "reading_plan": [
    { "title": "Verified Paper Title", "ref": "[1]", "reason": "优先阅读理由。" }
  ],
  "verification": {
    "dedup_summary": "已比对历史简报与本地库，零硬重复。",
    "sources_summary": "OpenAlex + arXiv + Crossref + RSS；限流或需登录源已跳过。"
  }
}
```

*(常用可选字段：无状态更新时写 `"status_updates": []`；`tier_b` 条目可填 `pillar` 按主线分组，未填时回退 profile 的 `pillar_default`（默认 `"核心主线"`）；预印本填写 `arxiv_id`；单篇可用 `citation_style`（如 `"gbt7714"` / `"bibtex"`）覆盖默认引文风格，多行或 BibTeX 引文在 Markdown 中会自动以缩进代码块输出。)*

---

## 六、通用 API 踩坑备忘与网页端对等流程

- **OpenAlex**：无 API Key 时 `from_created_date` 返回 403，统一用 `from_publication_date`；宽词易混入天体物理/Zenodo 噪音，须配合 `--exclude` 与 `--exclude-venue`。
- **arXiv**：`http://` 端点可能返回空，统一用 `https://export.arxiv.org/api/query`。
- **Crossref**：批量 `query.bibliographic` 易触发 429，单条 DOI `works/<DOI>` 更稳；arXiv DOI（`10.48550/arXiv.*`）在 Crossref 404，必须走 DataCite + arXiv。
- **Semantic Scholar**：免费接口易 429，限流时记录跳过并在 `sources_summary` 说明。
- **ChatGPT 网页端对等流程**：开启 Web Search 按同样时间窗与 `L1–L3` / `N1–N2` 纪律串行核验（`N3` 线索同样必须溯源），以独立 Markdown 代码块输出简报索引，提示保存至 `01_AI_Papers/Briefs/weekly-radar_YYYY-MM-DD.md`。
