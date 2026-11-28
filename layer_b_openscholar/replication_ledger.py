# SPDX-License-Identifier: AGPL-3.0-or-later
"""Dedicated SQLite + FTS5 Replication & Engine Calibration Knowledge Base.

Tracks published full-text studies selected for autonomous replication,
published vs. replicated quantitative findings, disparity diagnostics, and
iterative sensitivity experiments that explain why disparities occur.

Strictly isolated from census/ (zero census imports).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_LEDGER_PATH = Path("results/replication_calibration/replication_ledger.sqlite")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReplicationLedger:
    """SQLite + FTS5 searchable knowledge base for study replications & disparity calibration."""

    def __init__(self, db_path: Optional[str | Path] = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_LEDGER_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS studies (
                    study_id TEXT PRIMARY KEY,
                    paper_id TEXT,
                    pmcid TEXT,
                    doi TEXT,
                    title TEXT NOT NULL,
                    year INTEGER,
                    authors TEXT,
                    data_sources TEXT,
                    replicability_tier TEXT NOT NULL DEFAULT 'full_text_ready',
                    status TEXT NOT NULL DEFAULT 'queued',
                    created_utc TEXT NOT NULL,
                    updated_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS replications (
                    run_id TEXT PRIMARY KEY,
                    study_id TEXT NOT NULL,
                    iteration INTEGER NOT NULL DEFAULT 1,
                    claim_text TEXT NOT NULL,
                    metric_name TEXT NOT NULL,
                    published_value REAL,
                    published_ci TEXT,
                    replicated_value REAL,
                    replicated_ci TEXT,
                    disparity_abs REAL,
                    disparity_rel_pct REAL,
                    direction_match INTEGER,
                    ci_overlap INTEGER,
                    engine_method TEXT,
                    data_vintage TEXT,
                    notes TEXT,
                    disparity_hypotheses TEXT,
                    resolution_status TEXT NOT NULL DEFAULT 'open',
                    run_sha256 TEXT NOT NULL,
                    created_utc TEXT NOT NULL,
                    FOREIGN KEY (study_id) REFERENCES studies(study_id)
                );

                CREATE TABLE IF NOT EXISTS disparity_experiments (
                    exp_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    study_id TEXT NOT NULL,
                    hypothesis TEXT NOT NULL,
                    adjustment_applied TEXT NOT NULL,
                    new_replicated_value REAL,
                    new_disparity_rel_pct REAL,
                    delta_disparity_pct REAL,
                    explained_disparity INTEGER NOT NULL DEFAULT 0,
                    evidence_summary TEXT,
                    created_utc TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES replications(run_id),
                    FOREIGN KEY (study_id) REFERENCES studies(study_id)
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS replication_fts USING fts5(
                    record_type,
                    record_id,
                    study_id,
                    title,
                    body
                );
                """
            )

    def upsert_study(
        self,
        study_id: str,
        title: str,
        *,
        paper_id: Optional[str] = None,
        pmcid: Optional[str] = None,
        doi: Optional[str] = None,
        year: Optional[int] = None,
        authors: str = "",
        data_sources: str = "",
        replicability_tier: str = "full_text_ready",
        status: str = "queued",
    ) -> Dict[str, Any]:
        now = _utc_now()
        with self._connect() as conn:
            existing = conn.execute("SELECT created_utc FROM studies WHERE study_id=?", (study_id,)).fetchone()
            created = existing["created_utc"] if existing else now
            conn.execute(
                """
                INSERT OR REPLACE INTO studies
                (study_id, paper_id, pmcid, doi, title, year, authors, data_sources,
                 replicability_tier, status, created_utc, updated_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    study_id,
                    paper_id,
                    pmcid,
                    doi,
                    title,
                    year,
                    authors,
                    data_sources,
                    replicability_tier,
                    status,
                    created,
                    now,
                ),
            )
            conn.execute("DELETE FROM replication_fts WHERE record_type='study' AND record_id=?", (study_id,))
            conn.execute(
                "INSERT INTO replication_fts (record_type, record_id, study_id, title, body) VALUES (?, ?, ?, ?, ?)",
                ("study", study_id, study_id, title, f"{authors} {data_sources} {replicability_tier} {status}"),
            )
        return {"ok": True, "study_id": study_id, "status": status}

    def record_replication(
        self,
        study_id: str,
        claim_text: str,
        metric_name: str,
        *,
        published_value: Optional[float] = None,
        published_ci: str = "",
        replicated_value: Optional[float] = None,
        replicated_ci: str = "",
        direction_match: Optional[bool] = None,
        ci_overlap: Optional[bool] = None,
        engine_method: str = "",
        data_vintage: str = "",
        notes: str = "",
        disparity_hypotheses: str = "",
        resolution_status: str = "open",
        iteration: int = 1,
    ) -> Dict[str, Any]:
        now = _utc_now()
        disp_abs: Optional[float] = None
        disp_rel: Optional[float] = None
        if published_value is not None and replicated_value is not None:
            disp_abs = round(float(replicated_value) - float(published_value), 6)
            if abs(float(published_value)) > 1e-12:
                disp_rel = round(100.0 * disp_abs / abs(float(published_value)), 3)

        payload = {
            "study_id": study_id,
            "iteration": int(iteration),
            "claim_text": claim_text,
            "metric_name": metric_name,
            "published_value": published_value,
            "replicated_value": replicated_value,
            "engine_method": engine_method,
            "data_vintage": data_vintage,
        }
        run_sha = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        run_id = f"{study_id}_iter{iteration}_{run_sha[:8]}"

        with self._connect() as conn:
            st = conn.execute("SELECT title FROM studies WHERE study_id=?", (study_id,)).fetchone()
            title = st["title"] if st else study_id
            conn.execute(
                """
                INSERT OR REPLACE INTO replications
                (run_id, study_id, iteration, claim_text, metric_name, published_value, published_ci,
                 replicated_value, replicated_ci, disparity_abs, disparity_rel_pct, direction_match,
                 ci_overlap, engine_method, data_vintage, notes, disparity_hypotheses,
                 resolution_status, run_sha256, created_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    study_id,
                    int(iteration),
                    claim_text,
                    metric_name,
                    published_value,
                    published_ci,
                    replicated_value,
                    replicated_ci,
                    disp_abs,
                    disp_rel,
                    None if direction_match is None else int(bool(direction_match)),
                    None if ci_overlap is None else int(bool(ci_overlap)),
                    engine_method,
                    data_vintage,
                    notes,
                    disparity_hypotheses,
                    resolution_status,
                    run_sha,
                    now,
                ),
            )
            new_status = "calibrated" if resolution_status == "calibrated" else "iterating_disparity"
            conn.execute("UPDATE studies SET status=?, updated_utc=? WHERE study_id=?", (new_status, now, study_id))
            conn.execute("DELETE FROM replication_fts WHERE record_type='replication' AND record_id=?", (run_id,))
            conn.execute(
                "INSERT INTO replication_fts (record_type, record_id, study_id, title, body) VALUES (?, ?, ?, ?, ?)",
                (
                    "replication",
                    run_id,
                    study_id,
                    title,
                    f"{claim_text} | {metric_name} | {engine_method} | {data_vintage} | {notes} | {disparity_hypotheses}",
                ),
            )

        return {
            "ok": True,
            "run_id": run_id,
            "disparity_abs": disp_abs,
            "disparity_rel_pct": disp_rel,
            "run_sha256": run_sha,
        }

    def record_disparity_experiment(
        self,
        run_id: str,
        study_id: str,
        hypothesis: str,
        adjustment_applied: str,
        new_replicated_value: float,
        *,
        explained_disparity: bool = False,
        evidence_summary: str = "",
    ) -> Dict[str, Any]:
        now = _utc_now()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT published_value, disparity_rel_pct FROM replications WHERE run_id=?",
                (run_id,),
            ).fetchone()
            st = conn.execute("SELECT title FROM studies WHERE study_id=?", (study_id,)).fetchone()
            title = st["title"] if st else study_id
            new_rel: Optional[float] = None
            delta_pct: Optional[float] = None
            if row and row["published_value"] is not None and abs(float(row["published_value"])) > 1e-12:
                pub = float(row["published_value"])
                new_rel = round(100.0 * (float(new_replicated_value) - pub) / abs(pub), 3)
                if row["disparity_rel_pct"] is not None:
                    # Positive delta means absolute disparity shrank!
                    delta_pct = round(abs(float(row["disparity_rel_pct"])) - abs(new_rel), 3)

            h_sha = hashlib.sha256(f"{run_id}|{hypothesis}|{adjustment_applied}".encode("utf-8")).hexdigest()[:10]
            exp_id = f"exp_{h_sha}"
            conn.execute(
                """
                INSERT OR REPLACE INTO disparity_experiments
                (exp_id, run_id, study_id, hypothesis, adjustment_applied, new_replicated_value,
                 new_disparity_rel_pct, delta_disparity_pct, explained_disparity, evidence_summary, created_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exp_id,
                    run_id,
                    study_id,
                    hypothesis,
                    adjustment_applied,
                    float(new_replicated_value),
                    new_rel,
                    delta_pct,
                    int(bool(explained_disparity)),
                    evidence_summary,
                    now,
                ),
            )
            if explained_disparity:
                conn.execute(
                    "UPDATE replications SET resolution_status='calibrated' WHERE run_id=?",
                    (run_id,),
                )
                conn.execute(
                    "UPDATE studies SET status='calibrated', updated_utc=? WHERE study_id=?",
                    (now, study_id),
                )
            conn.execute("DELETE FROM replication_fts WHERE record_type='experiment' AND record_id=?", (exp_id,))
            conn.execute(
                "INSERT INTO replication_fts (record_type, record_id, study_id, title, body) VALUES (?, ?, ?, ?, ?)",
                (
                    "experiment",
                    exp_id,
                    study_id,
                    title,
                    f"{hypothesis} | {adjustment_applied} | {evidence_summary}",
                ),
            )
        return {
            "ok": True,
            "exp_id": exp_id,
            "new_disparity_rel_pct": new_rel,
            "delta_disparity_pct": delta_pct,
            "explained_disparity": bool(explained_disparity),
        }

    def search_fts(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        tokens = [t for t in "".join(ch if ch.isalnum() else " " for ch in query).split() if len(t) >= 2]
        if not tokens:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in tokens[:10])
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT record_type, record_id, study_id, title,
                       snippet(replication_fts, 4, '[', ']', '...', 24) AS snippet,
                       bm25(replication_fts) AS score
                FROM replication_fts
                WHERE replication_fts MATCH ?
                ORDER BY score ASC
                LIMIT ?
                """,
                (fts_q, int(limit)),
            ).fetchall()
        return [dict(r) for r in rows]

    def summary(self) -> Dict[str, Any]:
        with self._connect() as conn:
            studies = [dict(r) for r in conn.execute("SELECT * FROM studies ORDER BY replicability_tier, study_id").fetchall()]
            reps = [dict(r) for r in conn.execute("SELECT * FROM replications ORDER BY created_utc DESC").fetchall()]
            exps = [dict(r) for r in conn.execute("SELECT * FROM disparity_experiments ORDER BY created_utc DESC").fetchall()]
        status_counts: Dict[str, int] = {}
        for s in studies:
            st = s["status"]
            status_counts[st] = status_counts.get(st, 0) + 1
        return {
            "ok": True,
            "db_path": str(self.db_path),
            "study_count": len(studies),
            "replication_count": len(reps),
            "experiment_count": len(exps),
            "status_counts": status_counts,
            "studies": studies,
            "replications": reps,
            "experiments": exps,
        }
