# Multistep Data Analysis — Full Operating Protocol

Reference for the agent when more detail is needed than SKILL.md carries. The
deterministic pipeline (pipeline.py) already implements every stage below; use this
document to understand its outputs, to extend it, or to re-implement stages manually
if the script is unavailable in the runtime.

## 1. Input inventory

At execution time the case lives in /input: case.json, task.md, and the material
files (CSV/TSV/Excel/JSON/SQLite) plus possibly a data dictionary. The pipeline
walks /input recursively and classifies files by extension and content. Actual file
content is the source of truth: verify a file is really SQLite by its header bytes,
never by its name.

## 2. Import rules

- Encodings tried in order: utf-8-sig, utf-8, gb18030, latin-1; the chosen encoding
  is recorded in evidence.
- CSV/TSV delimiter sniffed from the first 4 KB; separators , ; \t | supported.
- All columns are first read as strings so that missing-value tokens are counted
  BEFORE numeric coercion; numeric coercion is applied per column when >= 80% of
  non-missing cells parse as numbers.
- Excel requires pandas + openpyxl; if unavailable, the failure is recorded, not
  faked.
- JSON data files are loaded as records; config-like JSON (name contains rule,
  config, contract, schema, meta) is skipped as data.

## 3. Cleaning rules (defaults, all logged)

- Missing tokens mapped to NaN: "", "NA", "N/A", "NaN", "null", "NULL", "None",
  "-", "--", "ND", "#N/A", Chinese equivalents. Custom tokens come from
  case_rules.json or the data dictionary.
- Sentinel numeric codes (-999, 9999, -99, ...) are flagged; they are converted to
  NaN only when the task mentions missing values (and pipeline default
  convert_sentinels=true) or the rules/dictionary name them. Otherwise they are kept
  and reported.
- Exact duplicates: reported always; removed (keep first) only when the task asks
  for deduplication. Key-based dedupe: mode=key with keys and keep=first|last.
  Near duplicates (after case/whitespace/full-width normalization) are reported only.
- Outliers: IQR 1.5 and MAD 3.5 flags, computed on numeric columns with > 8
  observations and > 10 distinct values. Default action: keep + flag. Rules may
  choose drop or cap (winsorize at IQR bounds). Every action records rows affected.
- Imputation: never automatic. Only median / group-median / constant when the task
  or rules order it; the rule, method and filled counts are logged.
- Unit conversion: only via rules {col: {factor, target_unit}}; a new column
  <col>_<unit> is created, the original is preserved, the mapping is logged.
- Every cleaning step records rows_before/rows_after and the surviving row count is
  verified by the QC stage (row conservation check).

## 4. Statistics stage

Operates on the primary table (largest, or rules.primary_table). Column roles:
- group_col: explicit rules value, else the categorical/numeric column with 2-12
  (numeric) or 2-20 (categorical) unique values that is not an ID column.
- measure_cols: explicit rules value, else numeric non-ID columns.
- ID columns are detected by name pattern (id/idx/no/编号/序号) or by being unique
  and monotonic; they are excluded from measures.

Assumption checks recorded per comparison: Shapiro-Wilk per group, Levene (median
centered). Test selection and post-hoc follow the decision table in stats_guide.md.
All p-values, effect sizes and CIs are computed by code; scipy is used when present
with numpy-only fallbacks of the same formulas.

## 5. Figures stage

Chart type chosen by the rules table in chart_guide.md, driven by task keywords and
explicit rules.figures entries. Outputs: figures/figNN_<type>.png (150 dpi) plus a
caption .txt per figure. Figure metadata (variables, n, method) is recorded in
result.json results.figures.

## 6. SQLite stage

For each database file: read-only connection, list tables and PRAGMA table_info,
row counts, 5-row samples. Queries come from rules.sql_queries and from fenced SQL
blocks in task.md; results are written to database/<db>_qN.csv and summarized in
result.json. Connection and query failures are recorded as anomalies and also
reported in the result — never hidden.

## 7. Outputs layout (written by the pipeline)

    /app/output/
      result.json                  assembled contract (case_id + status + ...)
      report.md                    report with programmatically inserted numbers
      run_summary.md               short summary for the agent to review
      statistics.json              all computed statistics
      data/<name>_cleaned.csv      cleaned tables
      figures/figNN_<type>.png     figures + .caption.txt
      database/<db>_qN.csv         query results
      evidence/
        input_snapshot.json        files found, dictionary, task keywords
        cleaning_rules.json        the rules the run actually used
        change_log.jsonl           every data-changing action with reason and counts
        environment.json           python/library versions, seed, timestamps
        qc_report.json             QC checks and pass/fail
        run_log.txt                stage statuses and anomalies

## 8. Degenerate inputs — required behavior

| Situation | Behavior |
|-|-|
| Empty table (0 rows) | recorded as anomaly; other stages continue; status partial |
| Empty /input or no data files | result.json still written, status partial, limits named |
| Missing column referenced by rules | anomaly recorded; that rule skipped; other rules applied |
| Mixed-type / non-numeric measure column | comparison skipped with anomaly; descriptive stats on valid columns only |
| Undecodable file | encoding fallbacks exhausted -> anomaly; file excluded with note |
| SQLite connect/query failure | error recorded per query; other queries still run |
| Missing library (pandas/scipy/matplotlib) | capability flags degrade gracefully; failures recorded, not faked |

## 9. Gap-filling scripts (write one per gap, keep as evidence)

Pattern:
    cat > /app/work/gap_N.py <<'EOF'
    <imports; read cleaned CSV from /app/output/data/; compute; write results>
    EOF
    python3 /app/work/gap_N.py
Keep the script in /app/work and reference it in result.json evidence.scripts.
Use only libraries from the scientific-python toolset (numpy, pandas, scipy,
matplotlib) or the Python standard library (sqlite3, csv, json, statistics, math).

## 10. Finalization checklist

- [ ] result.json parses; case_id equals the case's id exactly
- [ ] status honest: complete only if all task requirements were executed
- [ ] every output_contract field present (copy the contract's field names)
- [ ] every referenced artifact exists on disk
- [ ] report.md numbers match statistics.json / database query files
- [ ] change_log.jsonl explains every data change; nothing dropped silently
- [ ] anomalies list every failure, unknown, or skipped requirement
- [ ] no credentials, no fabricated data, no fabricated versions
