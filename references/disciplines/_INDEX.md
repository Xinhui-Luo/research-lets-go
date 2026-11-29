# 大学学院分类与学科透镜路由表（University College Router）

开始精读论文前，按真实大学学院设置，为论文匹配 **1 个主学院透镜**（跨学科论文可额外挂载 1 个辅学院透镜）。

> **说明**：学院分类仅用于 Skill 内部匹配评判标准、模拟审稿人画风与导师专属追问（同时写入笔记 YAML 的 `school` 字段供看板筛选），**不在 Obsidian 中额外建立学院子文件夹**。

| 学院代码 (`school`) | 对应大学学院 | 覆盖典型专业 / 方向 | 典型期刊 / 会议信号 | 透镜文件 |
| :--- | :--- | :--- | :--- | :--- |
| `cs-ai` | 计算机与人工智能学院 | 人工智能、机器学习/大模型、CV/NLP、计算机系统与网络、软件工程、数据库、网络安全、算法理论 | NeurIPS, ICML, ICLR, CVPR, ACL, SIGCOMM, OSDI, IEEE TPAMI | [cs-ai.md](./cs-ai.md) |
| `ee-info` | 电子信息与通信学院 | 通信工程、信号与信息处理、雷达/阵列信号、微电子与集成电路（IC）、射频/天线、光电信息 | IEEE TSP, TWC, JSAC, JSSC, TCAS, MTT, ICC, GLOBECOM | [ee-info.md](./ee-info.md) |
| `automation-control` | 自动化与控制学院 | 控制理论与控制工程、机器人与无人系统、导航制导、故障诊断、检测技术与智能仪器 | IEEE TAC, Automatica, IEEE TRO, TCST, ICRA, IROS, CDC | [automation-control.md](./automation-control.md) |
| `mechanical-energy` | 机械与能源工程学院 | 机械工程与智能制造、固体/流体力学、车辆与航空航天、能源动力与传热、土木与水利工程 | Int. J. Mech. Sci., JFM, Appl. Energy, ASME 系列, AIAA | [mechanical-energy.md](./mechanical-energy.md) |
| `materials-chem` | 材料与化学工程学院 | 材料科学与工程、化学工程与工艺、电化学/电池催化、高分子与纳米材料、环境化工 | Nature Materials, Adv. Mater., Acta Materialia, JACS, AIChE J. | [materials-chem.md](./materials-chem.md) |
| `math-physics` | 数学与物理学院（理学院） | 基础数学、应用数学、计算数学、概率统计、理论物理、凝聚态与光学物理 | Annals of Math, SIAM 系列, AoS, PRL, PRB, PRA | [math-physics.md](./math-physics.md) |
| `econ-management` | 经济与管理学院 | 理论与应用经济学、金融学、工商管理、市场营销、信息系统（IS）、管理科学与工程/运筹优化 | AER, QJE, JPE, Econometrica, JF, JFE, MS, OR, ISR, MISQ | [econ-management.md](./econ-management.md) |
| `interdisciplinary` | 跨学科与人文社科兜底 | 尚未单列的学院（法学/教育/建筑/人文社科等），或跨多学院的交叉前沿研究 | Nature/Science 交叉子刊、PNAS 及综合交叉期刊 | [interdisciplinary.md](./interdisciplinary.md) |

---

## 跨学科论文的双透镜用法

当论文跨两个学院时（如“强化学习控制无人机”“大模型金融实证”“机器学习预测材料性能”）：
1. **主学院（决定模拟审稿人主标准）**：按论文投稿期刊/会议归属或核心科学贡献所在学院定主学院；
2. **辅学院（补充工具侧/应用侧审查）**：额外读取辅学院透镜，在「模拟审稿人审核」中检查跨界短板。

---

## 如何扩展新的大学学院？

1. 复制 [新增学院模板](./_TEMPLATE.md) 新建 `<school-slug>.md`；
2. 在上方索引表新增一行即可，**无需改动核心 `SKILL.md` 或 Obsidian 目录**；
3. 若同步使用 ChatGPT 网页端，运行 `python3 scripts/build_chatgpt_pack.py` 即可自动同步知识包。
