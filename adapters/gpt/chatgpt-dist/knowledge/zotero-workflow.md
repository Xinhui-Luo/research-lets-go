# Zotero 只读唯一身份桥接规范（可选本地集成）

本规范面向本地使用 Zotero 管理文献的研究者，定义 `research-lets-go` 的**只读 Zotero 身份真源（SSOT）与安全集合同步协议**。全部能力均**完全可选、零额外依赖（仅 Python 3.9+ 标准库）**；未启用 Zotero 时，原有 DOI / arXiv / 标题消歧与扁平 `Notes/<Stem>/` 落盘流程保持不变。

---

## 一、安全底线：严格只读，绝不直写数据库

1. `scripts/zotero_bridge.py` 始终以只读模式（`?mode=ro` + `PRAGMA query_only = ON`）访问本地 `zotero.sqlite`；若 Zotero 桌面端正在运行导致锁库，脚本会自动复制临时快照至系统临时目录读取并在退出后立即清理，**绝不直接写入 `zotero.sqlite` 或改动 `storage/` 中的原始 PDF**。
2. 所有查询默认限定在个人文献库（User Library），避免开启 Zotero 群组库（Group Libraries）或订阅源时出现跨库键冲突。
3. 支持按以下优先级自动定位本地 Zotero 数据目录：命令行 `--data-dir` → 环境变量 `RLG_ZOTERO_DATA_DIR` / `ZOTERO_DATA_DIR` → `obsidian.config.local.json` 中的 `zotero.data_dir` → 默认 `~/Zotero`（Windows 额外探测 `%APPDATA%/Zotero/Zotero/Profiles/*/zotero`）。
4. 附件路径解析目前支持 Zotero 托管存储（`storage:<filename>`）及绝对路径链接附件；若使用 ZotFile / Attanger 的相对路径 `attachments:` 前缀，可通过 `--pdf-file` 手动传入本地 PDF 路径。

---

## 二、常用只读桥接命令（`scripts/zotero_bridge.py`）

1. **检查本地 Zotero 可读性与集合列表**
   ```bash
   python3 scripts/zotero_bridge.py check
   ```
2. **按 Key / DOI / 标题提取单篇完整元数据与附件路径**
   ```bash
   python3 scripts/zotero_bridge.py fetch --key <8位父条目Key>
   python3 scripts/zotero_bridge.py fetch --doi <DOI>
   python3 scripts/zotero_bridge.py fetch --title "<论文完整标题>"
   ```
   输出包含父条目 `zotero_key`、PDF 附件 `pdf_key`、本地只读 `pdf_path`、`zotero_uri`、`zotero_pdf_uri`、完整集合路径 `collection_paths`、DOI/arXiv、作者、年份、标签、批注与笔记。
3. **列出用户库中的常规条目（支持按集合 SQL 预过滤）**
   ```bash
   python3 scripts/zotero_bridge.py list [--collection <集合Key、名称或完整路径>] [--limit 50]
   ```

---

## 三、Zotero 唯一身份真源与 Obsidian 落盘联动

当笔记 Frontmatter 或命令行携带 `zotero_key`（8 位 `[A-Z0-9]{8}`）时，`scripts/save_to_obsidian.py` 自动启用 Zotero SSOT 规则：

| 可选字段 / 参数 | 含义与约束 |
| :--- | :--- |
| `zotero_key` / `--zotero-key` | 父条目 8 位 Key（最高优先级唯一身份真源，自动补写 `zotero_uri`） |
| `pdf_key` / `--pdf-key` | PDF 附件 8 位 Key（自动补写 `zotero_pdf_uri: "zotero://open-pdf/library/items/<PDF_KEY>"`） |
| `zotero_pdf_uri` / `--zotero-pdf-uri` | 直接打开 Zotero PDF 阅读器的 URI |
| `zotero_collection` / `--zotero-collection` | 真实 Zotero 集合路径记录 |
| `zotero_sync_status` / `--zotero-sync-status` | 集合同步核验状态：`verified` / `ZOTERO_CLASSIFICATION_PENDING` / `not_applicable` |

- **全库按 `zotero_key` 去重复用目录**：同一 `zotero_key` 再次落盘（即便传入不同 `--stem`）会自动复用已有 `Notes/<Stem>/` 文件夹并保留 `<!-- USER-NOTES-START -->` 手写笔记，绝不造重复目录。
- **不同 `zotero_key` 同名防撞**：不同 `zotero_key` 碰巧 `<Stem>` 同名时自动追加 `-zotero-<KEY>` 隔离目录并重写互链。
- **检索、导出与体检联动**：
  - `save_to_obsidian.py query-papers --zotero-key <KEY>`：按 8 位 Key 精准检索对应笔记包；
  - `save_to_obsidian.py export-bib`：导出 `.bib` 时自动结合 `zotero_key` 去重；
  - `save_to_obsidian.py vault-status`：新增 `duplicate_zotero_key_count` 检查，自动发现意外跨目录重复的同一 `zotero_key`。

---

## 四、Zotero 集合同步与只读核验（不直写 SQLite）

如需在精读确认方向后，把 Zotero 原父条目安全加入对应研究方向子集合（保留原有全部集合归属，不重导入、不改书目元数据）：

1. **生成受控 Zotero JS 同步脚本**（需在命令参数或 `obsidian.config.local.json` 的 `zotero` 段配置父集合名称与 8 位 Key）：
   ```bash
   python3 scripts/zotero_bridge.py generate-sync-js \
     --key <8位父条目Key> --domain "<目标子集合名>" \
     --parent-name "<父集合名>" --parent-key <父集合8位Key> \
     --out /tmp/zotero_sync.js
   ```
2. **在 Zotero 桌面端执行**：打开 **工具 → 开发者 → Run JavaScript**，勾选 **Run as async function**，粘贴脚本运行。
3. **只读核验同步结果**：
   ```bash
   python3 scripts/zotero_bridge.py verify-collection --key <8位父条目Key> --expected "<子集合名或Key>" --strict
   ```
   未核验通过前，`zotero_sync_status` 应标记为 `"ZOTERO_CLASSIFICATION_PENDING"`，不得假报同步完成。
