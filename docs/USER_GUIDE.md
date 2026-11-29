# 科研-现在就出发（Research, Let's Go!）· 完整使用指南

面向科研入门同学的**导师级多角色论文精读、审稿审核与组会实战 Skill**。本指南带你从安装到日常使用，把 **「3 份互链文档 + 8 人科研出发团 + 导师心法 + Obsidian 双库」** 真正跑顺。

> 如果你还没配置好 Obsidian 库，建议先看配套的 [Obsidian 库配置教程](./OBSIDIAN_SETUP.md)。

---

## 一、5 分钟上手全景

整个工作流分成**固定两段**：

1. **Phase 1（丢一篇论文 → 一次出齐 3 份结构化 `.md`）**：
   - 自动匹配大学学院透镜（共 8 个学院，不含医学；跨学科自动叠加辅透镜）；
   - 生成并落盘 3 份互链文档到 `01_AI_Papers/Notes/<论文简称>/`，并自动往领域地图 `01_AI_Papers/Domains/<领域名>.md` 追加一行。
2. **Phase 2（后续每次提问 → 按意图只派 2–3 位最对口的角色）**：
   - 问公式/图表/数据真假、挑审稿硬伤、开一对一**模拟导师过招**、或者拿新点子做 **F1–F10 止损体检**并存进 `02_My_Ideas/`，绝不 8 人齐刷刷刷屏。

---

## 二、多平台安装教程（一套真源，四端同步）

所有文件真源都在你克隆下来的仓库根目录（下文统一用 `<SKILL_DIR>` 表示，例如 `./research-lets-go`）。改一处规范或学院透镜，本地三端自动生效，ChatGPT 端跑一条脚本同步。

### 1. Antigravity（反重力）/ Claude Code（CC）/ OpenAI Codex CLI（一键软链）

本地终端直接运行：

```bash
# 一次性全局安装到 Antigravity + Claude Code + Codex CLI（推荐）
bash <SKILL_DIR>/scripts/install.sh --target all --scope global
```

如果只想装到单个平台，把 `--target` 换成对应名字即可：

```bash
# 只装到 Antigravity（软链到 ~/.agents/skills 和 ~/.gemini/config/skills）
bash <SKILL_DIR>/scripts/install.sh --target antigravity --scope global

# 只装到 Claude Code（软链到 ~/.claude/skills）
bash <SKILL_DIR>/scripts/install.sh --target claude-code --scope global

# 只装到 Codex CLI（软链到 ~/.codex/skills 和 ~/.agents/skills）
bash <SKILL_DIR>/scripts/install.sh --target codex --scope global
```

只想在**单个项目仓库**里生效，改用 `--scope project --project-dir /你的项目路径`。

- **Claude Code 可选权限放行**（减少每次写 Obsidian 反复弹窗确认）：在 `~/.claude/settings.json` 的 `permissions.allow` 中加入：
  ```json
  "Bash(python3 <SKILL_DIR>/scripts/save_to_obsidian.py*)",
  "Bash(python3 <SKILL_DIR>/scripts/init_obsidian_vault.py*)"
  ```

### 2. ChatGPT 网页端（Custom GPT / Projects）

网页端不能直接读本机文件夹，使用自动打包脚本生成上传包：

```bash
python3 <SKILL_DIR>/scripts/build_chatgpt_pack.py
```

随后按 3 步配置：
1. 在 ChatGPT 新建 **Custom GPT**（建议命名：`科研-现在就出发 · Research, Let's Go!`）或新建 **Project**；
2. 打开 `<SKILL_DIR>/adapters/gpt/chatgpt-dist/CUSTOM_GPT_INSTRUCTIONS.md`，全文粘贴到 **Instructions**（脚本已自动控制字数在 8000 字符以内）；
3. 打开 `<SKILL_DIR>/adapters/gpt/chatgpt-dist/knowledge/`，将里面**全部 15 个 `.md` 文件**全选上传到 **Knowledge / Files**；
4. 勾选 **Code Interpreter**（可选，开启后可直接打包下载 3 个 `.md` 文件，拖进 Obsidian 的 `01_AI_Papers/Notes/<Stem>/` 即可）。

---

## 三、日常高频口令速查表（直接复制就能用）

### 场景 1：精读一篇新论文（Phase 1）

这里有一个很重要的规则——**精读适配评级（A / B / C 三级）只在你明确说出自己研究领域时触发**：

- **不带个人研究领域**（只想客观了解论文，不做主观推荐评级）：
  > 用 research-lets-go 精读这篇论文：`/path/to/paper.pdf`（或直接拖 PDF / 贴 arXiv 链接），存进我的 Obsidian 库。
  *效果*：`_Brief.md` 里保留客观 1 分钟速览 ＋ 🦊 老狐狸一句导师定性，**不输出 A/B/C 评级**，YAML `reading_priority` 留空。

- **带上自己的研究领域**（想让它直接判断适不适合你精读并打 A/B/C 级）：
  > 我的研究方向是【星载轻量化具身控制 / 雷达阵列抗干扰 / 绿色供应链博弈……】。用 research-lets-go 精读这篇论文：`/path/to/paper.pdf`，在 Brief 里告诉我适不适合精读并给 A/B/C 评级，存进我的 Obsidian 库。
  *效果*：`_Brief.md` 末尾自动追加针对你方向的精读适配说明与纯 **A / B / C** 三级评级，并同步写入 YAML `reading_priority` 和 Obsidian 看板。

### 场景 2：看论文卡壳、公式/数据没看懂（🦸 superhero ＋ 🐰 纯良小白兔 ＋ 🦊 小狐狸）

> 第 4.3 节那个 Eq.(2) 我没看懂，里面几个符号到底对应什么物理量？
> Table 5 和 Table 7 这两组数字看着怪怪的，帮我核一下有没有水分。

### 场景 3：想看审稿硬伤或练 Rebuttal（👨‍🍳 掌勺大厨 ＋ 🦸 superhero）

> 如果这篇投 IEEE TRO / NeurIPS，最可能因为哪两条 `CRITICAL` 直接被拒？
> 假如我是作者，第 6.3 节第 2 条 Rebuttal 必答题该怎么补实验才能翻盘？

### 场景 4：开启一对一「模拟导师过招」（🦊 老狐狸 / 👨‍🍳 掌勺大厨 ＋ 🐋 鲸鱼 ＋ 🦊 小狐狸）

直接发送：
> 模拟导师

或者显式指定 **4 种真实导师心态档位**之一：
- `模拟导师，用老狐狸权威挑剔型`（默认，短句直切漏洞，最练抗压）
- `模拟导师，让掌勺大厨用精准建设型带我练`（新手热身推荐，批评具体且给改法）
- `模拟导师，切温和质疑型`（表面客气提问，专测你能不能自信锚定原文不慌乱道歉）
- `模拟导师，切严厉否定型压力测试`（高阶抗压，逼你用硬证据和受控让步稳住阵脚）

**过招纪律**：每次只出 **1 题** → 你用自己的大白话试答 → 主考官点评 + 🐋 鲸鱼指出踩坑雷句（专抓空洞“未来工作”和防御性顶嘴）+ 🦊 小狐狸拆潜台词并改写成 3 句能直接带进组会说的口语。练完 3–5 轮喊「结束复盘」，可一键追加复盘记录到 `<Stem>_AdvisorQA.md` 底部保护区。

### 场景 5：评估自己的新点子 & 记入想法库（🎭 显眼包 ＋ 🦊 老狐狸 / 🐰 纯良小白兔）

- **先让导师团给新 Idea 做体检（五维轴 + 四问范式探针 + F1–F10 致命硬伤早筛）**：
  > 顺着这篇论文，我有个想法：把大模型改成只管外环搜索和曝光，内环接 CBF 做防碰撞。帮我看看这题能不能做、最大的坑在哪？
- **确认值得留存后，写入你的想法库（AI 绝不未经允许乱写 `02_My_Ideas/`）**：
  > 把刚才那个双环控制点子记入想法库 Sparks，关联这篇 SpaceMind。
- **把暂时没想通的疑问留给下次见导师问**：
  > 把“实机到底有没有用双目深度”这个困惑记入想法库 Questions，带上我的初步猜测。
- **按需沉淀跨论文概念卡**（只在你点名时才建，避免垃圾卡片）：
  > 帮我把「控制障碍函数 CBF」建一张概念卡存进 Concepts。

### 场景 6：随时点名某位出发团角色

| 角色代号 | 什么时候最适合直接点名 |
| :--- | :--- |
| **🦊 老狐狸** | 想听一句剥掉包装的导师大实话、被考组会难题、给新点子泼冷水跑 F1–F10 止损 |
| **👨‍🍳 掌勺大厨** | 按本学院顶刊标准分 `CRITICAL/MAJOR/MINOR` 抓大放小、出修改单与 Rebuttal 必答题 |
| **🦸 superhero** | 情绪极其稳定、非常 real；读公式/核表格/查归因发懵时找他逐条核对 |
| **⚔️ 大将军** | 快速出 1 分钟简介、理清领域脉络、补读文献清单和规范引用格式 |
| **🦊 小狐狸** | 把难词压成考场口诀、拆穿导师提问潜台词、把结巴回答改写成 3 句组会口语 |
| **🎭 显眼包** | 打破顶刊权威滤镜、用五维改进轴（Higher/Faster/Stronger/Cheaper/Broader）唱反调找立题 |
| **🐋 鲸鱼** | 检查自己准备的组会稿里有没有“等以后算力上来就行”这类一说就翻车的雷句 |
| **🐰 纯良小白兔** | 完全零基础跨方向，让团队把每个缩写、单位和图表坐标从头讲明白 |

---

## 四、3 份产出文档怎么配合读最高效？

每篇论文都打包在 `01_AI_Papers/Notes/<YYYY-FirstAuthor-ShortTitle>/` 下：

- **平时精读动线（30–45 分钟）**：
  1. 先看 **`_Brief.md`**（1 分钟）：吃透四段速览和 🦊 老狐狸的一眼定性；
  2. 再看 **`_Notes.md`**（20 分钟）：重点盯第 0 节定性、第 4.1 节 A1–An 假设、第 5.5 节三联归因表、第 6.1 节 `CRITICAL/MAJOR` 清单和第 9 节导师最终交代；写开题或 Related Work 时直接看第 8 节「能当什么引 / 不能当什么引」；
  3. 有灵感就在 `_Notes.md` 底部手写区记两笔，或发口令存进 `02_My_Ideas/Sparks/`。
- **组会前 15 分钟急救动线**：
  1. 扫一遍 `_Brief.md` 记住关键数字和出处；
  2. 直接打开 **`_AdvisorQA.md`**，**先别点开折叠框**，把 7 道题自己默答一遍再点开核对潜台词和 🐋 鲸鱼排雷；
  3. 重点背熟「2 条连环追问链」和「卡壳保命三连招」，上台心里就稳了。

---

## 五、如何扩展新的大学学院透镜？

当前内置 **8 个大学学院**（计算机与 AI、电子信息与通信、自动化与控制、机械与能源、材料与化工、数学与物理、经济与管理、跨学科兜底），以后想增补任意新学院（例如土木建筑、法学院、航空航天细分方向）只需 3 步，**完全不用改核心 `SKILL.md`**：

1. 复制 `<SKILL_DIR>/references/disciplines/_TEMPLATE.md` 为 `<school-slug>.md`（纯英文文件名，填齐 5 个板块：评判标准、图表导读、Toy Example、顶刊审稿雷达、导师专属提问）；
2. 在 `<SKILL_DIR>/references/disciplines/_INDEX.md` 路由表里追加一行；
3. 若同时用 ChatGPT 网页端，重跑一次 `python3 <SKILL_DIR>/scripts/build_chatgpt_pack.py` 并重新上传 `knowledge/` 即可同步。

---

## 六、常见问题排障（FAQ）

1. **为什么生成的 `_Brief.md` 里没有 A / B / C 评级？**
   这是刻意设计的护栏：只有你在提问时明确说了自己的研究领域（例如“我的方向是 XX”），才会触发适配判断与 A/B/C 评级；没说就保持客观中立，绝不乱猜你的课题方向。
2. **如果 PDF 是扫描图片版，或者图表特别复杂怎么办？**
   🦸 superhero 会在 `_Notes.md` 第 1 节 `Reading Confidence` 里如实标明哪些属于 L1（文本直读）、哪些属于 L2（未做像素读数），并在第 10 节列出需要你亲眼回看 PDF 原页的 Checkbox，绝不替你编数字。
3. **重复跑同一篇论文，会不会把我之前在笔记底下写的心得和模拟复盘覆盖掉？**
   不会。只要通过 `save_to_obsidian.py save-bundle` 落盘，脚本会自动保留 `_Notes.md` 和 `_AdvisorQA.md` 中 `<!-- USER-NOTES-START -->` 之后的全部手写内容。
4. **科研诚信怎么把握？**
   出发团负责帮你拆框架、反算表格、挑硬伤和练组会表达；但**真正要写进你论文里的每一个实验数字、每一条引用和最终立题判断，必须亲自回原文和原表核对一眼**。
