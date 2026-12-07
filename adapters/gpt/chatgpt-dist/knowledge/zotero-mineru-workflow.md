# Zotero 唯一身份真源、双维精细分类与 MinerU 原文留存规范

本规范定义 `research-lets-go` 在本地具备 Zotero 文献库与 MinerU 时的**身份真源、双维分类隔离与原文证据归档协议**。全部脚本均仅依赖 Python 3.9+ 标准库，绝不直接写入 `zotero.sqlite` 或修改 Zotero 原始 PDF。

---

## 一、以 Zotero 为唯一身份真源（SSOT）

1. **只读读取本地 Zotero（`scripts/zotero_bridge.py`）**
   - `python scripts/zotero_bridge.py check`：核验本地 `zotero.sqlite` 只读可用性、集合树与非删除常规条目总数（若 Zotero 桌面端正运行锁库，自动复制只读临时快照并在退出后清理）。
   - `python scripts/zotero_bridge.py fetch --key <8位Key>`（或 `--title` / `--doi`）：提取父条目 `zotero_key`、PDF 附件 `pdf_key`、本地只读 `pdf_path`、完整集合路径 `collection_paths`、DOI/arXiv、作者、年份、标签、批注与笔记。
   - **唯一身份优先级**：当条目携带 `zotero_key`（8 位 `[A-Z0-9]{8}`）时，`zotero_key` 为最高权威身份真源；同一 `zotero_key` 在全库只建一份目录（`save_to_obsidian.py` 与 `mineru_archive.py` 均按 `zotero_key` 全库去重复用已有文件夹，绝不跨目录造副本）。无 Zotero 时无缝退回原有 DOI / arXiv / 规范化标题消歧机制。
2. **Zotero 分类同步与只读核验（不直接写 SQLite）**
   - 正文核对研究方向后，如需把原 Zotero 父条目同步加入对应研究方向子集合（保留原有集合归属，不重导入、不改书目元数据）：
     - 生成受控同步脚本：`python scripts/zotero_bridge.py generate-sync-js --key <KEY> --domain "<方向>" --out /tmp/zotero_sync.js`；
     - 在 Zotero 客户端通过 **工具 → 开发者 → Run JavaScript（勾选异步模式）** 执行；
     - 执行后立即只读核验：`python scripts/zotero_bridge.py verify-collection --key <KEY> --expected "<方向或集合Key>" --strict`；
     - 未同步或无法写入时，YAML 的 `zotero_sync_status` 必须记为 `"ZOTERO_CLASSIFICATION_PENDING"`，不得假报同步完成。

---

## 二、双维精细分类与学术证据隔离

启用双维分类时，文献目录结构为 `01_AI_Papers/Notes/<第一维：研究方向>/<第二维：材料性质>/<Stem>/`：

| 维度 | 取值 | 目录 / 字段 | 证据边界规则 |
| :--- | :--- | :--- | :--- |
| **第一维：研究方向** | 由 `<vault>/00_Dashboard/classification-rules.json` 定义（未匹配则落入 `待分类`） | `domain: "[[<主方向>]]"`，跨方向次方向写入 `secondary_domains` | 先用 `zotero_bridge.py classify --key <KEY>` 生成规则建议（标题权 10、摘要/方法字段权 1，绝不从参考文献关键词归类），读完正文后核对并写入 `classification_basis`；`zotero_collection` 保留真实 Zotero 集合路径，不拿研究方向覆盖 |
| **第二维：材料性质** | `academic-paper` | `学术论文/` | 完整学术论文，经全文核验后设 `counted_as_academic_evidence: true`；写入领域 MOC 的「核心论文演进表」 |
| **第二维：材料性质** | `pending-fulltext` | `待全文/` | 仅有题录/摘要或禁运中的学术论文候选，`input_scope: "abstract-only"`，**强制 `counted_as_academic_evidence: false`**；写入领域 MOC 的「待全文学术题录」，不计入正式论文证据数 |
| **第二维：材料性质** | `engineering-doc` | `工程文档/` | 厂家数据表、官方开发文档、航天机构测试报告、专利或在轨工程报告，**强制 `counted_as_academic_evidence: false`**；写入领域 MOC 的「工程文档与实测参考」，与学术论文证据严格隔离 |

- **硬门禁**：`save_to_obsidian.py` 在写盘前强制拦截 `material_type` 为 `engineering-doc` 或 `pending-fulltext` 却将 `counted_as_academic_evidence` 设为 `true` 的违规文档。
- **跨论文综合隔离**：Stage 4 执行 `save_to_obsidian.py list-domain --domain <方向> --academic-only` 或 `query-papers --academic-only`，确保工程资料与待全文题录绝不混入正式学术论文统计与跨论文综述结论。

---

## 三、PDF 处理与原文留存（MinerU 集成）

- **轻量读稿 vs 生产级原文留存分工**：
  - 快速速览或低 Token 切片仍优先使用 `scripts/extract_pdf.py`（`brief` / `outline` / `text` / `render`）；
  - 正式入库、需要高保真公式/表格/插图还原与长期原文证据留存时，调用 `scripts/mineru_archive.py`。
- **生产级 MinerU 运行与归档流程**：
  1. 环境检测：`python scripts/mineru_archive.py check`；
  2. 单篇受控转换：`python scripts/mineru_archive.py run --input <只读源PDF>`（自动复制到 ASCII 临时工作路径并核对 SHA-256，调用 `-b pipeline -m auto -l ch`，超时强杀进程树并留存 `production-status.json` 与 stdout/stderr 日志；成功状态为 `MINERU_COMPLETED_CLEAN`）；
  3. 证据归档入库：`python scripts/mineru_archive.py archive --stem <Stem> --domain "<方向>" --material-type <academic-paper|engineering-doc> --zotero-key <KEY> --pdf-key <PDF_KEY> --pdf <原PDF> --mineru-dir <MinerU输出目录> [--translation-md <已有中文译文>]`（或一步执行 `ingest-pdf`）；
  4. **单篇完整证据包结构**（`<Stem>/` 内自包含，便于迁移与双链稳定）：
     - `<Stem>.pdf`：原版 PDF 留存副本（复制后自动校验 SHA-256 与源文件一致）；
     - `<Stem>_Fulltext.md`：保留 MinerU 完整原文正文（`doc_role: "fulltext"`），所有插图复制进同级 `images/` 并改写为相对路径 `images/<filename>`，逐张核验零缺失；
     - `<Stem>_Translation.md`：可选完整中文全文译文（`doc_role: "translation"`，不覆盖已有译文，明确注明不替代原 PDF 作为精确引文最终证据；中文原文标注 `translation_status: "chinese-original"` 不另造译文）；
     - 自动把 `pdf_file`、`fulltext_file`、`translation_file`、`source_pdf_sha256`、`source_fulltext_sha256`、`zotero_key`、`pdf_key` 同步写回同目录 `_Brief` / `_Notes` / `_AdvisorQA` 并刷新领域 MOC。
- **库健康检查**：`save_to_obsidian.py vault-status` 自动豁免 `fulltext`/`translation` 的学术文风检查，同时新增全库 `zotero_key` 重复检查与本地图片断链检查。
