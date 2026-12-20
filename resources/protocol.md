# Multistep Data Analysis — Full Operating Protocol (v3)

Reference used by the skill when more detail is needed than SKILL.md carries.
`pipeline.py` implements every stage below; `finalize.py` closes the output
contract. Use this document to understand outputs, extend the pipeline, or
re-implement a stage manually if a script is unavailable in the runtime.

## 1. Input inventory

At execution time the case lives in /input: case.json, task.md, and the material
files (CSV/TSV/Excel/JSON/SQLite), possibly with a data dictionary and an
output-contract or interface document. The pipeline walks /input recursively and
classifies files by extension and content (SQLite verified by header bytes, never
by file name). Every input file hash (sha256) is recorded in evidence.

## 2. Import rules

- Encodings tried in order: utf-8-sig, utf-8, gb18030, latin-1; chosen encoding recorded.
- CSV/TSV delimiter sniffed from the first 4 KB; separators , ; \t | supported.
- All columns are read as strings first so missing-value tokens are counted BEFORE
  numeric coercion; a column becomes numeric when >= 80% of non-missing cells parse.
- Excel requires pandas + openpyxl; unavailable -> failure recorded, not faked.
- JSON data files load as records; config-like JSON (name contains rule, config,
  contract, schema, meta, interface) is skipped as data.
- Multiple data files are all cleaned; statistics run on the primary table
  (rules.primary_table or the largest table).

## 3. Cleaning rules and provenance (all logged)

- Missing tokens -> NaN: "", NA, N/A, NaN, null, None, -, --, ND, #N/A and Chinese
  equivalents, plus rules.missing_tokens and dictionary missing codes when the task
  mentions missing values.
- Sentinel numeric codes (-999, 9999, -99, ...) are flagged; converted to NaN only
  when the task mentions missing values or rules authorize it.
- Exact duplicates: reported always; removed (keep first) only when the task asks
  for deduplication. Key dedupe: mode=key with keys + keep. Near duplicates after
  case/whitespace/full-width normalization are reported only.
- Outliers: robust flags on numeric columns with > 8 observations and > 10
  distinct values. With both fences defined, a cell is flagged only when it
  exceeds IQR 1.5 AND MAD 3.5 (modified z > 3.5) — agreement of two robust rules
  avoids over-flagging skewed/zero-inflated columns; when only one rule is
  defined (e.g. MAD = 0 or IQR = 0) that rule alone applies. Default action
  keep + flag; rules may choose drop or cap (cap uses IQR bounds when IQR > 0).
- Imputation only when rules order median / group_median / constant.
- Unit conversion only via rules {col: {factor, target_unit}} -> new column
  <col>_<target>, original column preserved.
- Provenance written by the pipeline:
  - data/<name>_cleaned.csv keeps `_row_id` (1-based original row number) and
    `_flag_outlier_<col>` (0/1) columns for flagged columns;
  - data/<left>_joined_<right>.csv  joined analysis table when a join ran;
  - evidence/case_rules.json      rules actually used;
  - evidence/change_log.jsonl     one entry per action (rule, reason, counts, row ids);
  - evidence/cleaning_changes.csv cell-level ledger: table,row_id,column,original,
    cleaned,rule_id,reason (missing tokens, sentinels, imputation, winsorizing);
  - evidence/field_mapping.csv    table,column,role(id/group/measure/other),dtype,
    unit,dictionary_description,outlier_flag_column;
  - evidence/table_links.json     cross-table key candidates (overlap, uniqueness,
    suggested cardinality) and executed joins;
  - evidence/regression_residuals.csv  fitted values vs residuals for the OLS model;
  - evidence/task_analysis.json   language, task keyword mentions, column-role design,
    contract fields seen.
- Row conservation is checked: raw rows - dropped rows = cleaned rows.

## 3b. Multi-table alignment and joins

- After cleaning, every pair of tables is scanned for shared-key candidates:
  column names that match exactly or after normalization (case, separators,
  trailing id/key/code/no/num stripped), non-float columns, with overlapping
  value sets. Each candidate records overlap_ratio (fraction of left keys found
  in right), Jaccard, key uniqueness and suggested cardinality (one_to_one,
  many_to_one, one_to_many, many_to_many).
- Joins execute when rules.joins lists {left,right,left_on,right_on,how} (explicit),
  or automatically when the task mentions join/merge/combine/关联/合并 AND a
  candidate touches the primary table with overlap >= 0.6 and a unique right key
  (left join). Key dtype mismatches are coerced to stripped strings for matching.
- When a join runs, its result becomes the analysis table for statistics and
  figures; new columns are listed in results.data_joins; rows_result and
  rows_matched are recorded. Everything else (cleaning reports, QC) still refers
  to the original tables.

## 4. Task-to-design derivation

- Columns whose names appear in task.md (exact token or underscore->space) are
  "mentioned". Mentioned categorical columns win the group_col choice; otherwise
  categorical beats low-cardinality numeric. ID-like columns are excluded.
- Measures: rules.measure_cols > mentioned numeric columns > all numeric
  candidates. The group column is never a measure. When several measures are
  compared, each gets its own test and Benjamini-Hochberg q values (p_bh).
- Regression target: rules.regression.target > column named near predict/regress/
  预测/回归/拟合 in the task > mentioned numeric > name heuristic > last numeric.
- Any residual ambiguity is written to run_summary.md under "NEEDS YOUR DECISION"
  and to result.uncertainty, so the agent can confirm in one step.

## 5. Statistics

Descriptive: n, missing, mean, sd, median, Q1, Q3, min, max, 95% CI (t-based).
Group comparison: normality is checked with Shapiro-Wilk for n <= 5000; for
larger samples (where Shapiro rejects trivial deviations) |skew| <= 1 and
|excess kurtosis| <= 2 are used. Levene (median-centered) tests homoscedasticity.
Decision table for group comparison (alpha = 0.05):
| Design | Checks | Test | Post-hoc |
|-|-|-|-|
| 2 groups normal + homoscedastic | normality, Levene | Student t | — |
| 2 groups normal, heteroscedastic | as above | Welch t | — |
| 2 groups, any non-normal | normality | Mann-Whitney U | — |
| >=3 groups normal + homoscedastic | normality, Levene | one-way ANOVA | Tukey HSD |
| >=3 groups otherwise | — | Kruskal-Wallis | Dunn + Bonferroni |
Every comparison also reports a secondary test (the parametric/non-parametric
counterpart) under `sensitivity` so the reader can judge robustness.
Effect sizes: Cohen's d, rank-biserial r, eta-squared (ANOVA), epsilon-squared
(Kruskal-Wallis). Paired designs (task mentions paired/before-after/配对 or
rules.paired {col_a,col_b}): differences are checked for normality, then paired t
(Cohen's dz) or Wilcoxon signed-rank (rank-biserial). Categorical association
(task mentions chi-square/Fisher/association between/卡方 or
rules.categorical_pairs [[a,b]]): Pearson chi-square (Cramer's V); 2x2 tables
with an expected count < 5 use Fisher exact two-sided (computed from the
hypergeometric distribution) and report both.
Correlation: Pearson + Spearman with p and pairwise n. Regression: OLS with
intercept and one-hot categorical predictors when requested
(regression.encode_categorical or task mentions one-hot/dummy/分类变量);
coefficients, SE, 95% CI, p, R2, RMSE, MAE, n; residual diagnostics
(Shapiro/skew-kurtosis on residuals, Breusch-Pagan LM test, VIF per feature);
70/30 holdout (fixed seed) when n >= 80; residuals written to
evidence/regression_residuals.csv for the residual figure.
Outlier sensitivity: when any `_flag_outlier_*` column has flagged rows, the
first comparison and the regression are repeated without those rows and stored
under `results.statistics.sensitivity` (plus a report table).
Scipy is used when available; numpy-only fallbacks implement the same formulas.

## 6. Figures and SQLite

- Figures decided from the task + data shape: compare_groups (box + points) for
  every compared measure, scatter with fit line for regression/relationships,
  residual plot for regression, histogram, line, annotated heatmap. Each figure:
  figures/figNN_<type>.png (150 dpi) + .caption.txt with variables, n and test
  result.
- SQLite: read-only connection, tables + PRAGMA table_info + distinct counts +
  row counts + 5-row samples; SQL from rules.sql_queries and fenced ```sql blocks;
  if the task states query intent in prose (average/mean by group, count, top-N,
  min/max, distinct, sum) read-only SELECTs are generated from the schema (never
  from user-supplied identifiers that do not exist); results to
  database/<db>_qN.csv with an `auto_generated` flag; failures recorded as
  anomalies. If a case has no tabular file but has a SQLite database, the largest
  table is read into a DataFrame and analyzed (cleaning/statistics/figures).

## 7. Report, result.json, finalize

report.md sections: objective, data inventory, cleaning summary, statistical
results (Markdown tables, ~4 significant digits), figures, database results,
quality checks, anomalies/limitations, reproducibility, and (appended by finalize)
the contract checklist. Language follows the task (Chinese or English).

result.json minimum: case_id, status, summary{objective,key_findings,limitations},
results{cleaning,statistics,database,figures,report}, evidence{inputs,rules,
change_log,cleaning_changes,qc,environment,pipeline}, uncertainty, anomalies,
change_log, contract_checklist. Every field named by the case's output_contract is
placed at the top level.

finalize.py (v3, conservative contract discovery):
1. case.json: reads ONLY explicit contract containers (output_contract, contract,
   result_fields, required_fields, output_fields, expected_output/expected_outputs,
   deliverables, output_contract_fields, outputs, fields, required). Top-level
   metadata (difficulty, materials, scoring, dataset, constraints, rubric, notes)
   is NEVER treated as an output field. Only when no container exists at all are
   top-level keys in the output vocabulary (status, summary, results, evidence,
   anomalies, cleaned_data, figures, statistics, report, ...) used.
2. separate contract/interface/deliverables files: a JSON contract lists fields as
   keys (or inside a wrapper); a markdown/text contract is parsed only inside
   contract-like sections, accepting `- field: desc`, `- `field``, `field: desc`
   and table rows — arbitrary inline backticked words are ignored and a stopword
   list blocks sentence bullets. A field marked optional/可选 is optional.
3. fills missing top-level fields from computed outputs via exact names,
   normalized names, results keys, statistics keys and root/substring aliases
   (cleaned* -> cleaned CSV, fig/plot/chart -> figures, sql/database -> database
   results, join -> data_joins, ...);
4. validates: case_id matches, report exists, figure and referenced paths exist,
   REQUIRED contract fields non-null; writes evidence/final_validation.json and
   appends the contract checklist to report.md under the next free section number;
5. status stays honest: unresolved required fields -> status partial + one
   contract anomaly; unresolved optional fields are recorded in
   final_validation.json (missing_optional) but never change status.

## 8. Outputs layout

    /app/output/
      result.json              contract-complete structured result
      report.md                bilingual report with programmatic numbers + checklist
      run_summary.md           short summary + NEEDS YOUR DECISION items + next steps
      statistics.json          all computed statistics
      data/<name>_cleaned.csv  cleaned tables (_row_id, outlier flags preserved)
      data/<left>_joined_<right>.csv  joined analysis table when a join ran
      figures/figNN_<type>.png (+ .caption.txt)
      database/<db>_qN.csv     SQL query results
      evidence/
        input_snapshot.json    files found, dictionary, task keywords
        task_analysis.json     language, mentions, column-role design, contract fields
        cleaning_rules.json    rules actually used
        change_log.jsonl       action-level log (rule, reason, counts, row ids)
        cleaning_changes.csv   cell-level provenance (row_id, original, cleaned, rule)
        field_mapping.csv      column roles, dtype, unit, dictionary description
        table_links.json       cross-table key candidates and executed joins
        regression_residuals.csv  fitted vs residual for the OLS model
        environment.json       python/library versions, seed, timestamps
        qc_report.json         QC checks and pass/fail
        final_validation.json  contract validation (written by finalize.py)
        run_log.txt            stage statuses and anomalies

## 9. Degenerate inputs — required behavior

| Situation | Behavior |
|-|-|
| Empty table (0 rows) | anomaly recorded; other stages continue; status partial |
| Empty /input or no data files | result.json still written, status partial, limits named |
| Only a SQLite database (no CSV) | largest table read into the analysis table; statistics and figures still run |
| Missing column referenced by rules | anomaly recorded; that rule skipped; others applied |
| Mixed-type / non-numeric measure | comparison skipped with anomaly; descriptive on valid columns |
| Undecodable file | encoding fallbacks exhausted -> anomaly; file excluded with note |
| SQLite connect/query failure | error recorded per query; other queries still run |
| Missing library | capability flags degrade; failures recorded, not faked |
| Unfillable contract field | left null, listed in final_validation.json missing, status partial |

## 10. Gap-filling scripts

    cat > /app/work/gap_N.py <<'EOF'
    # read cleaned CSV from /app/output/data/; compute; write results
    EOF
    python3 /app/work/gap_N.py
Keep the script and reference it in result.json (evidence or the contract field
it produces). Use numpy/pandas/scipy/matplotlib or the standard library.

## 11. Finalization checklist

- [ ] result.json parses; case_id equals the case's id exactly
- [ ] finalize.py reports missing = [] (or status partial with the gap named)
- [ ] every output_contract field present and non-null
- [ ] every referenced artifact exists on disk
- [ ] report.md numbers match statistics.json / database query files
- [ ] change_log.jsonl and cleaning_changes.csv explain every data change
- [ ] anomalies list every failure, unknown, or skipped requirement
- [ ] no credentials, no fabricated data, no fabricated versions
