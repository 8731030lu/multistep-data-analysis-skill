# Changelog

## v2.1 — 2026-12-25

Minimal-revision candidate rebuilt from the v2 baseline (platform best score
76.67/100, attempt 172175) after v3 (attempt 173326) scored 72.67. Keeps v2's
default pipeline outputs and report volume unchanged; folds in only verified
fixes that do not alter v2 core results:

- `resources/result_schema.json`: fixed the invalid JSON placeholder (`[...]`
  in the `figures.columns` example); the file now parses as valid JSON.
- `finalize.py`: keeps v2 permissive contract discovery; adds parsing of fenced
  ```json / ```yaml contract blocks, `required` / `optional` (and JSON-Schema
  `properties`) grouping with optional fields marked required=false, aliases
  `tables` / `data` / `datasets` / `dataset` / `cleaned_dataset_path` /
  `key_figures` / `analysis_report` / `sql_query_results`, normalized-key
  alias lookup, and optional-missing reporting. Missing required fields still
  drive status to `partial`; missing optional fields no longer do.
- `pipeline.py`: regression target inference gains a fuzzy token-overlap
  fallback between the phrase after a predict/regress keyword and normalized
  column-name tokens (fixes long real names such as "Concrete compressive
  strength(MPa, megapascals)"); column-name heuristic runs before the
  mentioned-column fallback. Outlier detection skips constant columns
  (IQR=0 and MAD=0) and keeps v2's union rule otherwise. Default statistics,
  figures and report length are unchanged from v2.
- Version labels updated to v2.1.

Not included (deliberately, after the v3 regression): regression coefficient
CIs, Breusch-Pagan / VIF / residual normality checks, residual plots, outlier
sensitivity analysis, table joins, automatic natural-language SQL, paired /
categorical tests, one-hot regression, number-provenance table, `required`
column in the report checklist.

## v2 — 2026-12-20

Changes relative to v1 (platform score 71.33/100, "Solid — refine for a more
complete and rigorous solution."):

- Added `finalize.py`: discovers output-contract fields from case.json and from
  separate contract/interface documents (output_contract.json/.md/.txt/.yaml,
  synthetic_public_interface.*, deliverables.*), fills aliases from computed
  outputs, validates contract fields / case_id / artifact paths, writes
  `evidence/final_validation.json`, appends the contract checklist to report.md,
  and keeps status `partial` whenever a required field stays unfilled.
- `pipeline.py`:
  - column-role derivation from task text (mentioned columns win; group column is
    never a measure); mentioned measures restrict the comparison set;
  - multi-measure group comparison with Benjamini-Hochberg correction (p_raw/p_bh);
  - regression target inference from mentioned columns near predict/regress keywords;
  - cell-level provenance: `_row_id`, `_flag_outlier_<col>`, full outlier row_id
    lists, dedupe dropped/kept row_ids, `evidence/cleaning_changes.csv`,
    `evidence/field_mapping.csv`, `evidence/task_analysis.json`;
  - bilingual (zh/en) Markdown-table report with ~4 significant digits;
  - QC: per-measure recompute check against cleaned CSV, figure existence,
    contract-field non-empty check (no hard-coded passes);
  - Kruskal-Wallis effect size (epsilon-squared); empty-table and group-column
    edge cases fixed.
- `SKILL.md`: rewritten as a concise 7-step loop including `finalize.py`;
  documents "NEEDS YOUR DECISION" handling and honest partial status.
- `resources/protocol.md`, `resources/result_schema.json`,
  `resources/report_template.md`, `SUBMISSION.md`: synchronized with v2.

## v1 — 2026-12-16

Initial submission: deterministic pipeline (import → cleaning → assumption-gated
statistics → figures → SQLite → report/result.json → QC), SKILL.md, method guides,
schema, synthetic example, GitHub public repository, GITHUB_URL.txt.
