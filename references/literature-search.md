# 多 Agent 文献检索、术语探针与引文滚雪球指南（Stage 1 · Literature Discovery）

本手册驱动「科研-现在就出发」的 **Stage 1：从模糊方向到精准文献队列**。针对科研新手最痛的**「只知道中文大白话或模糊方向，不知道英文学术真名，一搜要么漏光要么全是无关噪音」**问题，融合开源检索技能（`paper-search-pro` 概念块规划与封闭库检索式导出、`scholar-megasearch` 多源印证、`research-idea-and-battle` 先例排雷）与真实博士课题文献调研范式，采用**四步漏斗**完成零幻觉检索。

---

## 一、先分清用户的 2 种找文献意图（别混成一锅）

| 模式 | 典型提问信号 | 核心检索目标 | 推荐交付 |
| :--- | :--- | :--- | :--- |
| **Mode 1A · 新方向摸底（Topic Onboarding）** | “我想了解 XX 方向”“刚进组让我看 XX，先读哪几篇？” | 理清学术真名与流派划分，找 1–2 篇权威综述 + 主线经典 + 近 2 年新波次 + 局限批评 | 写入 `Domains/<Domain>.md` 待读候选队列 ＋ **🦊 老狐狸 新手 3 步先读路线** |
| **Mode 1B · 模糊点子查重与先例排雷（Prior-Art & Threat Check）** | “我想做 XX 结合 YY，不知道有没有人做过”“帮我看看这个想法能不能立题” | **拆开组合点子逐块查先例**：找 ① 必须对比的强基线、② 拓扑/场景最接近的单篇威胁、③ **已经做过某子模块从而否定你天真创新点的先例**、④ 邻近学科同构类比 | 写入候选队列 ＋ **「现有研究已做到哪 & 哪条天真主张已被否定」先例排雷表** |

---

## 二、解决“方向模糊搜不准”的四步检索漏斗

严禁把用户的中文大白话直译成 8–10 个英文单词一把塞进搜索框（OpenAlex 默认要求词全命中会导致召回归零；arXiv 裸词默认 OR 匹配会混入大量医学/无关论文）。必须按以下 4 步收敛：

### Step 1：探针锚定学术真名（Probe Before Search）
1. **剥离分区与修饰词**：先把“中科院一区 / JCR Q1 / 顶刊 / 高水平 / 最新”从检索词中剥离（它们是筛选条件，绝不能当关键词送进搜索引擎）。
2. **跑首轮探针捞真名**：本地调 `scripts/search_papers.py probe --query "<初步英文短语>"`（ChatGPT 网页端跑 1 次宽泛 Web Search），从返回结果读取真实的 **OpenAlex 标准学科主题（`discovered_topics`）、高频专业关键词（`discovered_keywords`）与候选种子论文**。
   - *例*：用户说“多星一边变轨一边保激光通信”，探针会迅速揭示该问题散落在 `inter-satellite optical link PAT`、`drag-free spacecraft attitude-orbit control`、`coarse-fine pointing FSM feedforward` 与 `FOV connectivity maintenance` 四个不同术语群里。

### Step 2：概念块布尔拆解 ＋ 双路 Agent 正交检索（Concept-Block Fan-Out）
将模糊问题拆成 **2–3 个正交概念块**（严禁超过 3 个 `AND` 块），块内列 2–4 个同义词/缩写用 `|`（`OR`）连接，块间用 `AND` 组合：
- **⚔️ 大将军（主线 / 综述 / 强基线，必出）**：
  - 先跑一轮 `--reviews-only` 锁定综述或教程；再跑近 3 年主流方法与高引代表作。
- **🎭 显眼包（反面批评 / 拆块查重 / 跨界同构，深度调研与 Mode 1B 必出）**：
  - **Mode 1A**：用 `limitations | failure | safety | latency | benchmark` 搜主流方法的硬伤与争议；
  - **Mode 1B（关键！）**：不要只搜“A+B+C”全拼在一起的词（搜不到不代表没人做！），必须**拆开搜 A+B、B+C 以及邻近载体上的同构问题**（例如研究卫星激光保链，主动去搜引力波星座 LISA/天琴呼吸角补偿、无人机毫米波轨迹预测波束），把审稿人一定会拿来怼你的先例提前揪出来。

### Step 3：种子论文双向滚雪球（1-Hop Citation Snowballing）
关键词检索永远会漏掉“换了一套行话但做同一个物理问题”的论文。从 Step 1–2 挑出 **1–3 篇最贴题的种子论文**（DOI 或 arXiv ID），运行 `scripts/search_papers.py snowball --seeds <seed1> <seed2>`：
- **向上溯源（Backward `references`）**：抓出多篇种子共同引用的经典基线与机理先例；
- **向下追新（Forward `cited_by`）**：抓出 2025–2026 刚引用了种子的最新竞争者或改进工作；
- 重点盯 **`seed_overlap >= 2`**（同时关联多篇种子的桥梁文献，往往就是该细分方向真正的必读核心）。

### Step 4：🦸 superhero 铁面去重、语义精筛与检索式交付
1. **四源融合三层去重**：合并 OpenAlex + arXiv + Crossref + Semantic Scholar（`s2` 补充高影响力引用 `influential_citation_count` 与 `tldr`），按 **DOI → arXiv 基础号 → 一作姓氏 + 标题 Jaccard ≥ 0.90** 去重，正式期刊元数据优先覆盖预印本并保留开放 PDF。
2. **人工级语义剔噪（必做！）**：API 返回结果中凡是词面碰巧撞上但领域无关的论文（如搜具身视觉混入医学影像分割），**由 🦸 superhero 在入库前直接剔除**，绝不原样倒给用户。
3. **零容忍假文献铁律**：查无实据（`UNVERIFIABLE`）的灰区论文一律删除，严禁标“待核实”凑数；候选清单仅属 `L2 (abstract)` 或 `L3 (metadata-only)`，**只写“作者声称主张”或“与你想法的关系”，严禁给未读全文打审稿评级**。
4. **封闭库专业检索式兜底（按需附上）**：当课题涉及中文工程期刊（如宇航/自动化学报）或用户需要去学校图书馆查全（WOS / Scopus / IEEE / 知网 CNKI），调用 `search_papers.py export-queries` 生成**可直接复制粘贴进「知网专业检索 / WOS 高级检索」的标准布尔检索式**。

---

## 三、本地执行命令速查（零依赖 Python 标准库）

```bash
# Step 1：模糊主题探针 —— 摸清英文学术真名、OpenAlex 主题与种子论文
python3 scripts/search_papers.py probe \
  --query "satellite maneuver optical inter-satellite link pointing"

# Step 2A（⚔️ 大将军，可并行）：概念块布尔检索主线与综述
python3 scripts/search_papers.py search \
  --blocks "inter-satellite optical link|laser communication|pointing acquisition tracking" \
           "attitude control|orbit maneuver|formation flying" \
  --sources openalex,arxiv,crossref,s2 --from-year 2020 --limit 10 \
  --angle mainstream --out /tmp/scout_main.json

# Step 2B（🎭 显眼包，可并行）：反面局限 / 子模块先例排雷 / 跨界同构
python3 scripts/search_papers.py search \
  --blocks "fine steering mirror|coarse-fine pointing|disturbance feedforward" \
           "thruster firing|micro-vibration|outage" \
  --sources openalex,arxiv,crossref --limit 8 \
  --angle prior-art-check --out /tmp/scout_critic.json

# Step 3：拿 1–3 篇最贴题种子跑双向引文滚雪球（自动计算 seed_overlap）
python3 scripts/search_papers.py snowball \
  --seeds 10.1016/j.conengprac.2026.107055 2604.14399 \
  --direction both --limit 10 --out /tmp/scout_snowball.json

# Step 4：🦸 superhero 合并去重排序 -> 语义精选后写入领域待读队列（选项 A）
python3 scripts/search_papers.py dedup \
  /tmp/scout_main.json /tmp/scout_critic.json /tmp/scout_snowball.json \
  --sort balanced --limit 15 --out /tmp/scout_merged.json

python3 scripts/save_to_obsidian.py save-candidates \
  --domain Optical-Formation-Control \
  --school automation-control \
  --input-json /tmp/scout_curated.json

# （可选）一键生成可直接粘贴进 WOS / Scopus / IEEE / 知网专业检索 的检索式
python3 scripts/search_papers.py export-queries \
  --blocks "inter-satellite optical|laser link" "attitude maneuver|disturbance rejection" \
  --zh-blocks "星间激光|星间光通信|捕跟指向" "姿轨控|推力器干扰|编队维持" \
  --from-year 2020
```

> **ChatGPT 网页端对等流程**：无本地脚本但有 Web Search 时，严格按同样 4 步串行执行：① 首轮宽搜抓标准英文术语与高引种子 → ② 按概念块分主线（⚔️）与反例/先例拆块（🎭）检索 → ③ 搜核心种子的施引/被引文献做 1-hop 滚雪球 → ④ 🦸 核实真实 DOI/arXiv 踢掉灰区，输出领域候选队列表格行与 WOS/知网专业检索式。

---

## 四、交付给用户的输出结构

1. **术语锚定与领域格局定性（🦊 老狐狸，2–4 句）**：先告诉用户“你说的模糊方向在英文学界其实叫 `X / Y / Z`，目前主要分哪两派”；若是 **Mode 1B 查重**，直接点明“哪一层子问题已经有大量先例不能当创新点，真正的空白可能在哪”。
2. **核验候选文献清单（精选 6–12 篇，去噪后按阅读价值排）**：
   `| 顺位 | 年份 | 文献（带核验链接） | DOI / arXiv | 定位标签 | 证据级 | 核心内容 / 与你方向的关系（基于摘要） |`
   - Mode 1A 定位标签：`奠基综述` / `主流强基线` / `前沿新波` / `局限批评` / `雪球共引`；
   - Mode 1B 定位标签：`最接近威胁` / `否定某天真主张` / `必须对比工程基线` / `跨界同构先例`。
3. **新手 3 步先读路线 ＋ 可选 WOS/知网检索式**：指明最先下全文精读哪 2–3 篇（以及为什么），需要补查中文核心或闭源库时附上一段粘贴即用的专业检索式，并提示如何一键进入 Stage 2 速览/精读。
