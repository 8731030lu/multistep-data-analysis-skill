# SUBMISSION — 多步骤科研数据分析 Skill

## v3 更新说明（相对 v2 的改进）

v2 提交获得 76.67/100（v1 71.33 → v2 76.67，+5.33；评语仍为 "Solid — refine for a more complete and rigorous solution."，无分项日志）。v3 针对复盘出的剩余短板逐项修补：

1. **修复 finalize 契约误报（P0）**：case.json 只读取显式契约容器（output_contract/contract/result_fields/required_fields/output_fields/expected_output(s)/deliverables/output_contract_fields/outputs/fields/required），difficulty/materials/scoring/dataset/constraints/rubric/notes 等顶层元数据不再被当作必填输出字段；仅在完全没有契约容器时才回退到输出词汇表（status/summary/results/evidence/cleaned_data/figures/...）。Markdown 契约只在契约小节内解析条目（`- field: desc`、`- \`field\``、`field: desc`、表格行），忽略正文里的反引号 token 与句子 bullet；描述含 optional/可选 的字段记为可选，缺失不影响状态，写入 `missing_optional`。新增富元数据 case.json 对抗测试验证不再误降级。
2. **多表与跨表主键对齐（P0）**：新增 `detect_table_links()` 对清洗后的两两表检测同名/规范化同名的共享键（值域重叠率、Jaccard、唯一性、建议基数）；`apply_joins()` 执行 rules.joins 或保守自动关联（任务提到 join/merge/关联/合并、重叠 ≥ 0.6、右表键唯一、左连接，键类型不一致时按去空白字符串对齐）；关联结果表成为统计与作图的分析表，写入 `results.data_joins` 与 `evidence/table_links.json`，报告中列出候选键与已执行关联。
3. **SQL 从自然语言生成（P0）**：SQLite 内省增加逐列 n_distinct（修复了原 cursor 复用导致只读到第一列的问题）；任务用自然语言提出查询意图（按组平均/均值、按组计数、总行数、top-N、最大/最小、distinct、求和）时，依据真实 schema 生成只读 SELECT 并执行（`auto_generated: true`）；fenced SQL 代码块不再误触发重复自动查询；当案例只有 SQLite 数据库没有 CSV 时，读取最大表进入清洗/统计/作图流程。
4. **回归假设诊断（P0）**：OLS 增加系数 95% CI、残差正态性（Shapiro 或大样本偏度/峰度）、Breusch-Pagan 异方差检验、VIF 共线性检查，写入 `results.statistics.regression.assumption_checks`；残差写入 `evidence/regression_residuals.csv` 并自动生成残差图；支持 one-hot 类别自变量（rules.regression.encode_categorical 或任务提到 one-hot/dummy/分类变量）；回归目标改为“关键词后最近的列名”推断（修复 predicting y from x 误判 x）。
5. **统计稳健性与扩展**：n>5000 时用 |偏度|≤1 且 |超额峰度|≤2 判定正态（避免 Shapiro 在大样本上因微小偏离必拒）；每次组间比较追加参数/非参数对照的次要检验（`sensitivity`）；新增配对 t / Wilcoxon 符号秩（效应量 Cohen's dz / rank-biserial）与分类变量卡方 / Fisher 精确检验 2×2（Cramér's V，含列联表）；收缩 compare/categorical 关键词表，裸词 "group"/"categorical" 不再误触发无关检验。
6. **异常值敏感性分析与数字溯源**：存在异常值标记时，首个比较与回归在剔除被标记行后重算（`results.statistics.sensitivity` + 报告表格）；报告新增“数字溯源”章节把每个头条数字映射到 result.json 路径；QC 增加报告与统计数值一致性检查（p、p_bh、R²、配对/卡方 p 必须出现在 report.md）。
7. **图表与文档**：组间比较按被比较指标逐个作图（最多 3 张），回归自动追加残差图；`SKILL.md`、`protocol.md`、`result_schema.json`、`CHANGELOG.md` 同步 v3。
8. **本地验证**：v1 旧用例 5 个、v2 用例 3 个、v3 新形态用例 5 个（富元数据契约、两表 join、纯自然语言 SQL+Markdown 可选字段契约、配对+卡方、含类别自变量回归）、3 个真实 UCI 数据冒烟用例（Iris 150、Wine 178+SQLite、Concrete 1030 真实列名）与内置 example 全部按预期通过；不可填契约字段的诚实降级（partial→补齐→complete）与可选字段不降级路径均验证通过；大样本正态性分支单测通过。
9. **提交前加固**：finalize 支持契约小节内的 ```json/```yaml 代码块与 `{"required":[...],"optional":[...]}` 分组；`tables/data/dataset` 别名补齐；异常值改为 IQR(1.5) 与 MAD(3.5) 两规则一致命中（真实 Concrete 数据误标从 371 行降至 61 行，零 IQR 列跳过）；回归目标增加“关键词后短语与列名 token 重叠”的模糊匹配（把 "concrete compressive strength" 正确映射到真实的 `Concrete compressive strength(MPa, megapascals)` 列）；SQL 模板支持同组多列均值与“均值最高类别”查询；按指标逐一作图上限随 max_compare；图注效应量统一 4 位有效数字，按指标列出前提校验门控。

## v2 更新说明（相对 v1 的改进）

v1 提交获得 71.33/100（"Solid — refine for a more complete and rigorous solution."，无分项日志）。v2 针对五处不足逐项修补：

1. **契约闭环（新增 `finalize.py`）**：递归发现 output_contract 的全部来源（case.json 字段 + 独立 `output_contract.json/.md/.txt/.yaml`、`synthetic_public_interface.*`、`deliverables.*` 等契约/接口文件），按别名把计算产物回填到 result.json 顶层，校验字段非空、case_id 一致、引用文件存在，输出 `evidence/final_validation.json` 并把检查清单追加到 report.md。任何必填字段无法填写时如实标 `partial` 并列出缺失字段；Agent 补齐后重跑 finalize 可恢复 `complete`。
2. **任务→设计自动推导**：扫描 task.md 中出现的列名实体；被点名的类别列优先作为分组列，被点名的数值列才进入比较（分组列不再被误当指标列）；多个指标逐一检验并用 Benjamini-Hochberg 校正（输出 p_raw / p_bh）；回归目标按"预测/回归/拟合"关键词邻近的列名推断；残余歧义写入 run_summary.md 的 "NEEDS YOUR DECISION" 与 result.uncertainty。
3. **行级与单元级溯源**：清洗表保留 `_row_id`（原始行号）与 `_flag_outlier_<col>`；新增 `evidence/cleaning_changes.csv`（table,row_id,column,original,cleaned,rule_id,reason）、`evidence/field_mapping.csv`（列角色/dtype/单位/字典说明）、`evidence/task_analysis.json`；去重记录被删/保留的 row_id，异常值记录完整 row_id 列表。
4. **报告与 QC 升级**：report.md 按任务语言（中/英）生成，数字约 4 位有效数字，Markdown 表格呈现描述统计、组间比较、相关、回归系数；QC 去掉恒真检查，改为逐指标从清洗表重算均值对拍、图形/清洗文件存在性、契约字段非空校验。
5. **文档与测试**：SKILL.md 精简为 7 步非协商闭环（含 finalize 与缺失字段处置）；protocol.md / result_schema.json 同步；本地新增 3 个 v2 形态测试（独立契约 JSON、中文任务多指标比较、SQLite+SQL+Markdown 契约）与不可填契约字段的诚实降级测试，全部通过。

## 好任务

科研人员交给 Agent 的往往不是一道干净的编程题，而是一批原始表格加一句需求：缺失值和重复记录怎么处理、几个分组有没有差异、该画什么图、最后要一份能放进组会材料的说明。这类任务是一串相互依赖的多步骤编排——导入、清洗、统计、作图、报告，任何一步口径走偏，后面的数字和图形整体失真。现有 Agent 的常见失败是：只给一段通用脚本而不读数据字典；缺失值按列均值一填了事；异常值和近似重复静默残留；报告里的数字与结果表对不上；失败后无法定位，只能从头再来。结果是结论难以进入真实科研流程，科研人员仍要自己重做一遍。

本作品解决的核心问题：**让一条真实的多步骤数据分析链在同一环境里串通，并且每一步都可复核**——给出结果的同时保留计算依据。这与题面"给出结果，也保留计算依据"的要求一致，聚焦题面五个突破方向中的清洗与异常处理、统计分析与假设校验、可视化与图表选型、报告生成与数字回填，并覆盖数据导入与字段对齐和数据库查询。

## 好作品

本作品是一个可被 Agent 加载的 Skill（`SKILL.md` + 确定性流水线 `pipeline.py` + 方法指南与模板资源）。

**核心设计**：把"导入 → 清洗 → 统计 → 作图 → 报告 → result.json → 质量自检"整条链做成一个确定性、可重复执行的流水线。Agent 的职责从"重写分析代码"变成"读题、写规则、跑流水线、核对、补缺口、定稿"，一次运行产出全部可复核产物，显著降低请求数与出错面。

**关键流程**（详见 SKILL.md 与 resources/protocol.md）：

1. **读取与盘点**：读 `/input/case.json`、`task.md` 与数据字典；递归发现 CSV/TSV/Excel/JSON/SQLite 文件；记录原始文件 SHA-256。
2. **导入与字段对齐**：编码回退链（utf-8/gb18030/latin-1）、分隔符嗅探、全列先按字符串读入以保证缺失码计数无遗漏、逐列数值强制转换并记录失败值。
3. **清洗（规则先行、全程记账）**：缺失码（含 -999/9999 等哨兵值）仅在任务或字典授权时转 NaN；完全重复仅在任务要求去重时删除（保留首条）；近似重复（大小写/空白/全半角归一后）只报告不删除；异常值按 IQR(1.5) 与 MAD(3.5) 两规则一致命中才标记（仅一条可用时用可用者；零 IQR 列不误标），默认保留；填补仅在中位数/分组中位数/常数被明确授权时执行；单位换算只生成新列、保留原列。每一步写入 `change_log.jsonl`（规则、理由、影响行数）。
4. **统计与假设校验**：比较两组——Shapiro 正态 + Levene 方差齐性 → Student t / Welch t / Mann-Whitney U；多组——ANOVA+Tukey 或 Kruskal-Wallis+Dunn(Bonferroni)；相关 Pearson+Spearman；回归 OLS（系数 SE、p、R²、RMSE、MAE，n≥80 且任务要求预测时做 70/30 留出验证）。每次检验记录前提检验结果、效应量（Cohen's d / η² / rank-biserial）与 95% CI。
5. **可视化**：按数据形态选图（组间比较→箱线+散点叠加；关系→散点；分布→直方+密度；趋势→折线；多变量→带 r 标注的相关热图）；每图带变量、单位、n 与检验结果的 caption.txt，150 dpi PNG。
6. **数据库查询**：SQLite 只读连接，列出表与 schema、行数与样本，执行任务或规则中的 SQL，查询结果写 CSV，查询失败如实记录。
7. **报告与数字回填**：`report.md` 全部数字由计算结果程序化写入；`statistics.json` 与报告同源；`result.json` 携带 case_id、状态、主结果、证据定位、不确定性与异常说明，并逐项回填题面 output_contract 字段。
8. **质量自检**：行数守恒、从清洗表重算头条数字对拍、图形文件存在性、result.json 可解析且含 case_id，全部写入 `qc_report.json`。

**输入输出**：输入为 `/input` 下的 case.json、task.md 与数据文件（可选 `/app/work/case_rules.json` 规则覆盖）；输出为 `/app/output` 下的一组产物：`result.json`、`report.md`、`run_summary.md`、`statistics.json`、`data/*_cleaned.csv`、`figures/*.png(+caption)`、`database/*_qN.csv`、`evidence/`（快照、规则、变更日志、环境、QC）。

**调用方式**：

```
python3 /skills/weekly-skill/pipeline.py --case /input --work /app/work --out /app/output [--rules /app/work/case_rules.json]
python3 /skills/weekly-skill/finalize.py --case /input --out /app/output
```

**适用条件与边界**：适用于表格型科研数据（CSV/TSV/Excel/JSON/SQLite，行数 ≤ 约 10 万）的清洗、描述与推断统计、作图、数据库查询与报告生成；环境依赖为 Python 3.8+ 与 scientific-python 工具集（numpy/pandas/scipy/matplotlib，缺失时自动降级并如实记录）。不适用于图像/PDF 内容重建、非结构化文本任务、深度模型训练、流式或超大规模数据。

**异常处理**：空表、列缺失、类型不符、编码回退、除零、数据库连接失败、库缺失均按协议处置（见 resources/protocol.md 第 8 节）：记录异常、跳过该环节、其余环节继续、状态如实标 partial，绝不静默伪造。

**最小调用示例**：`resources/example/` 提供一组合成演示数据（13 行、注入缺失哨兵/重复/异常值），含 case.json、task.md、规则文件与标注为示例的输出说明；本地实测该示例完整跑通（status=complete、QC 全过）。示例为合成数据，明确不冒充正式案例结果。

## 好效果

**质量增益的机制**（对应题面评分点"质量增益"）：把最容易失真的四个环节固化为确定性规则——(a) 清洗规则外置为 `case_rules.json` 并逐条记账，杜绝静默丢数据；(b) 检验选择由前提检验（Shapiro/Levene）门控，避免在违反正态假设时误用 t 检验/ANOVA；(c) 图型由数据形态决策表选择，避免用柱状图掩盖小样本分布；(d) 报告数字与统计结果同源，回算一致性由 QC 阶段自动对拍。

**效率增益的机制**：一次流水线调用产出全部产物，评测预算（64 请求/900 秒）下每个案例预计 8–12 次请求即可完成"读题→运行→核对→定稿"闭环，避免了基础 Agent 常见的多轮手工写脚本、反复试错与补字段。

**本地验证（合成用例，非正式评测数据）**：流水线在 5 个 v1 合成用例、3 个 v2 形态用例与 5 个 v3 形态用例（富元数据 case.json 的鸢尾花型、两表 join、纯自然语言 SQL + Markdown 可选字段契约、配对检验+卡方、含类别自变量回归）上完成端到端自测；另测空表退化（如实标 partial）、GBK 编码（回退链生效）、"不可填契约字段→partial→补齐后 finalize 恢复 complete"的诚实降级路径与"可选字段缺失不降级"路径，以及 n>5000 的大样本正态性分支。全部用例行数守恒与逐指标重算对拍通过；纯 numpy 统计回退函数与 scipy 结果对拍一致（相对误差 < 1e-9）。本 Skill 不预先包含任何正式案例的答案或输出。

**增益的可验证性**：平台按题面统一用 3 个固定案例对比基础 Agent 与加载本 Skill 的 Agent（白板由平台固定）；复现与核查路径为每个案例 `/app/output/evidence/` 下的输入快照、规则文件、变更日志与 QC 报告——任何数字都可回溯到原始数据行。

**诚实声明**：本文不宣称任何平台评测分数；所有自测均为合成数据上的本地结果。正式效果以平台固定案例的对照评分为准。

## 使用与方法说明（部署者视角）

**GitHub 公开链接**：本作品的公开仓库为 https://github.com/8731030lu/multistep-data-analysis-skill （无需登录即可查看；仓库根目录即本次提交包全部内容）。

1. **依赖**：Python 3.8+；numpy、pandas（可选，缺失时清洗降级）、scipy（可选，统计回退到纯 numpy 实现）、matplotlib（可选，缺失时跳过作图并记录）。
2. **安装**：将本目录整体作为 Skill 安装（评测环境安装到 `/skills/weekly-skill`），`SKILL.md` 位于根目录并带合法 name/description frontmatter。
3. **运行**：见上文调用方式；规则文件 schema 见 `resources/result_schema.json`。
4. **自查方法**：运行后读 `/app/output/run_summary.md`、`evidence/qc_report.json` 与 `evidence/final_validation.json`；对任一数字可用 `evidence/change_log.jsonl`、`evidence/cleaning_changes.csv` 与清洗表逐行复核。
5. **失败处理**：分阶段隔离，单阶段失败不影响其余产物；状态、异常与不确定性在 `result.json` 中如实呈现。
6. **维护信息**：pipeline.py v3 + finalize.py v3；统计与作图决策表集中在 `resources/stats_guide.md` 与 `resources/chart_guide.md`，规则调整不改代码。
