# E5 采集 AGENT 指南（多 agent 并行版）

你在为「考研工作台」复录比推算管线采集 2026 届（2025-12 初试、2026-03/04 复试录取）数据。
目标：每所分到的学校产出一份可入库的 migration 文件。

## 工作目录
`G:/会计考研工作台交付包/考研工作台/`（以下相对路径都以此为根）

## 必读文件（先读再动手）
1. `复录比管线/README.md` — 口径、入库映射、校验规则
2. `复录比管线/pipeline.py` — 工具函数：fetch/save_raw/log_source/html_tables/parse_xlsx_rows/parse_pdf_tables/parse_both_ends_table/parse_any/aggregate/verify/emit_migration/out_json/next_mig_no/is_tiaoji
3. `复录比管线/adapters/runner.py` — 通用执行器（SOURCES 配置驱动，EXPAND_ATTACHMENTS 自动展开附件）
4. 参考样例（按相似度选）：
   - `adapters/中央财经大学_run.py` — 单 PDF 双端（含 拟录取/未拟录取 状态列）
   - `adapters/对外经济贸易大学_官方报录比.py` — 官方报名录取统计表 → data_kind='官方'
   - `adapters/东南大学_run.py` — 复试端无录取列时：复试端名单 + 全校拟录取 xls 按(学院,专业)配对
   - `adapters/南开大学_cfg.py` — 通用 runner 配置样例

## 口径（必须遵守）
- 复录比 = 复试人数 ÷ 统考录取人数
- 统考录取 = 拟录取 − 可识别调剂 − 可识别推免
- 调剂识别：考生编号前 5 位 ≠ 本校教育部代码（各学校代码见任务分配）
- ky_year=2026；data_kind='官方名单推算'（或官方统计表时 '官方'）
- 复试端含「未参加/放弃/缺考」备注的行不计入复试人数
- 推免名单、港澳台名单、博士名单一律不算
- **质量红线**：ratio 必须 ≥ 1.0；某专业 录取>复试 说明复试端不全（页面撤下等），该专业不产出行并记 problems
- 专业组数太少的学校（<3 组）标 partial，照样产出但要写明缺口

## 硬约束（并行协作规则，违反会毁掉别人的工作）
1. **禁止 git 任何操作**（不 add/commit/push）
2. **禁止写 `数据/qing.sqlite`**，禁止运行 `迁移_应用.py` 或任何 migration 文件
3. **禁止改共享文件**：pipeline.py / runner.py / 校清单.py / README.md / 任务分配.md / migrations/ 下他人文件
4. 你的 migration 编号只能用完分配给你的号段，文件名 `migrations/NNNN_<校名>2026复录比推算.py`（或 `...官方报录比.py`）
5. 你的其他文件：`复录比管线/adapters/<校名>_*.py`、`复录比管线/原始件/<校名>/`、`复录比管线/输出/<校名>/`——只用自己学校的名字
6. 网络请求走 pipeline.fetch（自带 UA/重试）；失败重试，410/404 不要死磕，记入 problems 换下一所
7. Windows 路径：Python 里用原始字符串或正斜杠

## 每所学校的标准流程
1. WebSearch 侦察：`site:<校域名> 2026年硕士研究生 复试结果公示 拟录取名单`（也试 `复试成绩公示`/`拟录取名单`/`报录比`/`报名录取统计`）
2. 判断数据形态，选适配路线：
   a. 双端单表（拟录取名单含未录取行/录取状态列）→ 最好，参考央财
   b. 通用 runner 配置（多个学院页，每页双端表）→ 参考南开/武大
   c. 复试端名单 + 全校拟录取名单配对 → 参考东南
   d. **官方「报名录取统计表/报录比」直接给报考数和录取数** → 优先级最高！data_kind='官方'，参考外经贸
3. 写 `adapters/<校名>_run.py`（或 `_cfg.py` + runner），跑通，产出 `输出/<校名>/聚合.json` + migration
4. 自查：每组 ratio≥1.0；抽查 1-2 个热门专业人数与原文一致
5. 记录该校结论

## 交付（写进你的最终汇报）
每校一行：校名 | 状态(done/partial/skip+原因) | 行数 | 复试/录取合计 | migration 文件路径 | 备注
全部学校处理完后输出汇总表。**不要等用户，做完所有学校再结束。**
