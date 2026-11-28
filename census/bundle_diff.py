# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 231: Reproducible audit-bundle cryptographic diff & tamper verifier.

Compares two ``results_bundle`` directories by verifying each bundle's SHA-256 checksums
and computing an exact file-level & JSON-level diff (added, removed, modified files, plus
numeric/field changes in JSON artifacts) for transparent regression auditing across releases.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _inventory_dir(root: Path) -> Dict[str, str]:
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"bundle directory not found: {root}")
    out: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            out[rel] = _sha256_file(p)
    return out


def _diff_json_objects(a: Any, b: Any, prefix: str = "") -> List[Dict[str, Any]]:
    diffs: List[Dict[str, Any]] = []
    if type(a) is not type(b):
        diffs.append({"path": prefix or "$", "before": a, "after": b})
        return diffs
    if isinstance(a, dict):
        keys = sorted(set(a.keys()) | set(b.keys()))
        for k in keys:
            sub = f"{prefix}.{k}" if prefix else str(k)
            if k not in a:
                diffs.append({"path": sub, "before": None, "after": b[k]})
            elif k not in b:
                diffs.append({"path": sub, "before": a[k], "after": None})
            else:
                diffs.extend(_diff_json_objects(a[k], b[k], sub))
    elif isinstance(a, list):
        if a != b:
            diffs.append({"path": prefix or "$", "before_len": len(a), "after_len": len(b)})
    else:
        if a != b:
            entry: Dict[str, Any] = {"path": prefix or "$", "before": a, "after": b}
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
                entry["delta"] = round(float(b) - float(a), 8)
            diffs.append(entry)
    return diffs


def diff_results_bundles(
    bundle_before: str | Path,
    bundle_after: str | Path,
    *,
    verify_both: bool = True,
) -> Dict[str, Any]:
    """Cryptographically diff two ``results_bundle`` directories and verify bundle integrity."""
    from .report_tables import verify_bundle

    p_before = Path(bundle_before)
    p_after = Path(bundle_after)
    inv_a = _inventory_dir(p_before)
    inv_b = _inventory_dir(p_after)

    added = sorted(set(inv_b) - set(inv_a))
    removed = sorted(set(inv_a) - set(inv_b))
    common = sorted(set(inv_a) & set(inv_b))
    identical = [f for f in common if inv_a[f] == inv_b[f]]
    modified = [f for f in common if inv_a[f] != inv_b[f]]

    json_diffs: Dict[str, List[Dict[str, Any]]] = {}
    for rel in modified:
        if rel.endswith(".json"):
            try:
                ja = json.loads((p_before / rel).read_text(encoding="utf-8"))
                jb = json.loads((p_after / rel).read_text(encoding="utf-8"))
                json_diffs[rel] = _diff_json_objects(ja, jb)[:50]
            except Exception:
                json_diffs[rel] = [{"path": "$", "error": "unparseable_json"}]

    ver_a = verify_bundle(p_before) if verify_both else None
    ver_b = verify_bundle(p_after) if verify_both else None

    return {
        "ok": True,
        "bundle_before": str(p_before),
        "bundle_after": str(p_after),
        "byte_identical": bool(not added and not removed and not modified),
        "before_valid": bool(ver_a["ok"]) if ver_a is not None else None,
        "after_valid": bool(ver_b["ok"]) if ver_b is not None else None,
        "identical_count": len(identical),
        "added_files": added,
        "removed_files": removed,
        "modified_files": modified,
        "json_diffs": json_diffs,
    }
