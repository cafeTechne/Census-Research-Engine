#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sync live metrics (version, tool counts, papers, passages, calibrated studies) into architecture SVGs & PNGs.

Usage:
    python scripts/sync_architecture_diagram.py --check
    python scripts/sync_architecture_diagram.py --update
    python scripts/sync_architecture_diagram.py --update --papers 6188 --passages 1429
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import census
from census.manifest.methods import METHODS
from census.references import TOOL_SOURCES

H_SVG = ROOT / "docs/assets/census_research_engine_architecture.svg"
H_PNG = ROOT / "docs/assets/census_research_engine_architecture.png"
V_SVG = ROOT / "docs/assets/census_research_engine_architecture_vertical.svg"
V_PNG = ROOT / "docs/assets/census_research_engine_architecture_vertical.png"


def _short_version(ver: str) -> str:
    parts = ver.strip().split(".")
    return f"v{parts[0]}.{parts[1]}" if len(parts) >= 2 else f"v{ver}"


def _read_live_counts(
    papers_override: Optional[int] = None,
    passages_override: Optional[int] = None,
) -> Dict[str, Any]:
    from layer_b_openscholar.mcp_server import list_tool_names

    counts: Dict[str, Any] = {
        "version": census.__version__,
        "short_version": _short_version(census.__version__),
        "layer_a_tools": len(TOOL_SOURCES),
        "layer_b_tools": len(list_tool_names()),
        "manifest_methods": len(METHODS),
        "papers": papers_override,
        "passages": passages_override,
        "studies": None,
        "experiments": None,
    }
    if counts["papers"] is None or counts["passages"] is None:
        try:
            from layer_b_openscholar.local_index import LocalLiteratureIndex
            from layer_b_openscholar.pdf_indexer import LocalPassageIndex

            p_cnt = int(LocalLiteratureIndex().stats().get("paper_count", 0))
            psg_cnt = int(LocalPassageIndex().stats().get("passage_count", 0))
            if counts["papers"] is None and p_cnt > 0:
                counts["papers"] = p_cnt
            if counts["passages"] is None and psg_cnt > 0:
                counts["passages"] = psg_cnt
        except Exception:
            pass
    try:
        ledger_path = ROOT / "results/replication_calibration/replication_ledger.sqlite"
        if ledger_path.exists():
            from layer_b_openscholar.replication_ledger import ReplicationLedger

            s = ReplicationLedger(ledger_path).summary()
            if int(s.get("study_count", 0)) > 0:
                counts["studies"] = int(s["study_count"])
                counts["experiments"] = int(s["experiment_count"])
    except Exception:
        pass
    return counts


def _patch_svg_text(txt: str, counts: Dict[str, Any]) -> str:
    out = txt
    out = re.sub(r"Census Engine v\d+\.\d+", f"Census Engine {counts['short_version']}", out)
    out = re.sub(r"\b\d+ Analysis Tools\b", f"{counts['layer_a_tools']} Analysis Tools", out)
    out = re.sub(r"\b\d+ Locked Methods\b", f"{counts['manifest_methods']} Locked Methods", out)
    out = re.sub(r"\(\d+ methods\)", f"({counts['manifest_methods']} methods)", out)
    out = re.sub(r"\b\d+ Literature\b", f"{counts['layer_b_tools']} Literature", out)
    out = re.sub(r"\(\d+ AI Tools\)", f"({counts['layer_b_tools']} AI Tools)", out)
    if counts.get("papers"):
        p_fmt = f"{int(counts['papers']):,}"
        out = re.sub(r"[\d,]+ Papers\b", f"{p_fmt} Papers", out)
        out = re.sub(r"[\d,]+ papers\b", f"{p_fmt} papers", out)
    if counts.get("passages"):
        psg_fmt = f"{int(counts['passages']):,}"
        out = re.sub(r"[\d,]+ passages\b", f"{psg_fmt} passages", out)
    if counts.get("studies") and counts.get("experiments"):
        out = re.sub(
            r"\b\d+ Studies · \d+ Checks\b",
            f"{counts['studies']} Studies · {counts['experiments']} Checks",
            out,
        )
    return out


def check_diagrams() -> Dict[str, Any]:
    counts = _read_live_counts()
    errors = []
    for svg_p, png_p in ((H_SVG, H_PNG), (V_SVG, V_PNG)):
        if not svg_p.exists():
            errors.append(f"missing SVG: {svg_p.relative_to(ROOT)}")
            continue
        if not png_p.exists():
            errors.append(f"missing PNG: {png_p.relative_to(ROOT)}")
        txt = svg_p.read_text(encoding="utf-8")
        if f"Census Engine {counts['short_version']}" not in txt:
            errors.append(f"{svg_p.name} missing version {counts['short_version']}")
        if f"{counts['layer_a_tools']} Analysis Tools" not in txt:
            errors.append(f"{svg_p.name} missing {counts['layer_a_tools']} Analysis Tools")
    return {"ok": len(errors) == 0, "counts": counts, "errors": errors}


def update_diagrams(papers: Optional[int] = None, passages: Optional[int] = None) -> Dict[str, Any]:
    counts = _read_live_counts(papers_override=papers, passages_override=passages)
    changed = []
    for svg_p in (H_SVG, V_SVG):
        old = svg_p.read_text(encoding="utf-8")
        new = _patch_svg_text(old, counts)
        if new != old:
            svg_p.write_text(new, encoding="utf-8")
            changed.append(str(svg_p.relative_to(ROOT)))

    rsvg = shutil.which("rsvg-convert")
    rendered = []
    if rsvg:
        subprocess.run([rsvg, "-w", "3200", "-h", "940", "-o", str(H_PNG), str(H_SVG)], check=True)
        subprocess.run([rsvg, "-w", "1280", "-h", "2960", "-o", str(V_PNG), str(V_SVG)], check=True)
        rendered = [str(H_PNG.relative_to(ROOT)), str(V_PNG.relative_to(ROOT))]
    return {"ok": True, "counts": counts, "changed_svgs": changed, "rendered_pngs": rendered}


def main() -> None:
    ap = argparse.ArgumentParser(description="Sync live engine/corpus counts into architecture SVGs & PNGs.")
    ap.add_argument("--check", action="store_true", help="Verify SVG/PNG parity without modifying files.")
    ap.add_argument("--update", action="store_true", help="Update SVGs and re-render PNGs via rsvg-convert.")
    ap.add_argument("--papers", type=int, default=None, help="Explicit literature paper count override.")
    ap.add_argument("--passages", type=int, default=None, help="Explicit indexed passage count override.")
    args = ap.parse_args()

    if args.update:
        res = update_diagrams(papers=args.papers, passages=args.passages)
    else:
        res = check_diagrams()
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
