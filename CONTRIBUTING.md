# Contributing to Research, Let's Go!（贡献指南）

欢迎任何让科研入门与跨方向同学更顺手、更有收获的改进！最欢迎以下四类贡献：

1. **增强跨专业术语同构映射案例与导师评判准则**；
2. **优化学术研读写作规范、跨模型标杆与组会答辩策略**；
3. **增强 Obsidian 落盘脚本、门禁校验与原生 Bases 看板体验**；
4. **补充更多 AI Agent 平台的轻量化适配文档**。

---

## 一、贡献底线（PR 合并前必过）

1. **全员角色代号，严禁真实人名**：文档、Prompt 和示例中涉及协作角色时，只允许使用 [agents-roster.md](./references/agents-roster.md) 约定的 8 个带图标代号，绝不出现任何现实艺人姓名。
2. **严格遵守平实严谨学术写作约束**：参考 [humanizer-style.md](./references/humanizer-style.md)，章节标题不加装饰性 Emoji，禁用公关套话与口水俚语。
3. **绝不提交个人路径或本地配置**：不要提交 `obsidian.config.local.json` 或 `radar.config.local.json`，不要在跟踪文件中写死 `/Users/<name>/...` 或 `C:\Users\<name>\...` 等本机绝对路径。
4. **同步 ChatGPT 打包产物**：凡修改了 `SKILL.md`、`references/` 或 `scripts/build_chatgpt_pack.py`，提交前必须运行：
   ```bash
   python3 scripts/build_chatgpt_pack.py
   ```
   确保 `adapters/gpt/chatgpt-dist/CUSTOM_GPT_INSTRUCTIONS.md`（≤ 8000 字符）与 `knowledge/`（≤ 20 文件）保持最新。

---

## 二、本地自检与独立回归测试命令

提交 PR 前建议在仓库根目录运行（Windows / macOS / Linux 通用）：

```bash
# 1. 一键运行全部 18 组离线回归测试（含语法检查、隐私路径防漏、SSOT 一致性与跨平台安装校验）
python tests/run_regression.py

# 2. 按需查看测试清单或单跑某一组（例如单测检索精准度或 PDF 抽取器）
python tests/run_regression.py --list
python tests/run_regression.py --group 05 12
python tests/run_regression.py --filter install

# 3. 改过 SKILL.md 或 references/ 后重建同步包
python scripts/build_chatgpt_pack.py
```
