# Changelog

## v3 — 2026-12-20

Changes relative to v2 (platform score 76.67/100):

- `finalize.py` conservative contract discovery: only explicit contract containers
  in case.json are read (top-level metadata such as difficulty/materials/scoring/
  dataset/constraints/rubric is never treated as an output field); markdown/text
  contracts are parsed only inside contract sections with bullet/table/`field:`
  forms (inline backticked words and sentence bullets ignored); optional/可选
  fields are recorded as optional and never force `partial`; root/substring alias
  matching expanded; report checklist uses the next free section number.
- Multi-table alignment: `detect_table_links()` finds shared-key candidates across
  cleaned tables (exact/normalized names, overlapping values, uniqueness,
  cardinality); `apply_joins()` runs rules.joins or one conservative auto-join
  (task mentions join/merge, overlap >= 0.6, unique right key); joined table
  becomes the analysis table; results.data_joins + evidence/table_links.json.
- SQLite: when a case has only a database, its largest table is read into the
  analysis DataFrame; prose SQL intents (average by group, counts by group, top-N,
  distinct, sum) generate read-only SELECTs from the schema; column introspection
  now records n_distinct per column (fixed cursor reuse bug); auto queries carry
  `auto_generated: true`.
- Statistics: large-n normality branch (n > 5000: |skew| <= 1 and |excess
  kurtosis| <= 2); secondary test stored per comparison for robustness; paired t /
  Wilcoxon signed-rank; chi-square / Fisher exact 2x2 with Cramer's V; OLS
  coefficient 95% CI, residual normality, Breusch-Pagan, VIF; optional one-hot
  categorical predictors; regression target inference uses the column nearest
  after the predict/regress keyword; narrower compare/categorical keyword sets
  (bare "group"/"categorical" no longer trigger unrelated tests).
- Outlier sensitivity: primary comparison and regression repeated without flagged
  rows (`results.statistics.sensitivity`, report table).
- Figures: one boxplot per compared measure (up to 3); residual plot for OLS from
  evidence/regression_residuals.csv.
- Report: cross-table links/joins, secondary tests, paired and categorical
  sections (with contingency table), regression CI + assumption bullet list,
  sensitivity table, and a "Number provenance" section mapping headline numbers
  to result.json paths; QC checks that report.md mirrors p / p_bh / R2 / paired /
  categorical values.
- Pre-submit hardening (same day):
  - finalize: fenced ```json / ```yaml contract blocks inside contract sections are
    now parsed; `{"required": [...], "optional": [...]}` contract shapes keep the
    optional fields with required=False; aliases `tables` / `data` / `dataset` map
    to cleaned tables.
  - outlier flags now require agreement of IQR(1.5) and MAD(3.5) when both are
    defined (prevents over-flagging skewed / zero-inflated real columns such as
    Blast Furnace Slag: 278 -> 2 flags); zero-IQR columns are skipped; cap action
    skips zero-IQR columns.
  - regression target: fuzzy token-overlap between the phrase after a predict /
    regress keyword and normalized column-name tokens (resolves "concrete
    compressive strength" -> "Concrete compressive strength(MPa, megapascals)");
    name heuristic runs before the mentioned-columns fallback.
  - SQL prose templates: multiple AVG columns per group in one query and
    "which group has the highest mean" -> GROUP BY ... ORDER BY AVG DESC LIMIT 1.
  - figures: one boxplot per compared measure up to max_compare (default 4).
  - report: figure captions format effect sizes with 4 significant digits;
    assumption-gate flags listed per measure.
  - real-data smoke tests with UCI Iris (150), Wine (178 + SQLite), Concrete (1030,
    original column names with spaces/units): all complete, expected diagnostics.
- `SKILL.md`, `resources/protocol.md`, `resources/result_schema.json`,
  `resources/report_template.md` updated for v3.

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
