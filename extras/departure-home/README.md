# 可选进阶扩展：Obsidian「出发山海 · 科研启动台」（DataviewJS）

> **说明**：`research-lets-go` 主线默认保持**零第三方插件开箱即用**（`00_Dashboard/Welcome_Home.md` + 原生 Bases 三看板即可完成全流程）。本扩展与 [`Paper_Console.md`](../paper-console/Paper_Console.md) 相同，**完全可选、非强制**，共用社区插件 **Dataview**（开启 `Enable JavaScript Queries`），不安装不影响任何核心功能。

---

## 核心特性

将 [`Departure_Home.md`](./Departure_Home.md) 放入工作台的 `00_Dashboard/` 目录后，在阅读视图即可获得一片全屏展开的**透明像素风「纸上山海」科研启动台**：

1. **8 位出发伙伴同框的透明玻璃像素画卷（Light / Dark 双模式自适应）**：
   - 采用通透留白的纸张底色 + 无描边半透明彩粉像素格（每格带 `1px` 呼吸缝隙与微光内高光），将树梢、云朵、露营帐篷、山坡松林、野花草地与平静海波融成一张轻盈呼吸的完整场景；暗黑模式下自动切换为夜空弯月与微光像素海湾；
   - 悬停到任意一位小动物上，可轻柔浮现对应的科研协作角色提示（不弹窗、不打扰）；
   - 右上角支持一键切换 **`浅彩粉` / `山海青` / `暖墨纸`** 3 套配色、切换 **`细格` / `疏格`** 像素粒度，以及 **`暂停动画`**（切走标签页或最小化窗口时也会自动降频暂停，省电不卡顿）。
2. **「随手记一句小灵感」直通 `02_My_Ideas/Inbox/`**：
   - 打开 Obsidian 有半句思路、公式猜测或待查问题，直接在居中磨砂卡片打字按 `⌘ / Ctrl + Enter`（或点 **`保存灵感`**），自动生成严格符合 `research-lets-go` YAML 规范的 `.md` 笔记（`idea_type: "inbox"`），无缝被 `Ideas_Dashboard.base` 与周末 `vault-status` 体检索引；
   - 保存瞬间会在画卷中升起一盏轻柔的漂浮灵感灯；可选点击 `+ 关联论文/想法` 挂入 `inspired_by` 双链，或点 `长文写作 ↗` 直接跳入编辑视图展开写作；
   - 点击左上角 `灵感 N` 可滑出极简侧边抽屉，回看最近的 Inbox 闪念并单击打开。
3. **居中科研启动台快捷导航**：
   - 自动读取 `Research_Memory.md` 显示当前研究主线，实时汇总论文 / 想法 / 日结数量，并一键直达 `Paper_Dashboard.base`、`Paper_Console.md`（若已安装自动出现）、`Ideas_Dashboard.base`、`WorkLog_Dashboard.base`、`Research_Memory.md` 与 `Welcome_Home.md`。

---

## 场景角色一览（全程零真实人名）

| 场景位置 | 小动物形象 | 对应 `research-lets-go` 科研角色 |
| :--- | :--- | :--- |
| 左上角伸出的林荫树枝 | **悠悠懒**（树懒） | **🦊 老狐狸** · 课题定性与把关 |
| 上方晴空云间 | **呆呆鸟**（小鸟） | **⚔️ 大将军** · 文献脉络与速览 |
| 右上方山坡松林脊线 | **闪闪豹**（雪豹） | **🦸 superhero** · 逻辑核验与归因审计 |
| 左侧营地帐篷与小煮锅旁 | **敦敦熊**（小熊） | **👨‍🍳 掌勺大厨** · 顶刊审稿与质量把关 |
| 右侧阳光草坡小径 | **忽忽狐**（小狐狸） | **🦊 小狐狸** · 概念映射与答辩策略 |
| 左下角野花草坪 | **颠颠兔**（小兔） | **🥫 午餐肉** · 前置知识核查与破壁 |
| 右下角浅滩岸边 | **喔喔鹅**（大鹅） | **🎭 显眼包** · 五维拓展与反例排雷 |
| 底部宁静海湾水面 | **懵懵鲸**（鲸鱼） | **🐋 鲸鱼** · 概念辨析与答辩避坑 |

---

## 一键安装（推荐）与手动启用

### 方式一：建库时一条命令自动装齐（推荐）
在克隆 `research-lets-go` 后初始化 Obsidian 库时加上 **`--with-extras`**（或仅装启动台加 **`--with-departure-home`**）：

```bash
python3 scripts/init_obsidian_vault.py --vault "/你的/Obsidian库绝对路径" --save-config --with-extras
```

脚本会自动完成以下全部工作（老库安全合并、绝不覆盖已有插件与配置）：
1. 自动将 `Departure_Home.md`（与 `Paper_Console.md`）复制到 `00_Dashboard/`，并按你的自定义 `folders` 映射自动同步顶部目录常量；
2. 自动从官方 GitHub Release 下载安装 **Dataview** 到 `.obsidian/plugins/dataview/`，写入 `.obsidian/community-plugins.json` 并自动合并开启 `enableDataviewJs: true`（若当前离线，会安全提示而不中断建库，也可加 `--no-dataview` 跳过插件下载）；
3. 若为全新空库，自动写入预置 `.obsidian/workspace.json` 将 `Departure_Home.md` 固定在阅读视图首位——**首次打开 Obsidian 在「设置 → 第三方插件」关闭安全模式后即刻呈现全屏启动台**。

### 方式二：手动复制启用
1. 在 Obsidian 中打开 **设置 → 第三方插件 → 社区插件市场**，安装并启用 **Dataview**（如果你已经在用 `Paper_Console.md`，此步可跳过）。
2. 进入 **设置 → Dataview**，确认开启 **`Enable JavaScript Queries`**。
3. 将 [`Departure_Home.md`](./Departure_Home.md) 复制到你的 Obsidian 工作台 `00_Dashboard/` 目录下并点击打开——脚本会**自动隐藏顶部文件名、笔记属性框与面包屑栏，自动切到全屏阅读视图，并自动固定（Pin）当前标签页**（点击左上角 `📌 已固定` 可随时取消/重新固定；后续如需修改源码配置，右键标签页选择「源码模式」即可）。

### 进阶：设为默认首页（可选）
- 已经自动固定（Pin）的标签页下次启动 Obsidian 时会自动保留在首位；如果还想一键回到启动台，也可安装轻量社区插件 **Homepage** 并指向 `00_Dashboard/Departure_Home.md`。

> 若你在 `obsidian.config.local.json` 中自定义了目录名，在源码视图修改 `Departure_Home.md` 代码块最顶部的 6 行路径常量即可即时适配。
