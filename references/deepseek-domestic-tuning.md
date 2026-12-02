# DeepSeek Harness (`dsh`) 与国产推理大模型专项校准指南（Domestic Model & Harness Tuning）

本手册专门针对 **DeepSeek Harness（`dsh` / Cordis 架构）** 及国产主力大模型（**DeepSeek-V3 / V4 / R1-Reasoner、Kimi k2、Qwen3 / Qwen-Max、GLM** 等）在执行学术精读、文献检索与 Obsidian 落盘时的底层行为特征进行定向调优，解决国产模型直接套用海外通用提示词常见的四类水土不服问题。

---

## 一、针对国产推理模型的四项专项行为校准

### 1. 防 `<think>` 思维链掏空正式正文（Anti-CoT Body Shrinkage — 极重要！）
DeepSeek-R1 / V3-Thinking、QwQ、Kimi-Thinking 等推理模型习惯在 `<think>...</think>` 内部完成详尽的公式核验、算术交叉核对与审稿挑刺，随后在正式输出区把结论压缩成寥寥几句提纲（导致正文不足 1000 字或漏掉必选核验表，被 `save_to_obsidian.py` 防缩水门禁拦截）。
- **硬性执行准则**：
  1. `<think>` 仅作内部草稿推演，**严禁以“上文已推演”为由省略正式 Markdown 正文中的任何章节、完整自然段、算术复核数字与 `[Sec/Tab/Eq]` 原文锚点**；
  2. 全文 `_Brief.md` 的「核心内容概览」必须输出 **4 段完整学术书面语自然段**（每段 ≥ 60 字），不得退化为单行项目符号；
  3. 全文 `_Notes.md` 必须在正式正文中完整呈现**局部符号表**、**显式假设 `A1–An`**、**贡献→方法→证据三联归因表**与 **`CRITICAL/MAJOR/MINOR` 分级审稿表**（全文正文非空白字符 ≥ 1000）。

### 2. 中文语料「基金本子腔 / 科技通稿腔」定向抑制
国产模型在中文预训练语料中高频接触项目申报书与科技报道，比海外模型更容易自动生成宏大定语与公文套话（其中部分词汇会直接触发落盘门禁报错）。
- **落笔前必须替换的高频失范词对照表**：

| 禁用/高危申报书与通稿套话 | 合规的平实审稿人书面语替换写法 |
| :--- | :--- |
| “为 XX 领域**赋能** / 提供重要**抓手**” | “将 XX 约束引入 YY 求解器，使单步计算耗时由 A 降至 B `[Tab 2]`” |
| “提出了**颠覆性 / 划时代**的新范式” | “属于在既有 XX 框架下的方法机制改进（Novel Method），放宽了 YY 假设” |
| “实现了感知与控制的**深度融合 / 闭环生态**” | “外环以 2 Hz 输出离散航点，内环以 50 Hz 跟踪轨迹 `[Sec 3.2]`” |
| “直击行业**痛点难点** / 具有重要理论意义” | “针对现有方法在 XX 工况下发散的具体缺陷 `[Sec 1]`” |
| “**总而言之 / 综上所述 / 毫无疑问**” | 直接删除过渡套话，以具体结论与适用边界收束段落 |

### 3. 防长文本 Tool-Call JSON 转义截断（Shell Heredoc 安全写盘范式）
在 DeepSeek Harness（`dsh`）或其他本地 CLI 中生成 2,500–4,000 字的 `_Notes.md` 时，若试图把整篇含双引号、LaTeX 公式 `\frac{}{}` 与 BibTeX 花括号的 Markdown 塞进单个 JSON 文件写入工具参数，部分 OpenAI 兼容端点（默认 `max_tokens: 4096/8192`）易发生 JSON 字符串转义损坏或尾部截断。
- **推荐落盘范式**：
  1. 在 Bash 工具中使用**单引号定界符 Heredoc**（`cat <<'RLG_EOF' > /tmp/rlg_<stem>_notes.md`）原样写入临时文件，避免任何反斜杠 `$` 或 LaTeX 公式被 Shell 二次展开；
  2. 紧接着调用 `python3 <SKILL_DIR>/scripts/save_to_obsidian.py save-doc ...` 完成严格 YAML、身份防撞与文风门禁落盘，最后清理 `/tmp/rlg_*` 临时文件。

### 4. 模型采样与推理参数建议（供 `dsh` Profile 配置参考）
- **Stage 1 找文献 / Stage 2 精读与算术审计 / `L0` 底层仿真参数提取**：推荐 `temperature: 0.2`（若使用推理模型开启标准思考模式，`maxTokens >= 12288`），优先保障公式符号、DOI 编号与表格数字零幻觉；
- **Stage 4 跨论文找 Gap 与五维立题发散**：可适度调至 `temperature: 0.5–0.6`，配合独立盲审子智能体过滤伪创新。

---

## 二、DeepSeek Harness (`dsh`) 原生子智能体调用规范

DeepSeek Harness 基于 **Cordis** 插件微内核构建，通过 `@deepseek-ai/dsh-tool-subagent` 向模型暴露原生的 **`subagent`** 委派工具（默认 `toolName: "subagent"`，底层对接 `subagent-spawn-in-process` 等隔离运行时）。

当检测到当前工具列表包含 `subagent` 工具且处于四类重型任务（Stage 1 找文献、从零开题逆向降维、Stage 2B/2C 深度精读盲审、Stage 4 跨论文立题）时，主线程按以下参数契约**并发调用 `subagent`**：

```json
{
  "description": "👨‍🍳 Blind-Peer-Reviewer: 独立盲审实验与归因缺陷",
  "prompt": "你是 research-lets-go 中的 👨‍🍳 掌勺大厨（独立盲审主审）。请以只读模式读取 /abs/path/paper.pdf（input_scope: full-text），核查第 4-5 节实验与表格，在正式回复中输出 CRITICAL/MAJOR/MINOR 分级缺陷表（附 [Sec/Tab] 锚点）与五维立题切口。严禁调用 save_to_obsidian.py 修改知识库。",
  "run_in_background": true
}
```

- **`description` 必填规范**：直接以 `角色图标 + 英文/中文职责简称` 开头，使 `dsh` 会话轨迹清晰呈现 `Tool call · subagent · 🦸 Attribution-Auditor` 与 `Tool call · subagent · 👨‍🍳 Blind-Peer-Reviewer` 多路并行状态；
- **无历史继承提醒**：`subagent-spawn-in-process` 创建全新空白子会话，不继承父会话上下文，`prompt` 必须写全 PDF/笔记绝对路径、`input_scope` 与课题记忆约束；
- **单写者锁**：所有 `subagent` 实例仅做只读分析或写 `/tmp/rlg_*.json`，最终统一由父会话（Coordinator）调用一次 `save_to_obsidian.py` 写入 Obsidian。
