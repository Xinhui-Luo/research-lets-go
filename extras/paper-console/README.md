# 可选进阶扩展：Obsidian 交互式「论文控制台」（DataviewJS）

> **说明**：`research-lets-go` 主线默认保持**零第三方插件开箱即用**（原生 Obsidian Bases 看板 `Paper_Dashboard.base` 即可满足全部日常检索与证据隔离筛选）。本扩展完全可选，**需要自行安装社区插件 Dataview 并开启 JavaScript 查询**；不安装或不使用不会对主流程产生任何影响。

## 核心体验

将 `Paper_Console.md` 放进 Obsidian 工作台的 `00_Dashboard/` 后，即可在居中宽屏工作区内完成「左侧双维文献导航 + 右侧原地多视角精读」，避免反复点击双链跳走、丢失筛选上下文：

1. **双维精细分类 + 扁平目录自适应（`LAYOUT_MODE = "auto"`）**：
   - 自动识别双维结构 `01_AI_Papers/Notes/<研究方向>/<学术论文|待全文|工程文档>/<Stem>/`，顶部 5 Tab 自动切为 **`全部 | 学术论文 | 待全文 | 工程文档 | 领域与概念`**，领域地图卡片副标题严格按证据隔离展示 `学术 X · 待全文 Y · 工程 Z`；
   - 兼容传统扁平结构 `01_AI_Papers/Notes/<Stem>/`（自动或手动设 `LAYOUT_MODE = "flat"` 切为 `全部 | 已精读 | 仅速览 | 含组会 | 领域与概念`）；
   - 兼容仅有 `_Fulltext.md` 的 MinerU 预归档文件夹，并按固定字段优先级（`notes > brief > advisorQa > fulltext > translation` 归集评级/状态/材料类型，`brief > notes > ...` 归集标题/作者/年份/会议/citekey）保证结果与文件扫描顺序无关。
2. **全量动态分面计数（Dynamic Faceted Counts）**：
   - 每次切换**研究方向**（含 `secondary_domains` 副方向）、**契合度**、**年份**、**仅含全文**或输入**关键词 / 搜正文**（跨 5 角色文档检索）时，顶部全部 5 个 Tab 的数字角标实时重算并高亮联动，0 命中 Tab 自动淡化；
   - 右侧状态区同步切换为 `● 当前 X / 共 Y` 筛选范围胶囊与一键 **重置** 按钮。
3. **课题契合度（`reading_priority`）＋ 评分（`rating`）＋ 多维排序**：
   - 支持按 **`契合度`**（`A 级核心 / B 级参考 / C 级了解 / 未评级`）筛选与按 **`默认排序 / 按契合度 / 按评分 / 按年份`** 排序；
   - 左侧三行信息卡片与右侧粘性顶栏同步呈现 **`A/B/C 级`** 契合度徽章与 **`★ 1–5`** 评分徽章（未评分篇目自动省略，不占视觉噪点）。
4. **5 视角 MinerU 全文/译文原地切换 ＋ 仅含全文筛选**：
   - 右侧粘性顶栏固定展示 **`速览 | 精读 | 组会 | 原文 | 译文`** 五个视角位（纯扁平非 MinerU 库自动收敛为三视角位），缺失文件以虚线置灰占位，支持 `Alt+1..5` 一键原地切换；
   - 勾选 **`仅含全文`** 可快速筛出已归档 `_Fulltext.md` 或本地 `.pdf` 的文献（无 MinerU 全文归档时自动回退为本地 PDF 或 `input_scope: "full-text"` 且非待全文）。
5. **居中宽屏视口（`min(1480px, 100%)`）＋ 无重叠 Flex 搜索框 ＋ 明暗双主题**：
   - 仅通过本页 `cssclasses: [rlg-paper-console-wide]` 严格作用域设定 `min(1480px, 100%)` 居中宽幅（兼容 Default / Minimal / Border / AnuPpuccin 等主题，保留舒适左右留白），在**阅读视图**自动隐藏顶部文件名与 YAML 属性区以释放垂直视口，同时保留在源码/实时预览模式正常编辑 YAML；
   - 通过 `ResizeObserver` 动态贴合视口高度，左右双栏等高独立滚动，正文恢复 `var(--font-text-size, 15.5px)` 舒适学术阅读字号；
   - 搜索框采用 Flex 容器封装 + 独立清空 `×` 按钮，彻底避免不同主题下搜索图标与输入文字重叠。
6. **页内双链跳转、历史回退与 Zotero SSOT 联动**：
   - 点击正文或领域地图表格中的双链原地切换并自动出现 **「返回」** 按钮（`Ctrl / Cmd + 点击` 新标签打开）；
   - 自动识别 `zotero_key` / `zotero_uri` / `zotero_pdf_uri` 与本地 PDF，一键直达 PDF / Zotero，点击 `citekey` / `zotero_key` 胶囊直接复制。

---

## 3 步快速启用

1. 在 Obsidian 中打开 **设置 → 第三方插件 → 社区插件市场**，安装并启用 **Dataview**。
2. 进入 **设置 → Dataview**，打开 **`Enable JavaScript Queries`**（允许执行 `dataviewjs` 代码块）。
3. 将本目录中的 [`Paper_Console.md`](./Paper_Console.md) 复制到你的工作台 `00_Dashboard/` 目录下（可按需重命名，如 `论文控制台.md`），在 Obsidian 中打开并切换到**阅读视图（Reading View）**即可使用。

---

## 自定义目录与模式配置

如果你在 `obsidian.config.local.json` 中自定义了目录路径，或希望强制指定布局模式，在源码视图打开 `Paper_Console.md` 修改代码块顶部的配置常量即可：

```js
const NOTES_DIR = "01_AI_Papers/Notes";
const DOMAINS_DIR = "01_AI_Papers/Domains";
const CONCEPTS_DIR = "01_AI_Papers/Concepts";
const EXTRA_KNOW_DIRS = []; // 可选：自定义知识目录，例如 ["01_AI_Papers/Methods"]
const LAYOUT_MODE = "auto"; // "auto" | "dual" | "flat"
```

---

## 快捷键与交互速查

| 快捷键 / 操作 | 作用 |
| :--- | :--- |
| `↑` / `↓` | 切换上一篇 / 下一篇（焦点在控制台内且不在搜索框/下拉框时） |
| `Alt + 1` ～ `5` | 同篇原地切换 `速览` / `精读` / `组会` / `原文` / `译文`（纯扁平库为 `Alt + 1..3`） |
| 搜索框 `Enter` / `Esc` | 立即执行搜索 / 一键清空搜索词 |
| 左键点击正文双链或领域胶囊 | 页内原地跳转关联论文、领域地图或概念词卡（顶栏可点「返回」回退） |
| `Ctrl / Cmd + 点击双链` | 在新标签页打开目标笔记 |
