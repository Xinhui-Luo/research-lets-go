# Obsidian 科研双库配置教程（Obsidian Setup Guide）

本教程帮你把 Obsidian 配成 **「AI 论文阅读库」与「我的想法库」严格分离、零第三方插件开箱可用、既能新建也能无缝接进老库** 的科研工作台。

---

## 一、先看懂这套库的设计原则（防踩坑）

1. **双核心目录严格隔离**：
   - **`01_AI_Papers/`（AI 论文阅读库）**：Skill 主写入区，放 AI 协助生成的 3 文件论文包、自动生长的领域地图 MOC 和按需概念卡；
   - **`02_My_Ideas/`（我的想法库）**：纯人类主权区，放你的闪念（`Inbox`）、研究点子（`Sparks`）和待问导师的困惑（`Questions`）。未经你明确指令 AI 不写入，且脚本**永远只新建不覆盖**已有想法文件。
2. **不在库里建 8 层学院文件夹**：
   大学学院分类只留在 Skill 内部透镜与笔记 YAML 的 `school` 字段里（直接用看板筛选），避免跨学科论文不知该放哪层目录的经典混乱。
3. **一篇论文一个小包，全局不撞名**：
   每篇论文整齐放在 `01_AI_Papers/Notes/<YYYY-FirstAuthor-ShortTitle>/` 下，包含：
   - `<Stem>_Brief.md`（1 分钟简介 + 导师定性 + 规范引用）
   - `<Stem>_Notes.md`（0–10 节深度精读 + 顶刊模拟审稿 + 五维立题）
   - `<Stem>_AdvisorQA.md`（导师关键提问 + 连环追问 + 救场攻略）
4. **人机手写保护区（`<!-- USER-NOTES-START -->`）**：
   `_Notes.md`、`_AdvisorQA.md` 和领域 MOC 底部都有 `<!-- USER-NOTES-START -->` 标记。**标记之后你手写的任何想法、心得和复盘，AI 重跑覆盖更新上方正文时都会原样保留**（注意不要删掉这行注释标记）。
5. **零第三方插件开箱可用**：
   全部看板基于 Obsidian 原生 **Bases（`.base`）** 与 **Properties / Callouts / Mermaid**，不需要折腾 Dataview 或一堆社区插件。
6. **关于 `99_Templates/`**：
   仅用于你在 Obsidian 里手动新建空白想法卡/问题卡时套模板，**AI 落盘脚本完全不依赖它**——测试完如果不习惯手动套模板，直接删掉整个 `99_Templates/` 目录不影响任何功能。

---

## 二、标准目录结构一览

```text
<你的 Obsidian Vault>/
├── 00_Dashboard/
│   ├── Welcome_Home.md                 # 双库导航首页
│   ├── Paper_Dashboard.base            # 原生 Bases 三视图论文看板（含 school / reading_priority / reviewer_decision）
│   └── Ideas_Dashboard.base            # 原生 Bases 我的想法与待问问题看板
├── 01_AI_Papers/                       # 【AI 论文阅读库】
│   ├── Domains/                        # 领域地图 MOC（读同领域论文自动增量追加一行）
│   ├── Concepts/                       # 按需沉淀的核心概念词卡
│   └── Notes/
│       └── 2026-Wu-SpaceMind/          # 每篇论文一个小包
│           ├── 2026-Wu-SpaceMind_Brief.md
│           ├── 2026-Wu-SpaceMind_Notes.md
│           └── 2026-Wu-SpaceMind_AdvisorQA.md
├── 02_My_Ideas/                        # 【我的想法库 — 人类主权区】
│   ├── Inbox/                          # 日常闪念速记
│   ├── Sparks/                         # 读论文催生的 Research Idea（反向双链回论文）
│   └── Questions/                      # 待请教导师的学术困惑
└── 99_Templates/                       # 可选：手动建卡片的复用模板（不用可删）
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
    "idea_sparks": "My_Ideas/Sparks",
    "idea_questions": "My_Ideas/Questions",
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
3. **高效使用 `Paper_Dashboard.base` 三视图**：
   - 视图 1 **`All Papers (Brief & Citations)`**：按 `school`（学院）、`domain`（领域）、`reading_priority`（A/B/C，告知研究方向时填入）和 `citekey` 快速找论文与引用；
   - 视图 2 **`Deep Notes & Peer Review)`**：直接一眼扫出每篇的 `reviewer_decision`（如 `Borderline (Major Revision)`），方便做文献筛选；
   - 视图 3 **`Advisor Q&A Prep`**：开组会前直接点进对应论文的 `_AdvisorQA.md` 折叠自测。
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

# 2. 打包写入一篇论文的 3 个文件 + 自动更新领域 MOC（自动保留已有手写保护区）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-bundle \
  --brief-file /tmp/demo_brief.md \
  --notes-file /tmp/demo_notes.md \
  --qa-file /tmp/demo_qa.md \
  --stem 2026-Wu-SpaceMind \
  --domain On-Orbit-Servicing \
  --moc-summary "一句话核心定位"

# 3. 追加一次模拟导师过招复盘到 _AdvisorQA.md 底部保护区
python3 <SKILL_DIR>/scripts/save_to_obsidian.py append-sparring \
  --note 2026-Wu-SpaceMind \
  --persona "🦊 老狐狸·权威挑剔型" \
  --content-file /tmp/recap.md

# 4. 新建一条个人想法或待问问题到 02_My_Ideas/{Sparks,Questions,Inbox}/（绝不覆盖同名文件）
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-idea \
  --kind spark \
  --title "VLM外环+CBF内环双环在轨逼近" \
  --slug VLM-CBF-OOS \
  --domain On-Orbit-Servicing \
  --inspired-by 2026-Wu-SpaceMind_Notes \
  --content-file /tmp/idea.md

# 5. 按需创建或追加一张概念词卡到 01_AI_Papers/Concepts/
python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-concept \
  --name Control-Barrier-Function \
  --domain On-Orbit-Servicing \
  --from-paper 2026-Wu-SpaceMind_Notes \
  --content-file /tmp/concept.md
```

---

## 六、配置与共享时的隐私注意

- `<SKILL_DIR>/obsidian.config.local.json` 记录了你的本机绝对路径，**请勿提交到公开仓库**（仓库已配置 `.gitignore` 忽略它）；
- 分享给同学或开源到 GitHub 时，别人只需复制 `obsidian.config.example.json` 改一行 `vault_path` 就能开箱复现同一套工作台。
