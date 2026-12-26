# Changelog

## v2.2 — 2026-12-26

Candidate rebuilt from the v2 baseline (platform best 76.67/100, attempt 172175)
with strictly conditional additions only; v2 default behavior on inputs v2
already handled is kept identical.

- `resources/result_schema.json`: fixed invalid JSON placeholder (`[...]` in
  the figures.columns example).
- `finalize.py`: keeps v2's permissive discovery and v2's behavior on every
  input v2 already handled; adds:
  * fenced ```json / ```yaml contract block parsing ONLY when the v2 line
    scanner finds zero fields in that contract file;
  * `required` / `optional` lists and JSON-Schema `properties` handling
    (optional fields carry required=false; missing optional fields do not
    force status=partial);
  * extra artifact aliases (tables / data / datasets / dataset /
    cleaned_dataset_path / key_figures / analysis_report / sql_query_results)
    and normalized-key lookup, used only when a contract field is otherwise
    missing.
- `pipeline.py`:
  * regression target: v2 selection is kept; a conditional correction replaces
    it only when the selected column shares < 50% of its tokens with the phrase
    after a predict/regress keyword while another column matches that phrase
    (fixes long names such as "Concrete compressive strength(MPa, megapascals)"
    without changing v2-shaped cases);
  * SQLite-only fallback: if no tabular file is present, the largest table of
    the available SQLite database is loaded as the primary table (CSV+DB
    inputs are untouched);
  * headerless CSV detection: if the first row is mostly numeric (>= 2 numeric
    cells and >= 50%), read with header=None; column names are parsed from
    task.md "columns are ..." prose when the count matches, else col_1..col_n.
- Deliberately NOT included (reverted from v2.1/v2.1.1): adaptive MAD outlier
  gate (v2 IQR union MAD rule kept exactly), n-gram column mention matching
  (v2 matching kept exactly), finalize explicit-container override (v2
  permissive discovery kept exactly), and all v3-only features.
- Local golden diff: all v2-shaped cases (v1 x5, v2 x4, v3-shaped 5 except
  conditional improvements, example) keep identical core outputs/report text
  (only timestamps/paths/version string differ).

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
