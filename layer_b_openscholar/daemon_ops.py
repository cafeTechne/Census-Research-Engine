# SPDX-License-Identifier: AGPL-3.0-or-later
"""Round 163: Persistent daemon operations (systemd --user unit generator & corpus health telemetry)."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from .corpus_miner import DOMAIN_TOPICS, resolve_state_path
from .local_index import LocalLiteratureIndex, resolve_index_path
from .pdf_indexer import LocalPassageIndex


def render_systemd_unit(
    *,
    workdir: str | Path,
    python_exe: Optional[str | Path] = None,
    db_path: Optional[str | Path] = None,
    limit_per_query: int = 25,
    max_pages: int = 25,
    delay: float = 1.5,
    cycle_sleep: float = 1800.0,
    cache_ttl_hours: float = 24.0,
) -> str:
    """Render a reboot-persistent systemd --user service unit for the Layer B background corpus miner."""
    wd = Path(workdir).resolve()
    py = Path(python_exe).resolve() if python_exe else Path(sys.executable).resolve()
    cmd = (
        f"{py} -m layer_b_openscholar mine-corpus --daemon "
        f"--limit-per-query {int(limit_per_query)} --max-pages {int(max_pages)} "
        f"--delay {float(delay)} --cycle-sleep {float(cycle_sleep)} "
        f"--cache-ttl-hours {float(cache_ttl_hours)}"
    )
    if db_path:
        cmd += f' --db "{Path(db_path)}"'
    return (
        "[Unit]\n"
        "Description=Layer B OpenScholar Domain Corpus Miner (36 Epidemiology/Demography Topics)\n"
        "After=network-online.target\n"
        "Wants=network-online.target\n\n"
        "[Service]\n"
        "Type=simple\n"
        f"WorkingDirectory={wd}\n"
        f"ExecStart={cmd}\n"
        "Restart=on-failure\n"
        "RestartSec=30\n"
        "Nice=10\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def corpus_health_report(
    *,
    db_path: Optional[str | Path] = None,
    passages_db_path: Optional[str | Path] = None,
    state_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    """Compute comprehensive health/coverage telemetry for the Layer B SSD literature & passage indices."""
    idx = LocalLiteratureIndex(db_path)
    pidx = LocalPassageIndex(passages_db_path)
    lit_path = resolve_index_path(db_path)
    spath = resolve_state_path(db_path, state_path)

    total = 0
    with_doi = 0
    with_abstract = 0
    recent_2020 = 0
    top_sources: Dict[str, int] = {}
    if lit_path.exists():
        with sqlite3.connect(lit_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            with_doi = conn.execute("SELECT COUNT(*) FROM papers WHERE doi IS NOT NULL AND TRIM(doi) != ''").fetchone()[0]
            with_abstract = conn.execute("SELECT COUNT(*) FROM papers WHERE abstract IS NOT NULL AND LENGTH(TRIM(abstract)) >= 40").fetchone()[0]
            recent_2020 = conn.execute("SELECT COUNT(*) FROM papers WHERE year >= 2020").fetchone()[0]
            for src, cnt in conn.execute("SELECT source, COUNT(*) FROM papers GROUP BY source ORDER BY COUNT(*) DESC LIMIT 15"):
                top_sources[str(src)] = int(cnt)

    miner_state: Dict[str, Any] = {}
    miner_state_error = None
    if spath.exists():
        try:
            miner_state = json.loads(spath.read_text(encoding="utf-8"))
            if not isinstance(miner_state, dict):
                raise ValueError("miner checkpoint must contain a JSON object")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            miner_state_error = f"{type(exc).__name__}: {exc}"
            miner_state = {}

    provider_health: Dict[str, Dict[str, Any]] = {}
    for topic_sources in miner_state.get("source_status", {}).values():
        if not isinstance(topic_sources, dict):
            continue
        for source, source_state in topic_sources.items():
            if not isinstance(source_state, dict):
                continue
            summary = provider_health.setdefault(
                source,
                {
                    "topics_tracked": 0,
                    "topics_in_failure": 0,
                    "total_errors": 0,
                    "last_success_utc": None,
                    "last_error": None,
                },
            )
            summary["topics_tracked"] += 1
            summary["topics_in_failure"] += int(int(source_state.get("consecutive_failures", 0)) > 0)
            summary["total_errors"] += int(source_state.get("total_errors", 0))
            last_success = source_state.get("last_success_utc")
            if last_success and (
                summary["last_success_utc"] is None or last_success > summary["last_success_utc"]
            ):
                summary["last_success_utc"] = last_success
            if source_state.get("last_error"):
                summary["last_error"] = source_state["last_error"]

    last_cycle = miner_state.get("last_cycle", {})
    if not isinstance(last_cycle, dict):
        last_cycle = {}
    source_errors = last_cycle.get("source_errors", {})
    postprocess_errors = last_cycle.get("postprocess_errors", {})
    cycle_has_errors = (
        int(last_cycle.get("topic_errors", 0)) > 0
        or (isinstance(source_errors, dict) and any(int(value) > 0 for value in source_errors.values()))
        or (isinstance(postprocess_errors, dict) and bool(postprocess_errors))
    )
    consecutive_zero_new = int(miner_state.get("consecutive_zero_new_cycles", 0))
    miner_stalled = consecutive_zero_new >= 3
    miner_ok = (
        miner_state_error is None
        and not miner_stalled
        and (not last_cycle or (bool(last_cycle.get("completed")) and not cycle_has_errors))
    )

    return {
        "ok": miner_ok,
        "status": "exploratory_hypothesis_seed",
        "domain_topics_configured": len(DOMAIN_TOPICS),
        "literature_index": {
            "db_path": str(lit_path),
            "paper_count": int(total),
            "doi_coverage_pct": round(100.0 * with_doi / total, 1) if total else 0.0,
            "abstract_coverage_pct": round(100.0 * with_abstract / total, 1) if total else 0.0,
            "recent_2020_plus_pct": round(100.0 * recent_2020 / total, 1) if total else 0.0,
            "top_sources": top_sources,
        },
        "passage_index": pidx.stats(),
        "miner_state_path": str(spath),
        "miner_cycles_completed": int(miner_state.get("cycles_completed", 0)),
        "miner_last_topic": miner_state.get("last_topic_id"),
        "miner_last_run_utc": miner_state.get("last_run_utc"),
        "miner_errors_count": int(miner_state.get("errors_count", 0)),
        "miner_consecutive_zero_new_cycles": consecutive_zero_new,
        "miner_stalled": miner_stalled,
        "miner_stall_warning": (
            f"Miner yielded 0 new papers for {consecutive_zero_new} consecutive cycles; expand queries or max_pages."
            if miner_stalled else None
        ),
        "miner_last_cycle": last_cycle,
        "miner_last_error": miner_state.get("last_error") or miner_state.get("last_topic_error"),
        "miner_state_error": miner_state_error,
        "miner_provider_health": provider_health,
    }
