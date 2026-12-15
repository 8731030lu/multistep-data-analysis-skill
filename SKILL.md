---
name: multistep-science-data-analysis
description: >-
  End-to-end auditable workflow for scientific tabular and database analysis: read the
  data dictionary and case contract, import CSV/TSV/Excel/JSON/SQLite, clean missing
  values, outliers, duplicates and units with explicit logged rules, run
  assumption-checked statistics (t / Welch / Mann-Whitney / ANOVA / Kruskal-Wallis with
  post-hoc, correlation, OLS regression), choose figures by data shape, and write a
  traceable report plus result.json. Use whenever a case asks to clean, statistically
  analyze, compare groups, visualize, query a SQLite database, or turn raw research
  tables into a report with reproducible numbers. Not for image-only or PDF-only
  reconstruction, text-only writing, or non-data tasks.
---

# Multistep Scientific Data Analysis

## What this skill guarantees
Every data-changing action is logged with rule, reason and row counts; every number
in the report comes from computed output; every result can be re-run. A deterministic
pipeline (pipeline.py at the root of this skill directory) implements the whole chain.
Your job: run it, verify against the task, close gaps, finalize. Never skip it and
re-derive the pipeline by hand unless the file is genuinely absent.

## Hard limits and budget
64 model requests, 900 seconds, 16384 tokens per reply. Plan <= 12 requests per case:
read case + task + dictionary (1-2), write rules file (0-1), run pipeline (1),
read run_summary.md (1), read qc_report.json / change_log.jsonl (1), gap scripts (2-3),
finalize result.json (1-2), final check (1). Read only heads/summaries of data files;
never paste whole datasets into the prompt. Save a draft result.json early and improve.

## Step 1 — Read the case (1-2 requests)
Read /input/case.json and /input/task.md, plus any data dictionary or interface
document referenced there or present under /input. Extract: case_id, objective,
required analyses, required outputs/output_contract fields, and data file locations.
Do not infer content from filenames. Record which files actually exist (ls -R /input).

## Step 2 — Write the rules file when the task gives explicit instructions
Write /app/work/case_rules.json (schema: resources/result_schema.json, section
"case_rules") for anything the task explicitly requires: missing_tokens (e.g. -999),
per_column missing tokens, dedupe {mode: exact|key|off, keys, keep},
outlier_action (keep|drop|cap), impute {method: median|group_median|constant, group},
unit_conversions {col: {factor, target_unit}}, group_col, measure_cols,
primary_table, statistics, figures, sql_queries, regression {target}.
If unsure, omit: the pipeline applies conservative defaults and reports what it found.

## Step 3 — Run the pipeline (1 request per iteration)
    python3 /skills/weekly-skill/pipeline.py --case /input --work /app/work --out /app/output --rules /app/work/case_rules.json
If that path does not exist, locate it (ls -R /skills/weekly-skill) or copy it from
the skill directory to /app/work and run it from there. If it is absent everywhere,
follow resources/protocol.md and implement the same stages manually. Re-run only after
you changed the rules; never repeat an identical run.

## Step 4 — Review and decide (2-3 requests)
Read /app/output/run_summary.md, then evidence/qc_report.json and
evidence/change_log.jsonl. Confirm every cleaning action is authorized by the task:
deduplication only where the task asks or a real primary key justifies it; outliers
kept unless the task authorizes removal/capping; missing values left as NaN unless the
task orders imputation. Near-duplicate groups the task does not mention stay in the
data with a note. If a decision must change, edit case_rules.json and re-run once.

## Step 5 — Cover task-specific gaps (2-4 requests)
For each requirement the pipeline did not cover (a specific SQL query, join, figure
layout, metric, format conversion), write ONE small script under /app/work
(mkdir -p /app/work; cat > /app/work/gap_N.py <<'EOF' ... EOF; python3 ...), run it,
and merge its outputs into /app/output. Keep the script file as evidence. Every number
you write into report.md or result.json must come from computed output, never memory.

## Step 6 — Finalize /app/output/result.json (1-2 requests)
Write result.json containing at least: case_id (exact value from the case), status
("complete" only if everything required was done; else "partial" or "failed"),
summary (objective, key findings with numbers, limitations), results (cleaning,
statistics, database, figures with paths), evidence (input hashes, rules file, change
log, scripts, QC results, environment), uncertainty, anomalies, change_log, plus every
field of the case's output_contract. If the contract lists fields the pipeline schema
lacks, add them at the top level. Verify with: python3 -c "import json;
json.load(open('/app/output/result.json'))". Keep all pipeline outputs in place.

## Step 7 — Final check (1 request)
ls -R /app/output; confirm result.json parses, every referenced figure/data file
exists, key numbers in report.md match statistics.json, status is honest, and no
required deliverable is missing. Report the status in your final message.

## Statistical test choice (use exactly these rules)
- Compare 2 groups: Shapiro-Wilk per group (n>=3) and Levene. All normal and
  homogeneous -> Student t; heterogeneous variances -> Welch t; any group non-normal
  -> Mann-Whitney U. Report test name, statistic, df, p, effect size (Cohen's d or
  rank-biserial), 95% CI per group, n per group, and the assumption results.
- Compare >= 3 groups: all normal and homogeneous -> one-way ANOVA + Tukey HSD; else
  Kruskal-Wallis + Dunn with Bonferroni. Report eta^2. State the choice rule.
- Correlation: Pearson + Spearman, with r, p, n (pairwise complete cases).
- Regression: OLS with intercept; report coefficients with SE and p, R^2, RMSE, MAE,
  n used; 70/30 holdout (fixed seed) when n >= 80 and prediction is requested.
- Multiple comparisons: always apply and name the correction. Alpha = 0.05.
- Missing data: complete-case analysis with n reported; no silent imputation.

## Chart choice (use exactly these rules)
Compare groups -> box plot + individual points overlaid (never bars alone hiding
distributions). Relationship -> scatter (fit line only if requested). Distribution ->
histogram + density. Trend over time -> line with markers. Correlation matrix ->
annotated heatmap. Every figure: axis labels with units, n in caption, test result in
caption when relevant, >= 150 dpi PNG, plus a caption .txt citing variables and method.

## Honesty and failure handling
- Never fabricate data, results, package versions, or benchmark scores.
- Missing values stay missing unless the task orders imputation; sentinel codes are
  converted only when the task or dictionary authorizes it.
- Record anomalies explicitly (empty table, missing column, type mismatch, encoding
  fallback, DB connection failure, permission error) in result.json anomalies and in
  the report; state what could and could not be done.
- If one stage fails, keep all other stages' outputs and mark status partial. A
  partial result that names its limits beats a silent full result.
- The example directory ships synthetic demonstration data only; never hard-code its
  numbers into case outputs.
