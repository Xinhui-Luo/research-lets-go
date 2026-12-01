# Contributing to Research, Let's Go!（贡献指南）

欢迎任何让科研入门同学更顺手、更有收获的改进！最欢迎以下四类贡献：

1. **新增大学学院 / 细分专业透镜**（如法学院、建筑学院、临床医学/生医、地球与海洋科学等）；
2. **优化导师心法、去 AI 味规则与提问话术**；
3. **增强 Obsidian 落盘脚本与原生 Bases 看板体验**；
4. **补充更多 AI Agent 平台的轻量化适配文档**。

---

## 一、贡献底线（PR 合并前必过）

1. **全员纯外号，严禁真实人名**：文档、Prompt 和示例中涉及出发团角色时，只允许使用 [agents-roster.md](./references/agents-roster.md) 约定的 8 个带表情外号，绝不出现任何现实艺人姓名。
2. **严格遵守去 AI 味写作约束**：参考 [humanizer-style.md](./references/humanizer-style.md)，章节标题不堆装饰性 Emoji，禁用公关腔与空洞模板句。
3. **绝不提交个人路径或本地配置**：不要提交 `obsidian.config.local.json`，不要在跟踪文件中写死 `/Users/<name>/...` 或 `C:\Users\<name>\...` 等本机绝对路径。
4. **同步 ChatGPT 打包产物**：凡修改了 `references/` 或 `scripts/build_chatgpt_pack.py`，提交前必须运行：
   ```bash
   python3 scripts/build_chatgpt_pack.py
   ```
   确保 `adapters/gpt/chatgpt-dist/CUSTOM_GPT_INSTRUCTIONS.md`（≤ 8000 字符）与 `knowledge/` 保持最新。

---

## 二、如何新增一个大学学院透镜（推荐首次 PR）

1. 复制 `references/disciplines/_TEMPLATE.md` 为 `references/disciplines/<school-slug>.md`（纯英文小写连字符命名）；
2. 认真写实该学院的 5 个板块：好论文评判标准、必看图表导读、Toy Example 指南、顶刊审稿拒稿雷达、导师专属追问；
3. 在 `references/disciplines/_INDEX.md` 中新增一行路由映射（不在 Obsidian 目录下新增学院文件夹）；
4. 运行 `python3 scripts/build_chatgpt_pack.py` 同步打包，再按下方本地自检命令验证通过。

---

## 三、本地自检命令

提交 PR 前建议在仓库根目录运行：

```bash
# 1. Python 与 Shell 语法检查
python3 -m py_compile scripts/*.py
bash -n scripts/install.sh

# 2. 重建并验证本地与 ChatGPT 真源一致性（含 8000 字符上限）
python3 scripts/build_chatgpt_pack.py
python3 scripts/build_chatgpt_pack.py --check

# 3. 检查无本机绝对路径残留
grep -rnE "/Users/|C:\\\\Users\\\\" . --exclude-dir=.git --exclude="obsidian.config.local.json" || echo "CLEAN"
```
