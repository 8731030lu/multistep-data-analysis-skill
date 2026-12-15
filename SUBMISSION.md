# SUBMISSION — 多步骤科研数据分析 Skill

## 好任务

科研人员交给 Agent 的往往不是一道干净的编程题，而是一批原始表格加一句需求：缺失值和重复记录怎么处理、几个分组有没有差异、该画什么图、最后要一份能放进组会材料的说明。这类任务是一串相互依赖的多步骤编排——导入、清洗、统计、作图、报告，任何一步口径走偏，后面的数字和图形整体失真。现有 Agent 的常见失败是：只给一段通用脚本而不读数据字典；缺失值按列均值一填了事；异常值和近似重复静默残留；报告里的数字与结果表对不上；失败后无法定位，只能从头再来。结果是结论难以进入真实科研流程，科研人员仍要自己重做一遍。

本作品解决的核心问题：**让一条真实的多步骤数据分析链在同一环境里串通，并且每一步都可复核**——给出结果的同时保留计算依据。这与题面"给出结果，也保留计算依据"的要求一致，聚焦题面五个突破方向中的清洗与异常处理、统计分析与假设校验、可视化与图表选型、报告生成与数字回填，并覆盖数据导入与字段对齐和数据库查询。

## 好作品

本作品是一个可被 Agent 加载的 Skill（`SKILL.md` + 确定性流水线 `pipeline.py` + 方法指南与模板资源）。

**核心设计**：把"导入 → 清洗 → 统计 → 作图 → 报告 → result.json → 质量自检"整条链做成一个确定性、可重复执行的流水线。Agent 的职责从"重写分析代码"变成"读题、写规则、跑流水线、核对、补缺口、定稿"，一次运行产出全部可复核产物，显著降低请求数与出错面。

**关键流程**（详见 SKILL.md 与 resources/protocol.md）：

1. **读取与盘点**：读 `/input/case.json`、`task.md` 与数据字典；递归发现 CSV/TSV/Excel/JSON/SQLite 文件；记录原始文件 SHA-256。
2. **导入与字段对齐**：编码回退链（utf-8/gb18030/latin-1）、分隔符嗅探、全列先按字符串读入以保证缺失码计数无遗漏、逐列数值强制转换并记录失败值。
3. **清洗（规则先行、全程记账）**：缺失码（含 -999/9999 等哨兵值）仅在任务或字典授权时转 NaN；完全重复仅在任务要求去重时删除（保留首条）；近似重复（大小写/空白/全半角归一后）只报告不删除；异常值按 IQR(1.5)∪MAD(3.5) 标记、默认保留；填补仅在中位数/分组中位数/常数被明确授权时执行；单位换算只生成新列、保留原列。每一步写入 `change_log.jsonl`（规则、理由、影响行数）。
4. **统计与假设校验**：比较两组——Shapiro 正态 + Levene 方差齐性 → Student t / Welch t / Mann-Whitney U；多组——ANOVA+Tukey 或 Kruskal-Wallis+Dunn(Bonferroni)；相关 Pearson+Spearman；回归 OLS（系数 SE、p、R²、RMSE、MAE，n≥80 且任务要求预测时做 70/30 留出验证）。每次检验记录前提检验结果、效应量（Cohen's d / η² / rank-biserial）与 95% CI。
5. **可视化**：按数据形态选图（组间比较→箱线+散点叠加；关系→散点；分布→直方+密度；趋势→折线；多变量→带 r 标注的相关热图）；每图带变量、单位、n 与检验结果的 caption.txt，150 dpi PNG。
6. **数据库查询**：SQLite 只读连接，列出表与 schema、行数与样本，执行任务或规则中的 SQL，查询结果写 CSV，查询失败如实记录。
7. **报告与数字回填**：`report.md` 全部数字由计算结果程序化写入；`statistics.json` 与报告同源；`result.json` 携带 case_id、状态、主结果、证据定位、不确定性与异常说明，并逐项回填题面 output_contract 字段。
8. **质量自检**：行数守恒、从清洗表重算头条数字对拍、图形文件存在性、result.json 可解析且含 case_id，全部写入 `qc_report.json`。

**输入输出**：输入为 `/input` 下的 case.json、task.md 与数据文件（可选 `/app/work/case_rules.json` 规则覆盖）；输出为 `/app/output` 下的一组产物：`result.json`、`report.md`、`run_summary.md`、`statistics.json`、`data/*_cleaned.csv`、`figures/*.png(+caption)`、`database/*_qN.csv`、`evidence/`（快照、规则、变更日志、环境、QC）。

**调用方式**：

```
python3 /skills/weekly-skill/pipeline.py --case /input --work /app/work --out /app/output [--rules /app/work/case_rules.json]
```

**适用条件与边界**：适用于表格型科研数据（CSV/TSV/Excel/JSON/SQLite，行数 ≤ 约 10 万）的清洗、描述与推断统计、作图、数据库查询与报告生成；环境依赖为 Python 3.8+ 与 scientific-python 工具集（numpy/pandas/scipy/matplotlib，缺失时自动降级并如实记录）。不适用于图像/PDF 内容重建、非结构化文本任务、深度模型训练、流式或超大规模数据。

**异常处理**：空表、列缺失、类型不符、编码回退、除零、数据库连接失败、库缺失均按协议处置（见 resources/protocol.md 第 8 节）：记录异常、跳过该环节、其余环节继续、状态如实标 partial，绝不静默伪造。

**最小调用示例**：`resources/example/` 提供一组合成演示数据（13 行、注入缺失哨兵/重复/异常值），含 case.json、task.md、规则文件与标注为示例的输出说明；本地实测该示例完整跑通（status=complete、QC 全过）。示例为合成数据，明确不冒充正式案例结果。

## 好效果

**质量增益的机制**（对应题面评分点"质量增益"）：把最容易失真的四个环节固化为确定性规则——(a) 清洗规则外置为 `case_rules.json` 并逐条记账，杜绝静默丢数据；(b) 检验选择由前提检验（Shapiro/Levene）门控，避免在违反正态假设时误用 t 检验/ANOVA；(c) 图型由数据形态决策表选择，避免用柱状图掩盖小样本分布；(d) 报告数字与统计结果同源，回算一致性由 QC 阶段自动对拍。

**效率增益的机制**：一次流水线调用产出全部产物，评测预算（64 请求/900 秒）下每个案例预计 8–12 次请求即可完成"读题→运行→核对→定稿"闭环，避免了基础 Agent 常见的多轮手工写脚本、反复试错与补字段。

**本地验证（合成用例，非正式评测数据）**：流水线在 5 个本地合成用例上完成端到端自测——混凝土型回归案例（缺失哨兵/重复行/异常值 + OLS 预测 + 散点图）、鸢尾花型三组比较案例（Shapiro/Levene 门控 → ANOVA + Tukey、η²、箱线+散点）、酒型 SQLite 查询+比较案例、空表退化案例（如实标 partial 并记录异常）、GBK 编码案例（编码回退链生效）。全部用例行数守恒与重算对拍通过；纯 numpy 统计回退函数与 scipy 结果对拍一致（相对误差 < 1e-9）。本 Skill 不预先包含任何正式案例的答案或输出。

**增益的可验证性**：平台按题面统一用 3 个固定案例对比基础 Agent 与加载本 Skill 的 Agent（白板由平台固定）；复现与核查路径为每个案例 `/app/output/evidence/` 下的输入快照、规则文件、变更日志与 QC 报告——任何数字都可回溯到原始数据行。

**诚实声明**：本文不宣称任何平台评测分数；所有自测均为合成数据上的本地结果。正式效果以平台固定案例的对照评分为准。

## 使用与方法说明（部署者视角）

**GitHub 公开链接**：本作品的公开仓库为 https://github.com/8731030lu/multistep-data-analysis-skill （无需登录即可查看；仓库根目录即本次提交包全部内容）。

1. **依赖**：Python 3.8+；numpy、pandas（可选，缺失时清洗降级）、scipy（可选，统计回退到纯 numpy 实现）、matplotlib（可选，缺失时跳过作图并记录）。
2. **安装**：将本目录整体作为 Skill 安装（评测环境安装到 `/skills/weekly-skill`），`SKILL.md` 位于根目录并带合法 name/description frontmatter。
3. **运行**：见上文调用方式；规则文件 schema 见 `resources/result_schema.json`。
4. **自查方法**：运行后读 `/app/output/run_summary.md` 与 `evidence/qc_report.json`；对任一数字可用 `evidence/change_log.jsonl` 与清洗表逐行复核。
5. **失败处理**：分阶段隔离，单阶段失败不影响其余产物；状态、异常与不确定性在 `result.json` 中如实呈现。
6. **维护信息**：pipeline.py v1；统计与作图决策表集中在 `resources/stats_guide.md` 与 `resources/chart_guide.md`，规则调整不改代码。
