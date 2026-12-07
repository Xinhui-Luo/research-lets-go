# 可选进阶扩展：Obsidian 交互式「论文控制台」（DataviewJS）

> **说明**：`research-lets-go` 主线默认保持**零第三方插件开箱即用**（原生 Obsidian Bases 看板 `Paper_Dashboard.base` 即可满足日常筛选）。本扩展完全可选，**需要自行安装社区插件 Dataview 并开启 JavaScript 查询**；不安装或不使用不会对主流程产生任何影响。

## 核心体验

将 `Paper_Console.md` 放进 Obsidian 工作台的 `00_Dashboard/` 后，即可在一个宽屏页面内完成「左侧文献导航 + 右侧原地阅读」，避免反复点击双链跳走、丢失当前列表位置：

1. **自动适配主仓扁平 `Notes/<Stem>/` 结构**：自动将同一篇论文文件夹下的 `<Stem>_Brief.md`、`<Stem>_Notes.md`、`<Stem>_AdvisorQA.md` 聚合成左侧单条卡片。
2. **单篇内原地切换三视角 Tab**：右侧双层粘性顶栏固定展示 **`速览` | `精读` | `组会`** 三个视角位，缺失文件以虚线置灰占位（一眼看清该篇还缺哪些笔记），支持 `Alt+1/2/3` 一键原地切换。
3. **目录树 + 筛选平铺双模式**：
   - 全览态默认按 **研究方向（`domain`）** 折叠成树；
   - 切换状态分组（`已精读 / 仅速览 / 含组会 / 领域与概念`）、按方向/优先级（`A/B/C`）/年份筛选或输入关键词搜索时，自动切为**平铺高亮列表**；勾选「搜正文」可跨三文档检索正文并展示命中摘要片段。
4. **页内双链原地跳转与历史回退**：在右侧正文或领域地图（`Domains/`）表格中点击关联论文、概念词卡或领域链接时，直接在右侧原地切换并自动出现 **「返回上一篇」** 按钮；按住 `Ctrl / Cmd + 点击` 则照常在新标签页打开。
5. **联动 v1.7.0 只读 Zotero SSOT 与主题适配**：
   - 存在 `zotero_key` / `zotero_uri` / `zotero_pdf_uri` 或本地 `pdf_file` 时，顶栏自动点亮 `PDF` 与 `Zotero` 直达按钮，点击 `citekey` / `zotero_key` 胶囊可直接复制；
   - 全量映射 Obsidian 原生 CSS 变量，自动适配浅色与深色主题。

---

## 3 步快速启用

1. 在 Obsidian 中打开 **设置 → 第三方插件 → 社区插件市场**，安装并启用 **Dataview**。
2. 进入 **设置 → Dataview**，打开 **`Enable JavaScript Queries`**（允许执行 `dataviewjs` 代码块）。
3. 将本目录中的 [`Paper_Console.md`](./Paper_Console.md) 复制到你的工作台 `00_Dashboard/` 目录下（可按需重命名，如 `论文控制台.md`），在 Obsidian 中打开并切换到**阅读视图（Reading View）**即可使用。

> 如你在 `obsidian.config.local.json` 中自定义了目录路径，打开 `Paper_Console.md` 修改代码块最顶部的 3 个路径常量（`NOTES_DIR`、`DOMAINS_DIR`、`CONCEPTS_DIR`）即可。

---

## 快捷键速查

| 快捷键 / 操作 | 作用 |
| :--- | :--- |
| `↑` / `↓` | 切换上一篇 / 下一篇（焦点在控制台内且不在搜索框时） |
| `Alt + 1` / `2` / `3` | 同篇原地切换 `速览` / `精读` / `组会` |
| 左键点击正文双链 | 页内原地跳转关联论文、领域地图或概念词卡（可点「返回」回退） |
| `Ctrl / Cmd + 点击双链` | 在新标签页打开目标笔记 |
