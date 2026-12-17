# 可选扩展：前沿雷达（Stage 1R）跨学科预设配置

> **说明**：本目录提供 3 份开箱即用的跨学科 `radar.config.*.json` 起步模板，**完全可选、非强制**。所有 ISSN 均经 OpenAlex `issn_l` 实查核验，所有默认启用的 RSS/RDF 新闻源与 GitHub Releases Atom 源均在整理时经公开 HTTP 200 及 XML 解析实测（不绕过付费墙、登录墙或验证码）。请复制到本地后按自己的课题增删，切勿将含私有路径或私人目录的配置提交进公开仓库。

---

## 预设总览

| 预设文件 | Profile ID | 默认期刊（`venue_issns`） | arXiv 分类 | 默认新闻源（`N1`/`N2`） | GitHub Releases |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [`ai-ml.json`](./ai-ml.json) | `ai-ml` | `1532-4435` (JMLR)、`2835-8856` (TMLR)、`0162-8828` (IEEE TPAMI)、`2522-5839` (*Nature Machine Intelligence*)、`2162-237X` (IEEE TNNLS)、`0004-3702` (*Artificial Intelligence*) | `cs.LG`, `cs.AI`, `cs.CL`, `cs.CV` | Google Research Blog (`N1`)、Hugging Face Blog (`N1`)、BAIR Blog (`N1`)、IEEE Spectrum AI (`N2`) | `pytorch/pytorch`、`huggingface/transformers`、`vllm-project/vllm` |
| [`robotics-control.json`](./robotics-control.json) | `robotics-control` | `1552-3098` (IEEE T-RO)、`0278-3649` (IJRR)、`0005-1098` (*Automatica*)、`0018-9286` (IEEE TAC)、`1063-6536` (IEEE TCST)、`2377-3766` (IEEE RA-L) | `cs.RO`, `eess.SY`, `math.OC` | IEEE Control Systems Society News (`N1`)、MIT News: Robotics (`N1`)、IEEE Spectrum Robotics (`N2`)、Robohub (`N2`) | `google-deepmind/mujoco`、`ros2/ros2`、`casadi/casadi` |
| [`biomed-life-sciences.json`](./biomed-life-sciences.json) | `biomed-life-sciences` | `0028-0836` (*Nature*)、`1548-7091` (*Nature Methods*)、`0733-222X` (*Nature Biotechnology*)、`1367-4803` (*Bioinformatics*)、`1553-734X` (*PLOS Computational Biology*)、`0305-1048` (*Nucleic Acids Research*) | `q-bio.QM`, `q-bio.GN` | NCBI Insights (`N1`)、EMBL News (`N1`)、Nature (`N2`)、Science News (`N2`) | `scverse/scanpy`、`samtools/samtools`、`nextflow-io/nextflow` |

> **小贴士**：
> - 三份预设默认均使用 `mode: "light"`、`window_days: 14`、`output_dir: ""`（未指定时默认落盘至 `<VAULT_DIR>/01_AI_Papers/Briefs/`），并预留了 Stage 1R 二期可选字段（`sync_to_obsidian_domain`、`sync_tiers`、`auto_include_vault_notes`、`include_zotero`、`zotero_data_dir`，默认全部关闭/留空）。
> - `biomed-life-sciences.json` 收录了综合期刊 *Nature*（`0028-0836`），并内置了基础非生物排除词；若只想紧盯计算生物与组学，可直接删除该 ISSN 或按需替换。
> - 三份预设各自使用不同的 `stem_prefix`（`weekly-radar-ai-ml` / `weekly-radar-robotics` / `weekly-radar-biomed`），方便合并后同一天运行而不覆盖文件。

---

## 快速启用（单预设）

将选中的预设复制到 `<SKILL_DIR>/radar.config.local.json`（该文件名已加入 `.gitignore`，不会被 Git 追踪）：

**macOS / Linux (bash / zsh)**：

```bash
cp "<SKILL_DIR>/extras/radar-presets/ai-ml.json" "<SKILL_DIR>/radar.config.local.json"
```

**Windows (PowerShell)**：

```powershell
Copy-Item "<SKILL_DIR>\extras\radar-presets\ai-ml.json" "<SKILL_DIR>\radar.config.local.json"
```

随后按需修改 `core_question`、`priorities`、`exclude_terms` 或 `output_dir`，建议先手动跑一次 `mode: "light"` 确认召回质量与信源连通性。

---

## 合并多个预设（多 Profile 配置）

每份预设本质上都是独立的单 Profile 配置。若需在同一份 `<SKILL_DIR>/radar.config.local.json` 中并行维护多条追踪线，只需将各自 `profiles` 下的键值合并到同一个 `profiles` 对象中，并设置一个 `default_profile`：

```json
{
  "default_profile": "ai-ml",
  "profiles": {
    "ai-ml": { "...": "粘贴 ai-ml.json 中 profiles['ai-ml'] 的完整对象" },
    "robotics-control": { "...": "粘贴 robotics-control.json 中 profiles['robotics-control'] 的完整对象" }
  }
}
```

运行命令时通过 `--profile` 指定目标追踪线（省略时使用 `default_profile`）：

```bash
python scripts/search_papers.py scan-venues --config "<SKILL_DIR>/radar.config.local.json" --profile robotics-control --out "<RUN_DIR>/radar_venues.json"
python scripts/fetch_news.py --config "<SKILL_DIR>/radar.config.local.json" --profile robotics-control --out "<RUN_DIR>/radar_news.json"
python scripts/radar_brief.py render --profile robotics-control --input "<BRIEF_DIR>/_data/2026-12-21.json" --update-ledger
```

---

## 自定义期刊 ISSN 与信源

无需手动去各出版社官网翻查 ISSN，直接用内置 `lookup-venue` 从 OpenAlex 查询规范的 `issn_l`：

```bash
python scripts/search_papers.py lookup-venue --query "Genome Biology"
python scripts/search_papers.py lookup-venue --query "IEEE Transactions on Visualization" --limit 5
```

- 将返回结果中的 `issn_l` 填入 `venue_issns` 数组即可（多数计算机顶会如 ICML/NeurIPS 在 OpenAlex 中可能无 `issn_l`，建议配合 `arxiv_categories` 覆盖预印本）。
- 添加 `news_feeds` 时，请如实填写 `tier`（仅 `N1` 一手官方源或 `N2` 权威科学媒体；社区聚合属 `N3`，仅作线索不可直接入稿）与 `category`（`status` / `milestone` / `release` / `event` / `policy`）。若某个外部站点日后变更地址或限流，可将其设为 `"enabled": false` 或移除。
- 完整配置契约与去重/核验规则请见 [`references/weekly-radar.md`](../../references/weekly-radar.md)；如需定时自动运行，请见 [`extras/weekly-radar/README.md`](../weekly-radar/README.md)。

---

## English Quick Note

This folder provides three optional, cross-disciplinary starter configs for Stage 1R Weekly Radar (`ai-ml.json`, `robotics-control.json`, `biomed-life-sciences.json`). Every `venue_issns` entry was verified against OpenAlex `issn_l`, and every enabled RSS/RDF feed and GitHub `releases.atom` repository returned HTTP 200 valid XML at verification time. Copy one file to `<SKILL_DIR>/radar.config.local.json` (gitignored), or merge multiple `profiles` entries into a single multi-profile file and select them with `--profile <id>`. Use `python scripts/search_papers.py lookup-venue --query "<journal>"` to look up `issn_l` values for your own venues, and keep personal local paths out of version control.
