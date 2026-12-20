---
name: multistep-science-data-analysis
description: >-
  Auditable end-to-end workflow for scientific tabular and SQLite data analysis:
  import, rule-logged cleaning with cell-level provenance, assumption-checked
  statistics, chart selection, SQLite queries, and a contract-checked report plus
  result.json. Use for any task that cleans, compares, models, visualizes, or
  queries research data and must return reproducible numbers and evidence.
---

# Multistep Scientific Data Analysis (v3)

One deterministic pipeline does the analysis; you read the case, run two commands,
confirm decisions, close gaps, and finalize. Do not hand-write the whole chain
unless the pipeline file is genuinely absent (then follow resources/protocol.md).

## Commands (in the runtime the skill directory is /skills/weekly-skill)
- pipeline: `python3 /skills/weekly-skill/pipeline.py --case /input --work /app/work --out /app/output [--rules /app/work/case_rules.json]`
- finalize: `python3 /skills/weekly-skill/finalize.py --case /input --out /app/output`

If `/skills/weekly-skill/pipeline.py` is missing, locate it (`ls -R /skills`) and use its absolute path.

## Non-negotiable loop (budget <= 12 requests per case)
1. READ: `/input/case.json`, `/input/task.md`, and any data dictionary / output-contract / interface file under `/input` (`ls -R /input`). Note the exact `case_id` and every required output field (fields marked optional are optional).
2. RULES (only if the task explicitly demands non-default handling): write `/app/work/case_rules.json` (schema in resources/result_schema.json). Keys: missing_tokens, dedupe {mode, keys, keep}, outlier_action (keep|drop|cap), impute {method, group}, unit_conversions, group_col, measure_cols, primary_table, joins [{left, right, left_on, right_on, how}], paired {col_a, col_b}, categorical_pairs [[a, b]], regression {target, encode_categorical, categorical_features}, figures, sql_queries. Omit anything the task does not demand — conservative defaults apply and are logged.
3. RUN pipeline (command 1). Outputs: result.json, report.md, run_summary.md, statistics.json, data/*_cleaned.csv, figures/, database/, evidence/.
4. CHECK: read `/app/output/run_summary.md`. Resolve every "NEEDS YOUR DECISION" item (edit case_rules.json, re-run pipeline once). Confirm each cleaning action is authorized: duplicates removed only when the task asks; outliers kept unless authorized; missing values stay NaN unless imputation is ordered. Check any join that was auto-executed matches the task's key.
5. GAP-FILL: for each task requirement not covered (specific SQL, join, figure, metric), write ONE small script `/app/work/gap_N.py`, run it, merge its output into report.md and result.json. Keep the script as evidence. Numbers must come from computed output.
6. FINALIZE (command 2): reads only explicit contract containers in case.json and separate contract/interface files (bullet/table field definitions inside contract sections), fills aliases from computed outputs, validates, writes `evidence/final_validation.json`. If it lists missing fields, fill them in `/app/output/result.json` with computed values (or a gap script) and re-run finalize until `missing` is empty. Never invent a value to silence a missing field — record the limitation and keep status `partial`.
7. FINAL CHECK: `python3 -c "import json; json.load(open('/app/output/result.json'))"`; confirm report.md numbers match statistics.json (report section 10 lists number -> path provenance); state the final status in your reply.

## What the pipeline computes (details in resources/)
- Multi-table: scans every cleaned table for shared-key candidates (same/normalized column names, overlapping values) -> `evidence/table_links.json`; executes rules.joins or one conservative auto-join (task mentions join/merge/关联/合并, overlap >= 0.6, unique key) and analyzes the joined table; join summary in results.data_joins.
- Cleaning: encoding fallback (utf-8 / gb18030 / latin-1), delimiter sniff, missing tokens and sentinel codes (-999, 9999, ...) to NaN only when authorized, exact/key dedupe only when authorized, near-duplicates reported, outlier flags by IQR(1.5) and MAD(3.5) agreement (single rule when only one is defined; zero-IQR columns handled), kept by default, imputation only when authorized, unit conversion into a new column. Every change is logged in `evidence/change_log.jsonl` and cell-by-cell in `evidence/cleaning_changes.csv`; cleaned tables keep `_row_id` and `_flag_outlier_<col>` columns; `evidence/field_mapping.csv` lists column roles and units.
- Statistics: descriptive stats with 95% CI; group comparison gated by normality + Levene (Shapiro-Wilk for n <= 5000, skew/kurtosis thresholds for larger n; Student t / Welch t / Mann-Whitney U; ANOVA+Tukey or Kruskal-Wallis+Dunn-Bonferroni), every task-named measure compared with Benjamini-Hochberg correction and a secondary test reported for robustness; paired t / Wilcoxon signed-rank; chi-square / Fisher exact with Cramer's V; Pearson + Spearman; OLS with coefficients, SE, 95% CI, p, R2, RMSE, MAE, 70/30 holdout (n >= 80), one-hot categorical predictors when requested, and residual diagnostics (Shapiro on residuals, Breusch-Pagan, VIF) -> `results.statistics.regression.assumption_checks`, residuals in `evidence/regression_residuals.csv`.
- Sensitivity: when outlier flags exist, the primary comparison and regression are repeated without flagged rows -> `results.statistics.sensitivity`.
- Figures: per-measure box+points for group comparison, scatter with fit for relationships/regression, residual plot for regression, histogram for distributions, line for trends, annotated heatmap for many-variable correlation; every caption carries units, n and the test result. 150 dpi PNG.
- SQLite: read-only introspection of tables/schema/distinct counts/row counts/sample rows; executes SQL from case_rules.json or fenced ```sql blocks AND auto-generates read-only SELECTs for prose intents (average/mean by group, counts, top-N, distinct, sum); writes query CSVs; failures recorded. If the case has only a SQLite database, its largest table is loaded as the analysis table.
- Report: `report.md` follows the task language (Chinese/English), rounds numbers to ~4 significant digits, uses Markdown tables, and draws every number from the same computed dicts as result.json; section 10 maps each headline number to its result.json path.

## Honesty rules
- Never fabricate data, numbers, package versions, or scores.
- A stage failure is recorded in `anomalies` and the run continues; status becomes `partial`, not hidden.
- If a required contract field cannot be computed, leave it null, list it in `anomalies`, and keep status `partial`. Optional contract fields may stay null without changing status.
- `resources/example` is synthetic demonstration data: never copy its numbers into a real case.
