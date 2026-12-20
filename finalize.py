#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Contract finalizer and validator for the multistep data-analysis skill (v3).

Run AFTER pipeline.py:
    python3 finalize.py --case /input --out /app/output

Contract discovery is deliberately conservative (v3):
- case.json: ONLY explicit contract containers (output_contract, contract,
  result_fields, required_fields, output_fields, expected_output, deliverables,
  output_contract_fields). Extra top-level metadata (difficulty, materials,
  scoring, dataset, ...) is never treated as a required output field.
- separate contract/interface/deliverables files: a JSON contract file lists its
  fields as keys (or inside a wrapper); a markdown/text contract is parsed only
  inside "Output contract / 输出契约 / Deliverables" style sections, accepting
  `- field: description`, `- `field``, `field: description` and table rows.
  Arbitrary inline backticked words are ignored.
- a field whose description says "optional"/"可选" is optional and never forces
  status partial.

What it does
------------
1. Discovers declared contract fields and their required/optional flag.
2. Fills missing top-level fields from computed outputs via exact names,
   normalized names, results keys, statistics keys and root/substring aliases.
3. Validates: required contract fields non-null, case_id matches, referenced
   artifacts exist, report.md exists. Writes evidence/final_validation.json.
4. Keeps status honest: unresolved REQUIRED fields -> status "partial" plus one
   contract anomaly. Optional gaps are reported but do not change status.
5. Appends the contract checklist to report.md with the next free section number.

Exit code 0 whenever finalization ran (even if partial); 2 if result.json is
missing/unreadable.
"""

import argparse
import json
import os
import re
import sys

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

CONTRACT_CONTAINERS = (
    "output_contract", "outputContract", "contract", "result_fields",
    "required_fields", "output_fields", "expected_output", "expected_outputs",
    "deliverables", "output_contract_fields", "outputs", "fields", "required",
    "optional", "properties",
)

OUTPUT_VOCAB = {
    "status", "case_id", "summary", "results", "evidence", "anomalies",
    "uncertainty", "cleaned_data", "cleaned_dataset", "cleaned_table",
    "cleaned_csv", "cleaned_files", "figures", "figure_paths", "statistics",
    "report", "report_path", "database", "sql_results", "change_log", "qc",
    "code", "environment", "data_joins", "table_links", "field_mapping",
    "cleaning_changes", "key_findings", "limitations",
}

STOPWORDS = {
    "the", "a", "an", "all", "each", "must", "should", "fields", "field",
    "output", "file", "json", "csv", "string", "object", "array", "list",
    "path", "optional", "required", "example", "examples",
    "for", "and", "or", "at", "least", "use", "this", "that", "return",
    "returns", "contains", "contain", "is", "are", "be", "with", "in", "to",
    "of", "as", "by", "on", "it", "you", "your", "agent", "read", "write",
    "save", "also", "include", "includes", "including", "value", "values",
    "type", "types", "desc", "description", "table", "format", "section",
}


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_text(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def add_fields(fields, name, desc="", source="", required=True):
    name = str(name).strip().strip("`*\"' ")
    if not name or len(name) > 80 or " " in name:
        return
    if not IDENT_RE.match(name):
        return
    d = str(desc or "")
    if re.search(r"\boptional\b|\bopt\.\b|可选|非必需", d, re.I):
        required = False
    if name not in fields:
        fields[name] = {"description": d[:300], "source": source, "required": bool(required)}
    else:
        if not fields[name].get("description") and d:
            fields[name]["description"] = d[:300]
        if required:
            fields[name]["required"] = True


def fields_from_contract_obj(obj, fields, source, required=True):
    """Parse an explicit contract object (dict or list of field entries).
    `required=False` is propagated when parsing an `optional` container."""
    if isinstance(obj, dict):
        wrappers = [w for w in CONTRACT_CONTAINERS if isinstance(obj.get(w), (dict, list))]
        if wrappers:
            for w in wrappers:
                req_w = False if w == "optional" else bool(required)
                fields_from_contract_obj(obj[w], fields, source, required=req_w)
            return
        for k, v in obj.items():
            ks = str(k)
            if ks.startswith("_") or ks in CONTRACT_CONTAINERS:
                continue
            if isinstance(v, (dict, list)):
                desc = json.dumps(v, ensure_ascii=False, default=str)
            else:
                desc = v if isinstance(v, str) else str(v)
            add_fields(fields, ks, desc, source, required=required)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, str):
                if item.lower() not in STOPWORDS:
                    add_fields(fields, item, "", source, required=required)
            elif isinstance(item, dict) and (item.get("name") or item.get("field")):
                add_fields(fields, item.get("name") or item.get("field"),
                           item.get("description") or item.get("type") or "",
                           source, required=bool(required) and not bool(item.get("optional")))


def fields_from_case_json(obj, fields, source):
    """case.json: explicit contract containers only; if none exist, fall back to
    top-level keys that are in the output vocabulary (never arbitrary metadata)."""
    found = False
    for key in CONTRACT_CONTAINERS:
        v = obj.get(key)
        if isinstance(v, (dict, list)):
            fields_from_contract_obj(v, fields, source + ":" + key,
                                     required=(key != "optional"))
            found = True
    if not found:
        for k, v in obj.items():
            if str(k) in OUTPUT_VOCAB:
                desc = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, default=str)
                add_fields(fields, k, desc, source)


def _add_from_line(ln, fields, source, allow_plain=False):
    s = ln.strip()
    if not s or s.startswith("```"):
        return False
    # markdown table row: | field | type/description |
    if s.startswith("|"):
        cells = [c.strip().strip("`* ") for c in s.strip("|").split("|")]
        if len(cells) >= 2 and IDENT_RE.match(cells[0]) and cells[0].lower() not in STOPWORDS:
            desc = " ".join(c for c in cells[1:] if c)
            add_fields(fields, cells[0], desc, source)
            return True
        return False
    m = re.match(r"^\s*[-*+]\s+(.*)$", ln)
    if m:
        body = m.group(1).strip()
    elif allow_plain:
        body = s
    else:
        return False
    mb = re.match(r"^(?:\*\*)?`?([A-Za-z_][A-Za-z0-9_]*)`?(?:\*\*)?\s*(.*)$", body)
    if not mb:
        return False
    name, rest = mb.group(1), mb.group(2)
    if name.lower() in STOPWORDS:
        return False
    backticked = body.startswith("`") or body.startswith("**`")
    if not backticked:
        # plain form must look like "field: description" or "field (type)"
        if not re.match(r"^\s*[:：(\-—]", rest):
            return False
    desc = rest.strip(" :：(-—\t")
    add_fields(fields, name, desc[:300], source)
    return True


def _parse_fence(lines, fields, source):
    """Parse a fenced code block inside a contract section: JSON first, then
    `key: value` / bullet lines (YAML-like)."""
    block = "\n".join(lines).strip()
    if not block:
        return
    try:
        obj = json.loads(block)
        if isinstance(obj, (dict, list)):
            fields_from_contract_obj(obj, fields, source)
            return
    except Exception:
        pass
    for ln in lines:
        if not ln.strip():
            continue
        if ln.lstrip().startswith("- "):
            _add_from_line(ln, fields, source, allow_plain=False)
            continue
        if ln[:1].isspace():
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*[:：]\s*(.*)$", ln.strip())
        if m and m.group(1).lower() not in STOPWORDS:
            add_fields(fields, m.group(1), m.group(2).strip().strip("\"'"), source)


def fields_from_text(text, fields, source, doc_is_contract=None):
    """Parse a markdown/text contract: only inside contract-like sections; accepts
    bullet field definitions, `field: description` lines, table rows and fenced
    JSON/YAML blocks."""
    if doc_is_contract is None:
        doc_is_contract = bool(re.search(
            r"(output[-_ ]?contract|contract|deliverable|interface|schema|required)", source, re.I))
    section_kw = ("output", "contract", "deliverable", "interface", "field", "result",
                  "return", "输出", "契约", "字段", "交付", "接口", "返回")
    negative_kw = ("note", "example", "background", "input", "说明", "备注", "示例", "输入")
    in_section = bool(doc_is_contract)
    in_fence = False
    fence_lines = []
    for ln in text.splitlines():
        if ln.strip().startswith("```"):
            if not in_fence:
                in_fence = True
                fence_lines = []
            else:
                in_fence = False
                if in_section:
                    _parse_fence(fence_lines, fields, source)
                fence_lines = []
            continue
        if in_fence:
            fence_lines.append(ln)
            continue
        mh = re.match(r"^\s*#{1,6}\s+(.*)$", ln)
        if not mh:
            mh = re.match(r"^\s*\*\*([^*]{2,80})\*\*\s*$", ln)
        if mh:
            low = mh.group(1).lower()
            if any(k in low for k in section_kw):
                in_section = True
            elif any(k in low for k in negative_kw):
                in_section = False
            else:
                in_section = False
            continue
        if not in_section:
            continue
        _add_from_line(ln, fields, source, allow_plain=True)


def discover_contract(case_dir):
    fields = {}
    sources = []

    # 1) case.json / task.json (explicit containers only)
    for name in ("case.json", "task.json"):
        p = os.path.join(case_dir, name)
        if os.path.exists(p):
            try:
                obj = load_json(p)
                sub = {}
                fields_from_case_json(obj, sub, name)
                for k, v in sub.items():
                    if k not in fields:
                        fields[k] = v
                if sub:
                    sources.append(name)
            except Exception:
                pass

    # 2) separate contract / interface / deliverables files
    pat = re.compile(r"(output[-_ ]?contract|contract|deliverable|interface|schema|required)", re.I)
    for root, dirs, files in os.walk(case_dir):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for fn in sorted(files):
            if fn.lower() in ("case.json", "task.json", "task.md", "task.txt"):
                continue
            if not pat.search(fn):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, case_dir).replace("\\", "/")
            sub = {}
            try:
                if fn.lower().endswith(".json"):
                    obj = load_json(p)
                    fields_from_contract_obj(obj, sub, rel)
                elif fn.lower().endswith((".md", ".txt", ".yaml", ".yml", ".rst")):
                    fields_from_text(read_text(p), sub, rel, doc_is_contract=True)
                else:
                    continue
                if sub:
                    for k, v in sub.items():
                        if k not in fields:
                            fields[k] = v
                    sources.append(rel)
            except Exception:
                continue
    return fields, sources


def infer_artifacts(out_dir, result):
    cleaned = []
    data_dir = os.path.join(out_dir, "data")
    if os.path.isdir(data_dir):
        for fn in sorted(os.listdir(data_dir)):
            if fn.endswith("_cleaned.csv"):
                cleaned.append("data/" + fn)
    res = result.get("results") or {}
    stats = res.get("statistics") or {}
    figs = [f.get("file", "").replace("\\", "/") for f in (res.get("figures") or [])
            if isinstance(f, dict)]
    summary = result.get("summary") or {}
    return {
        "cleaned_data": cleaned[0] if cleaned else None,
        "cleaned_table": cleaned[0] if cleaned else None,
        "cleaned_file": cleaned[0] if cleaned else None,
        "cleaned_csv": cleaned[0] if cleaned else None,
        "cleaned_data_files": cleaned,
        "cleaned_tables": cleaned,
        "data_files": cleaned,
        "tables": cleaned,
        "data": cleaned,
        "datasets": cleaned,
        "dataset": cleaned[0] if cleaned else None,
        "cleaned_rows": (res.get("cleaning") or [{}])[0].get("rows_cleaned"),
        "figures": figs,
        "figure_paths": figs,
        "figure_files": figs,
        "plots": figs,
        "charts": figs,
        "statistics": stats,
        "stats": stats,
        "statistics_file": "statistics.json",
        "report": "report.md",
        "report_path": "report.md",
        "report_file": "report.md",
        "database": res.get("database") or [],
        "db_results": res.get("database") or [],
        "sql_results": res.get("database") or [],
        "queries": res.get("database") or [],
        "data_joins": res.get("data_joins") or [],
        "joins": res.get("data_joins") or [],
        "table_links": "evidence/table_links.json",
        "field_mapping": "evidence/field_mapping.csv",
        "log": "evidence/change_log.jsonl",
        "change_log": "evidence/change_log.jsonl",
        "cleaning_changes": "evidence/cleaning_changes.csv",
        "qc": "evidence/qc_report.json",
        "quality_checks": "evidence/qc_report.json",
        "final_validation": "evidence/final_validation.json",
        "code": "pipeline.py",
        "script": "pipeline.py",
        "pipeline": "pipeline.py",
        "environment": "evidence/environment.json",
        "versions": "evidence/environment.json",
        "inputs": "evidence/input_snapshot.json",
        "input_snapshot": "evidence/input_snapshot.json",
        "summary": summary,
        "key_findings": summary.get("key_findings"),
        "limitations": summary.get("limitations"),
        "uncertainty": result.get("uncertainty"),
        "anomalies": result.get("anomalies"),
        "case_id": result.get("case_id"),
        "status": result.get("status"),
    }


FUZZY_PATTERNS = [
    (r"clean(ed)?.*(data|csv|table|file|dataset|path)|^clean(ed)?(data|table|csv|file|dataset)$",
     ["cleaned_data_files", "cleaned_data"]),
    (r"^(tables?|data|datasets?)$", ["cleaned_data_files", "cleaned_data"]),
    (r"fig|plot|chart", ["figures"]),
    (r"stat", ["statistics"]),
    (r"report", ["report"]),
    (r"database|sql|quer", ["database"]),
    (r"clean(ing)?_?change|cell_?change", ["cleaning_changes"]),
    (r"change_?log|^log$", ["change_log"]),
    (r"field_?map", ["field_mapping"]),
    (r"table_?link", ["table_links"]),
    (r"join", ["data_joins"]),
    (r"^qc$|quality", ["qc"]),
    (r"code|script|pipeline", ["code"]),
    (r"env|version", ["environment"]),
    (r"input|inventory|snapshot", ["inputs"]),
    (r"summary|findings|conclusion", ["summary"]),
    (r"limitation|caveat", ["limitations"]),
    (r"anomal|issue|warning", ["anomalies"]),
    (r"uncertain", ["uncertainty"]),
]


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def resolve_value(k, result, artifacts, results_sub):
    """Find a value for contract field k among computed outputs."""
    kl = str(k).lower()
    if kl in artifacts and artifacts[kl] is not None:
        return artifacts[kl], "artifact:" + kl
    # normalized-name lookup across artifacts and results keys
    nk = _norm_name(k)
    for ak, av in artifacts.items():
        if av is not None and _norm_name(ak) == nk:
            return av, "artifact:" + ak
    if k in results_sub and results_sub[k] is not None:
        return results_sub[k], "results." + k
    for rk, rv in results_sub.items():
        if rv is not None and _norm_name(rk) == nk:
            return rv, "results." + rk
    st = results_sub.get("statistics") or {}
    if k in st and st[k] is not None:
        return st[k], "results.statistics." + k
    # root/substring aliases
    for pat, keys in FUZZY_PATTERNS:
        if re.search(pat, kl):
            for kk in keys:
                if artifacts.get(kk) is not None:
                    return artifacts[kk], "alias:" + kk
    return None, None


def file_exists_ref(out_dir, value):
    if not isinstance(value, str):
        return True
    v = value.strip()
    if not v or len(v) > 200 or "\n" in v:
        return True
    if re.match(r"^[a-z]+://", v):
        return True
    cand = os.path.join(out_dir, v.replace("\\", "/"))
    if os.path.exists(cand):
        return True
    if os.path.exists(os.path.join(out_dir, v)):
        return True
    return False


def next_section_number(text):
    nums = [int(m.group(1)) for m in re.finditer(r"^##\s+(\d+)\.", text, re.M)]
    return (max(nums) + 1) if nums else 10


def main(argv=None):
    ap = argparse.ArgumentParser(description="finalize and validate result.json against the case contract")
    ap.add_argument("--case", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default=None)
    args = ap.parse_args(argv)

    res_path = os.path.join(args.out, "result.json")
    if not os.path.exists(res_path):
        print("FATAL: result.json not found: " + res_path, file=sys.stderr)
        return 2
    try:
        result = load_json(res_path)
    except Exception as e:
        print("FATAL: cannot parse result.json: " + str(e), file=sys.stderr)
        return 2

    fields, sources = discover_contract(args.case)
    artifacts = infer_artifacts(args.out, result)
    results_sub = result.get("results") or {}

    # fill missing fields from computed outputs
    filled_now = []
    for k in fields:
        if result.get(k) is not None:
            continue
        val, how = resolve_value(k, result, artifacts, results_sub)
        if val is not None:
            result[k] = val
            filled_now.append({"field": k, "source": how})

    # checklist: required vs optional
    checklist = []
    missing, missing_optional = [], []
    for k, meta in fields.items():
        present = result.get(k) is not None
        req = bool(meta.get("required", True))
        if not present:
            (missing if req else missing_optional).append(k)
        checklist.append({"field": k, "required": req, "filled": present,
                          "description": meta.get("description", ""),
                          "source": meta.get("source", "")})
    result["contract_checklist"] = checklist
    result["_contract_fields_seen"] = sorted(fields.keys())

    # status honesty
    run_log = {}
    rl = os.path.join(args.out, "evidence", "run_log.txt")
    if os.path.exists(rl):
        try:
            run_log = load_json(rl)
        except Exception:
            run_log = {}
    anomalies = result.get("anomalies") or []
    non_contract_anoms = [a for a in anomalies
                          if not (isinstance(a, dict) and a.get("stage") == "contract")]
    failed_stage = any((v or {}).get("status") == "failed"
                       for v in (run_log.get("stage_status") or {}).values())
    old_status = result.get("status")
    if missing:
        result["status"] = "partial"
    elif old_status == "partial" and not non_contract_anoms and not failed_stage:
        result["status"] = "complete"
    anomalies = [a for a in (result.get("anomalies") or [])
                 if not (isinstance(a, dict) and a.get("stage") == "contract")]
    if missing:
        anomalies.append({"stage": "contract",
                          "error": "required contract fields unresolved: " + ", ".join(missing)})
    result["anomalies"] = anomalies
    result.setdefault("summary", {})
    result["summary"]["limitations"] = [str(a) for a in anomalies]

    # validation checks
    checks = []

    def chk(name, ok, detail=""):
        checks.append({"name": name, "status": "pass" if ok else "fail", "detail": str(detail)})

    case_id_expected = None
    for nm in ("case.json", "task.json"):
        p = os.path.join(args.case, nm)
        if os.path.exists(p):
            try:
                cj = load_json(p)
                case_id_expected = cj.get("case_id") or cj.get("id")
                break
            except Exception:
                pass
    chk("case_id matches case.json",
        case_id_expected is None or str(result.get("case_id")) == str(case_id_expected),
        f"result={result.get('case_id')} case={case_id_expected}")
    chk("report.md exists", os.path.exists(os.path.join(args.out, "report.md")),
        os.path.join(args.out, "report.md"))
    fig_ok = True
    for f in (results_sub.get("figures") or []):
        if isinstance(f, dict) and f.get("file"):
            fp = os.path.join(args.out, f["file"])
            if not (os.path.exists(fp) and os.path.getsize(fp) > 512):
                fig_ok = False
    chk("all figure files exist", fig_ok)
    ref_bad = []
    for k in ("cleaned_data", "report", "statistics_file", "qc", "table_links"):
        v = result.get(k)
        if isinstance(v, str) and v and not file_exists_ref(args.out, v):
            ref_bad.append((k, v))
    chk("referenced artifact paths exist", len(ref_bad) == 0, str(ref_bad))
    chk("found contract fields", len(fields) > 0, f"{len(fields)} fields from {sources}")
    chk("all required contract fields filled", len(missing) == 0,
        f"missing={missing}" if missing else f"{len(fields)} fields")
    validation = {"checks": checks,
                  "all_pass": all(c["status"] == "pass" for c in checks),
                  "contract_sources": sources,
                  "contract_fields": sorted(fields.keys()),
                  "required_fields": sorted(k for k, m in fields.items() if m.get("required", True)),
                  "optional_fields": sorted(k for k, m in fields.items() if not m.get("required", True)),
                  "filled_now": filled_now, "missing": missing,
                  "missing_optional": missing_optional,
                  "status": result.get("status")}
    ev_dir = os.path.join(args.out, "evidence")
    if not os.path.isdir(ev_dir):
        os.makedirs(ev_dir, exist_ok=True)
    with open(os.path.join(ev_dir, "final_validation.json"), "w", encoding="utf-8") as f:
        json.dump(validation, f, ensure_ascii=False, indent=2, default=str)

    # save result
    with open(res_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)

    # append contract checklist to report.md (idempotent, next free section number)
    rp = os.path.join(args.out, "report.md")
    if os.path.exists(rp) and fields:
        txt = read_text(rp)
        if "Contract checklist" not in txt and "契约核对清单" not in txt:
            n = next_section_number(txt)
            lines = ["", f"## {n}. Contract checklist", "",
                     "| field | required | filled | source |", "|-|-|-|-|"]
            for c in checklist:
                lines.append(f"| {c['field']} | {'yes' if c['required'] else 'no'} | "
                             f"{'yes' if c['filled'] else 'NO'} | {c.get('source', '')} |")
            lines.append("")
            with open(rp, "w", encoding="utf-8") as f:
                f.write(txt.rstrip() + "\n" + "\n".join(lines) + "\n")

    print(json.dumps({"status": result.get("status"), "case_id": result.get("case_id"),
                      "contract_fields": len(fields),
                      "contract_sources": sources,
                      "missing": missing, "missing_optional": missing_optional,
                      "filled_now": [x["field"] for x in filled_now],
                      "all_pass": validation["all_pass"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
