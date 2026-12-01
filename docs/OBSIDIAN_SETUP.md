# Obsidian 科研双库配置教程（Obsidian Setup Guide）

本教程帮你把 Obsidian 配成 **「AI 论文阅读库」与「我的想法库」严格分离、零第三方插件开箱可用、既能新建也能无缝接进老库** 的科研工作台。

---

## 一、先看懂这套「一区冲刺工作台」的设计原则（防踩坑）

1. **一中枢 · 三核心库清晰闭环（别人做了什么 · 我可以做什么 · 我推进了什么）**：
   - **`00_Dashboard/`（总控中枢）**：存放全景导航与新手手册 `Welcome_Home.md`、课题记忆卡 `Research_Memory.md`（记录你的主研究问题、硬件/算力硬约束与已排除的死胡同，AI 每次找文献、自动打 A/B/C 评级、写日结前先对齐它）以及三张原生 Bases 看板；
   - **`01_AI_Papers/`（核心库 1 · AI 论文阅读库）**：附带 `README_论文阅读库指南.md`，放按需生成的论文文档、领域地图 MOC（含待读候选队列）和按需概念卡；
   - **`02_My_Ideas/`（核心库 2 · 我的想法库 — 人类主权区）**：附带 `README_我的想法库指南.md`，放零负担闪念（`Inbox`）、带先例排雷与 `E0` 量级判定的立题卡（`Sparks`）和待问导师的问题（`Questions`），未经你确认 AI 不改删；
   - **`03_Daily_Logs/`（核心库 3 · 每日推进与周复盘）**：附带 `README_每日工作与周复盘指南.md`，不写空白日历流水账，每次跟 AI 推进完工作后直接归档为 `YYYY-MM-DD 主题.md`，周末一键汇总生成 `YYYY-Wxx 周复盘与周报草稿.md` 并存入库内（AI 同步在聊天窗口向你报备）。
2. **按研究领域知识地图聚合文献**：
   不拆繁琐的多层静态分类目录，统一通过 `01_AI_Papers/Domains/<Domain>.md` 领域地图与 YAML `domain` 字段在看板筛选，避免跨学科论文不知该放哪层目录的混乱。
3. **论文身份隔离（DOI / arXiv ID 防覆盖与防串手写笔记）**：
   每篇论文整齐放在 `01_AI_Papers/Notes/<YYYY-FirstAuthor-ShortTitle>/` 下，并在 YAML 中写入 `doi`、`arxiv_id` 与 `input_scope`。
   - **同一篇论文重跑**（相同 DOI、相同 arXiv 基础号忽略 `v1/v2`，或相同规范化标题）：安全原地更新，自动保留 `<!-- USER-NOTES-START -->` 之后的手写内容；
   - **不同论文同名撞车**（相同 `<Stem>` 但 DOI / arXiv ID / 标题不同）：脚本自动追加 `-arxiv-<ID>` 或 `-doi-<hash>` 后缀并同步重写文内互链，**绝不覆盖原正文，绝不串用原论文的手写笔记**；
   - **写前严格 YAML ＋ 跨模型文风与结构门禁**：脚本落盘前自动校验 YAML 语法/类型、「仅摘要暂缓审稿」规则，并执行确定性 **Style & Slot-Contract Linter**（拦截公关套话、口水俚语、标题装饰图标以及缩水漏表的残缺笔记；人类 `<!-- USER-NOTES-START -->` 手写保护区不受限制，极端引用场景可加 `--no-style-lint` 豁免），**不合法直接报错打回让模型原地修正，零脏文件写入**。
4. **领域 MOC 双表联动（Stage 1 候选队列 ＋ Stage 2 已读演进表）**：
   - Stage 1 找文献调用 `save-candidates` 只把核验通过的文献追加到 `01_AI_Papers/Domains/<Domain>.md` 的「待读候选文献队列」（`<!-- CANDIDATE-TABLE-END -->` 上方），**绝不在 `Notes/` 建未读空壳文件**；
   - Stage 2 平时可先用 `save-doc` 只落盘 `_Brief.md`（领域页「核心论文演进表」只挂 `简介`），后续决定深读或准备组会再补写 `_Notes.md` / `_AdvisorQA.md`，脚本会自动把同一篇论文的 MOC 行原地升级挂齐入口；
   - Stage 4 跨论文找 Gap 时用 `list-domain` 一键盘点该领域所有已读笔记路径。
5. **零第三方插件开箱可用**：
   全部看板基于 Obsidian 原生 **Bases（`.base`）** 与 **Properties / Callouts / Mermaid**，不需要折腾 Dataview 或一堆社区插件。
6. **关于 `99_Templates/`**：
   仅用于你在 Obsidian 里手动新建空白想法卡/问题卡时套模板，**AI 落盘脚本完全不依赖它**——测试完如果不习惯手动套模板，直接删掉整个 `99_Templates/` 目录不影响任何功能。

---

## 二、标准目录结构一览

```text
<你的 Obsidian Vault>/
├── 00_Dashboard/                       # 【总控中枢】
│   ├── Welcome_Home.md                 # 一区冲刺工作台首页（含 Skill 玩法、8 人分工与口令速查）
│   ├── Research_Memory.md              # 我的课题主线、硬约束与已排除死胡同（永远不被 --force 覆盖）
│   ├── Paper_Dashboard.base            # 原生 Bases 四视图论文与概念词典看板（含 domain / reading_priority / reviewer_decision）
│   ├── Ideas_Dashboard.base            # 原生 Bases 我的想法与待问问题看板
│   └── WorkLog_Dashboard.base          # 原生 Bases 每日科研推进与周复盘看板
├── 01_AI_Papers/                       # 【核心库 1：别人做了什么】
│   ├── README_论文阅读库指南.md          # 本库结构、防覆盖规则与阅读/模板说明
│   ├── Domains/                        # 领域地图 MOC（已读核心演进表 ＋ Stage 1 待读候选文献队列）
│   ├── Concepts/                       # 按需沉淀的核心概念词卡
│   └── Notes/
│       └── 2026-Wu-SpaceMind/          # 每篇论文一个小包
│           ├── 2026-Wu-SpaceMind_Brief.md
│           ├── 2026-Wu-SpaceMind_Notes.md
│           └── 2026-Wu-SpaceMind_AdvisorQA.md
├── 02_My_Ideas/                        # 【核心库 2：我可以做什么（人类主权区）】
│   ├── README_我的想法库指南.md          # 两档演进用法与模板指引
│   ├── Inbox/                          # 一句话零负担闪念速记
│   ├── Sparks/                         # 带先例排雷与 E0 量级判定的立题卡（双链回论文）
│   └── Questions/                      # 待请教导师的学术困惑
├── 03_Daily_Logs/                      # 【核心库 3：我推进了什么】
│   ├── README_每日工作与周复盘指南.md    # 对话即归档三问法、状态动词与周复盘说明
│   ├── 2026-12-01 多终端耦合建模.md     # 对话即归档日结（按具体推进事项命名）
│   └── 2026-W49 周复盘与周报草稿.md    # 周末复盘汇总（入库后必在对话框通知）
└── 99_Templates/                       # 【手动模板工具箱】
    └── README_模板使用指南.md            # 4 份原生模板用途与 30 秒绑定步骤
```

---

## 三、配置步骤（二选一：新库起步 vs 接入已有老库）

下文用 `<SKILL_DIR>` 指代你克隆下来的 `research-lets-go` 仓库根目录（命令也可直接在仓库根目录里用 `./scripts/...` 运行）。

### 方案 A：从零新建一个清爽科研库（推荐新手或先测试）

1. **在 Obsidian 中创建新库**：打开 Obsidian → 点击左下角仓库切换 → **Create new vault**，选好目录（例如 `/path/to/ResearchVault`）。
2. **绑定 Vault 路径到 Skill**：复制示例配置为本地配置（该文件已在 `.gitignore` 中，不会提交到 Git 泄露你的本机路径）：
   ```bash
   cp <SKILL_DIR>/obsidian.config.example.json <SKILL_DIR>/obsidian.config.local.json
   ```
   编辑 `<SKILL_DIR>/obsidian.config.local.json`，把 `vault_path` 改成你刚建的绝对路径：
   ```json
   {
     "vault_path": "/path/to/ResearchVault",
     "folders": {
       "dashboard": "00_Dashboard",
       "ai_notes": "01_AI_Papers/Notes",
       "ai_domains": "01_AI_Papers/Domains",
       "ai_concepts": "01_AI_Papers/Concepts",
       "idea_inbox": "02_My_Ideas/Inbox",
       "idea_sparks": "02_My_Ideas/Sparks",
       "idea_questions": "02_My_Ideas/Questions",
       "daily_logs": "03_Daily_Logs",
       "templates": "99_Templates"
     }
   }
   ```
3. **一键初始化目录与原生看板**：
   ```bash
   python3 <SKILL_DIR>/scripts/init_obsidian_vault.py
   ```
4. 回到 Obsidian，打开 `00_Dashboard/Welcome_Home.md` 和 `00_Dashboard/Paper_Dashboard.base`，即可看到三视图论文看板与想法看板。

---

### 方案 B：无缝接入你已经用了一段时间的“老库”（含从测试库切回主力库）

你**完全不需要推倒整理老库**，有两种安全接法：

#### 接法 1：老库原本偏乱，想直接划一块独立“科研净土”
只需改 `obsidian.config.local.json` 里的 `vault_path` 指向你的主力库，并把 `folders` 全部挂到你喜欢的子路径下（例如放进 `Papers/` 或 PARA 的 `30_Resources/Research/`）：

```json
{
  "vault_path": "/path/to/YourMainVault",
  "folders": {
    "dashboard": "Papers/00_Dashboard",
    "ai_notes": "Papers/AI_Reading/Notes",
    "ai_domains": "Papers/AI_Reading/Domains",
    "ai_concepts": "Papers/AI_Reading/Concepts",
    "idea_inbox": "My_Ideas/Inbox",
    "idea_sparks": "Papers/Idea_研究想法灵感库",
    "idea_questions": "My_Ideas/Questions",
    "daily_logs": "每日工作总结",
    "templates": "Papers/99_Templates"
  }
}
```

改完后运行一次初始化脚本（默认安全模式，**绝不覆盖你老库里任何已有文件**）：

```bash
python3 <SKILL_DIR>/scripts/init_obsidian_vault.py
```

脚本会自动按你自定义的 `folders` 路径生成匹配的 `.base` 看板过滤器，老库原有目录纹丝不动。

#### 接法 2：从临时测试库切换到正式主力库
1. 修改 `<SKILL_DIR>/obsidian.config.local.json` 中的 `vault_path`（以及可选的 `folders`）；
2. 运行 `python3 <SKILL_DIR>/scripts/init_obsidian_vault.py` 在主力库建好目录和看板；
3. 如果想把测试库里已经跑好的论文包（如 `2026-Wu-SpaceMind/`）带过去，直接把整个论文子文件夹复制到主力库对应的 `ai_notes` 目录，再把对应的领域页复制到 `ai_domains` 即可。

> **多库临时切换技巧**：如果偶尔想把某篇论文写进另一个临时库，不用改配置文件，直接在命令行传 `--vault /其他库路径` 或设环境变量 `RESEARCH_LETS_GO_VAULT=/其他库路径`（优先级：`--vault` > 环境变量 > `obsidian.config.local.json`）。

---

## 四、Obsidian 软件内推荐的 5 项设置（零插件）

打开 Obsidian → **设置（Settings）**：

1. **确认核心插件已开启（Core plugins）**：
   - 打开 **Bases（数据库）**（用于渲染 `Paper_Dashboard.base` 和 `Ideas_Dashboard.base`，请确保 Obsidian 已更新至支持原生 Bases 的版本）；
   - 打开 **Properties view（属性视图）**、**Backlinks（反向链接）**、**Graph view（关系图谱）**。
2. **链接格式设置（Files & Links）**：
   - `New link format` 选 **Shortest path when possible**；
   - `Use [[Wikilinks]]` 保持开启。这样跨文件夹引用 `[[2026-Wu-SpaceMind_Brief]]` 和领域页 `[[On-Orbit-Servicing]]` 都会秒跳转。
3. **高效使用 `Paper_Dashboard.base` 四视图**：
   - 视图 1 **`All Papers (Brief & Citations)`**：按 `domain`（领域）、`reading_priority`（A/B/C，告知研究方向或激活记忆卡时填入）和 `citekey` 快速检索论文与引用；
   - 视图 2 **`Deep Notes & Peer Review`**：直接按 `reviewer_decision`（如 `Borderline (Major Revision)`）筛选精读笔记；
   - 视图 3 **`Advisor Q&A Prep`**：开组会前直接点进对应论文的 `_AdvisorQA.md` 折叠自测；
   - 视图 4 **`Concept Hover-Dictionary`**：集中浏览跨专业悬停概念词卡及其关联论文（`seen_in`）。
4. **给关系图谱（Graph View）加 3 条极简配色分组**：
   打开 Graph View → Groups → 新增 3 组：
   - `path:01_AI_Papers/Domains` → 蓝色（领域枢纽）
   - `path:01_AI_Papers/Notes` → 灰色/青色（AI 精读论文）
   - `path:02_My_Ideas` → 橙色/金色（你的原创点子与待问问题）
   读满 10 篇后，一眼就能看出哪些论文正在催生你自己的研究点子。
5. **PDF 存放与 Zotero 联动建议（进阶）**：
   - **不要把大量 PDF 直接塞进 Obsidian Vault**，避免 iCloud/Git 同步卡顿膨胀；
   - PDF 继续留在 Zotero 或本机独立文献文件夹，Obsidian 笔记里只保存 `source` 链接和与 Better BibTeX 对齐的 `citekey`，保持笔记库永远轻快。

---

## 五、落盘脚本手动命令速查（供调试或二次自动化）

平时这些命令由 Antigravity / Claude Code / Codex 自动调用；需要手动测试或批量整理时也可直接执行：

```bash
# 1. 初始化或刷新看板（加 --force 会覆盖 00_Dashboard 和 99_Templates，但不动你的论文和想法）
python3 <SKILL_DIR>/scripts/init_obsidian_vault.py
python3 <SKILL_DIR>/scripts/init_obsidian_vault.py --force

# 2. 写前纯校验某篇笔记的 YAML 语法与类型（不落盘）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py validate \
  --file /tmp/demo_brief.md --role brief

# 3. 按需保存单篇文档（速览 / 精读 / 组会准备），自动按 DOI / arXiv ID 区分同名论文
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-doc \
  --role brief --file /tmp/demo_brief.md \
  --stem 2026-Wu-SpaceMind --arxiv-id 2604.14399 \
  --domain On-Orbit-Servicing --moc-summary "一句话核心定位"

# 4. 完整三件套原子落盘（3 个文件全部通过 YAML 校验才写入，自动保护同论文手写区）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-bundle \
  --brief-file /tmp/demo_brief.md \
  --notes-file /tmp/demo_notes.md \
  --qa-file /tmp/demo_qa.md \
  --stem 2026-Wu-SpaceMind \
  --arxiv-id 2604.14399 \
  --domain On-Orbit-Servicing \
  --moc-summary "一句话核心定位"

# 5. 追加一次模拟导师过招复盘到 _AdvisorQA.md 底部保护区
python3 <SKILL_DIR>/scripts/save_to_obsidian.py append-sparring \
  --note 2026-Wu-SpaceMind \
  --persona "🦊 老狐狸·权威挑剔型" \
  --content-file /tmp/recap.md

# 6. 新建一条个人想法或待问问题到 02_My_Ideas/{Sparks,Questions,Inbox}/（绝不覆盖同名文件）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-idea \
  --kind spark \
  --title "VLM外环+CBF内环双环在轨逼近" \
  --slug VLM-CBF-OOS \
  --domain On-Orbit-Servicing \
  --inspired-by 2026-Wu-SpaceMind_Notes \
  --content-file /tmp/idea.md

# 7. 创建或增量关联一张跨专业悬停概念词卡（带 Obsidian aliases 与本科老本行标记，幂等防重复）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-concept \
  --slug Control-Barrier-Function \
  --name "控制障碍函数 (Control Barrier Function, CBF)" \
  --aliases "CBF" "控制障碍函数" \
  --prior-background "纯软件工程与计算机系统" \
  --domain On-Orbit-Servicing \
  --from-paper 2026-Wu-SpaceMind_Notes \
  --content-file /tmp/concept.md

# 8. Stage 1：四步检索漏斗（术语探针 -> 概念块检索 -> 种子双向滚雪球 -> 合并写入待读队列 -> 导出知网/WOS检索式）
python3 <SKILL_DIR>/scripts/search_papers.py probe \
  --query "satellite maneuver optical link pointing"

python3 <SKILL_DIR>/scripts/search_papers.py search \
  --blocks "on-orbit servicing|spacecraft proximity" "vision-language|embodied agent" \
  --sources openalex,arxiv,crossref,s2 --from-year 2023 --limit 10 \
  --angle "主线检索" --out /tmp/mainstream.json

python3 <SKILL_DIR>/scripts/search_papers.py snowball \
  --seeds 10.1016/j.actaastro.2026.09.004 2604.14399 \
  --direction both --limit 10 --out /tmp/snowball.json

python3 <SKILL_DIR>/scripts/search_papers.py verify --arxiv-id 2604.14399

python3 <SKILL_DIR>/scripts/search_papers.py dedup \
  /tmp/mainstream.json /tmp/snowball.json --sort balanced --out /tmp/merged.json

python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-candidates \
  --domain On-Orbit-Servicing \
  --input-json /tmp/merged.json

python3 <SKILL_DIR>/scripts/search_papers.py export-queries \
  --blocks "on-orbit servicing|spacecraft proximity" "vision-language|embodied agent" \
  --zh-blocks "在轨服务|空间机器人" "视觉语言|具身智能" --from-year 2022

# 9. Stage 4：一键盘点同一领域已读论文（供跨论文横向对比与找 Gap）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py list-domain \
  --domain On-Orbit-Servicing

# 10. 日常科研管家：课题记忆卡、每日工作总结（YYYY-MM-DD 主题.md）、周末复盘与只读库体检
python3 <SKILL_DIR>/scripts/save_to_obsidian.py memory --action show
python3 <SKILL_DIR>/scripts/save_to_obsidian.py memory --action update \
  --prior-background "机械工程与经典自动控制" --content-file /tmp/my_memory.md

python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-daily \
  --theme "光压仿真未标定对照与敏感性进展" --date 2026-12-01 \
  --domain On-Orbit-Servicing --related-papers 2026-Wu-SpaceMind_Notes \
  --content-file /tmp/daily.md

python3 <SKILL_DIR>/scripts/save_to_obsidian.py vault-status --days 7

python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-weekly \
  --title "周复盘与周报草稿" --content-file /tmp/weekly.md
```

---

## 六、配置与共享时的隐私注意

- `<SKILL_DIR>/obsidian.config.local.json` 记录了你的本机绝对路径，**请勿提交到公开仓库**（仓库已配置 `.gitignore` 忽略它）；
- 分享给同学或开源到 GitHub 时，别人只需复制 `obsidian.config.example.json` 改一行 `vault_path` 就能开箱复现同一套工作台。
