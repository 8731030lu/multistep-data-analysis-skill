# Changelog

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
