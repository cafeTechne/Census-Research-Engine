#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Export the SQLite Replication & Calibration Ledger to a readable Markdown registry table.

Usage:
    python scripts/export_replication_registry.py
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DB_PATH = ROOT / "results/replication_calibration/replication_ledger.sqlite"
OUT_PATH = ROOT / "docs/audits/replications_registry.md"

# Map keywords in engine_method / notes to clickable repo file links
MODULE_LINKS: List[tuple[str, str, str]] = [
    ("respiratory_screen", "census/respiratory_screen.py", "respiratory_screen.py"),
    ("heat_vulnerability", "census/climate_vulnerability.py", "climate_vulnerability.py"),
    ("weighting_sensitivity", "census/weighting_sensitivity.py", "weighting_sensitivity.py"),
    ("atkinson_equity", "census/atkinson_equity.py", "atkinson_equity.py"),
    ("excess_mortality", "census/excess_mortality.py", "excess_mortality.py"),
    ("erreygers", "census/equity_diagnostics.py", "equity_diagnostics.py"),
    ("tier_opportunity", "census/mobility_gap.py", "mobility_gap.py"),
    ("urban_rural_effect_modification", "census/urban_rural_gradient.py", "urban_rural_gradient.py"),
    ("syndemic_cooccurrence", "census/syndemic_screen.py", "syndemic_screen.py"),
    ("build_svi_index", "census/svi_builder.py", "svi_builder.py"),
    ("ej_cumulative_burden", "census/cumulative_burden.py", "cumulative_burden.py"),
    ("bivariate_ej_screen", "census/ej_screen.py", "ej_screen.py"),
    ("stabilize_rare_rates", "census/rate_stabilizer.py", "rate_stabilizer.py"),
    ("real_purchasing_power", "census/real_income_gap.py", "real_income_gap.py"),
    ("inequality_convergence", "census/inequality_trends.py", "inequality_trends.py"),
    ("workforce_shortage", "census/workforce_shortage.py", "workforce_shortage.py"),
    ("uninsured_outreach", "census/insurance_gap.py", "insurance_gap.py"),
    ("public_health_audit", "census/public_health_audit.py", "public_health_audit.py"),
    ("suppression", "census/suppression_audit.py", "suppression_audit.py"),
    ("pums", "census/pums_models.py", "pums_models.py"),
    ("bym2", "census/disease_mapping.py", "disease_mapping.py"),
]


def _esc(text: Optional[str]) -> str:
    if text is None:
        return ""
    return " ".join(str(text).replace("|", "\\|").splitlines()).strip()


def _study_sort_key(study_id: str) -> tuple[int, str]:
    parts = study_id.split("-")
    if len(parts) == 2 and parts[1].isdigit():
        return (int(parts[1]), study_id)
    return (9999, study_id)


def _paper_link(doi: Optional[str], pmcid: Optional[str]) -> str:
    links: List[str] = []
    if pmcid:
        clean_pmc = pmcid.strip()
        if clean_pmc.upper().startswith("PMC"):
            links.append(f"[{clean_pmc}](https://pmc.ncbi.nlm.nih.gov/articles/{clean_pmc}/)")
    if doi:
        clean_doi = doi.strip().replace("https://doi.org/", "")
        links.append(f"[DOI](https://doi.org/{clean_doi})")
    return " · ".join(links) if links else "—"


def _code_links(method_text: str, notes_text: str) -> str:
    blob = f"{method_text} {notes_text}".lower()
    found: List[str] = []
    seen = set()
    for kw, rel_path, label in MODULE_LINKS:
        if kw in blob and rel_path not in seen and (ROOT / rel_path).exists():
            seen.add(rel_path)
            found.append(f"[`{label}`](../../{rel_path})")
    if not found:
        found.append("[`census/`](../../census/)")
    return ", ".join(found[:3])


def export_registry(db_path: Path = DB_PATH, out_path: Path = OUT_PATH) -> Dict[str, int]:
    if not db_path.exists():
        raise FileNotFoundError(f"Replication ledger not found: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    studies = [dict(r) for r in conn.execute("SELECT * FROM studies").fetchall()]
    reps = [dict(r) for r in conn.execute("SELECT * FROM replications ORDER BY study_id, iteration, created_utc").fetchall()]
    exps = [dict(r) for r in conn.execute("SELECT * FROM disparity_experiments ORDER BY study_id, created_utc").fetchall()]
    conn.close()

    studies.sort(key=lambda s: _study_sort_key(s["study_id"]))
    reps_by_study: Dict[str, List[dict]] = {}
    for r in reps:
        reps_by_study.setdefault(r["study_id"], []).append(r)
    exps_by_study: Dict[str, List[dict]] = {}
    for e in exps:
        exps_by_study.setdefault(e["study_id"], []).append(e)

    lines: List[str] = [
        "# Empirical Replication & Calibration Registry",
        "",
        "This registry tracks every published US public-health, demographic, and statistical study replicated to stress-test and calibrate the **Census Research Engine**.",
        "",
        f"- **Calibrated Studies:** **{len(studies)}** (`REP-01` – `REP-{len(studies):02d}`)",
        f"- **Quantitative Replications:** **{len(reps)}**",
        f"- **Disparity-Diagnosis Sensitivity Checks:** **{len(exps)}**",
        "- **Source Database:** `results/replication_calibration/replication_ledger.sqlite` (managed by [`layer_b_openscholar/replication_ledger.py`](../../layer_b_openscholar/replication_ledger.py), regenerated via [`scripts/export_replication_registry.py`](../../scripts/export_replication_registry.py))",
        "- **Companion Synthesis & Logs:** [Calibration Synthesis](replication_calibration_synthesis.md) · [Detailed Iteration Log](replication_calibration_log.md) · [Stress-Test Regression Suite](../../tests/test_stress_zero_se_and_ct_guards.py)",
        "",
        "---",
        "",
        "## Master Replication Table",
        "",
        "| ID | Published Study & Links | Original Finding (Target) | What Our Engine Found | Disparity Explanation & Calibration Notes | Data Sources & Engine Modules |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]

    for st in studies:
        sid = st["study_id"]
        s_reps = reps_by_study.get(sid, [])
        s_exps = exps_by_study.get(sid, [])

        title = _esc(st.get("title"))
        authors = _esc(st.get("authors"))
        year = st.get("year") or ""
        paper_links = _paper_link(st.get("doi"), st.get("pmcid"))
        study_cell = f"**{title}** ({authors}, {year})<br/>{paper_links}"

        # Summarize original findings vs engine results across all replications for this study
        orig_parts: List[str] = []
        found_parts: List[str] = []
        method_blob: List[str] = []
        notes_blob: List[str] = []

        for r in s_reps:
            metric = _esc(r.get("metric_name"))
            pub_v = r.get("published_value")
            rep_v = r.get("replicated_value")
            pub_str = f"`{pub_v}`" if pub_v is not None else "—"
            rep_str = f"`{rep_v}`" if rep_v is not None else "—"
            orig_parts.append(f"**{metric}:** {pub_str}")
            found_parts.append(f"{rep_str} ({_esc(r.get('resolution_status') or 'checked')})")
            if r.get("engine_method"):
                method_blob.append(str(r["engine_method"]))
            if r.get("notes"):
                notes_blob.append(str(r["notes"]))

        # Combine primary disparity hypothesis + best experiment summary
        disp_parts: List[str] = []
        for r in s_reps:
            if r.get("disparity_hypotheses"):
                disp_parts.append(_esc(r["disparity_hypotheses"]))
                break
        if s_exps:
            ev = _esc(s_exps[-1].get("evidence_summary") or s_exps[-1].get("hypothesis"))
            if ev:
                disp_parts.append(f"*Check:* {ev}")
        elif notes_blob:
            disp_parts.append(_esc(notes_blob[0]))

        data_src = _esc(st.get("data_sources") or "")
        code_links = _code_links(" ".join(method_blob), " ".join(notes_blob))
        src_cell = f"{data_src}<br/>{code_links}"

        lines.append(
            f"| **{sid}** | {study_cell} | {'<br/>'.join(orig_parts) or '—'} | "
            f"{'<br/>'.join(found_parts) or '—'} | {'<br/>'.join(disp_parts) or '—'} | {src_cell} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## Disparity-Diagnosis Sensitivity Experiments (All 38 Checks)",
            "",
            "<details>",
            f"<summary>Expand all {len(exps)} controlled sensitivity experiments recorded in the ledger</summary>",
            "",
            "| Study | Hypothesis Tested | Adjustment Applied | Calibrated Value | Explained? | Evidence Summary |",
            "| :--- | :--- | :--- | ---: | :---: | :--- |",
        ]
    )

    for e in exps:
        val = e.get("new_replicated_value")
        val_s = f"`{val}`" if val is not None else "—"
        exp_flag = "✓" if e.get("explained_disparity") else "—"
        lines.append(
            f"| **{e['study_id']}** | {_esc(e.get('hypothesis'))} | `{_esc(e.get('adjustment_applied'))}` | "
            f"{val_s} | {exp_flag} | {_esc(e.get('evidence_summary'))} |"
        )

    lines.extend(
        [
            "",
            "</details>",
            "",
            "---",
            "",
            "## How to Query or Update This Registry",
            "",
            "```bash",
            "# Search all replicated studies and disparity diagnoses via local FTS5",
            "python -m layer_b_openscholar replication-search \"Simpson's paradox\"",
            "python -m layer_b_openscholar replication-summary",
            "",
            "# Regenerate this Markdown table after adding new studies to the SQLite ledger",
            "python scripts/export_replication_registry.py",
            "```",
            "",
        ]
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {"studies": len(studies), "replications": len(reps), "experiments": len(exps)}


if __name__ == "__main__":
    res = export_registry()
    print(f"Exported {res['studies']} studies, {res['replications']} replications, {res['experiments']} experiments -> {OUT_PATH.relative_to(ROOT)}")
