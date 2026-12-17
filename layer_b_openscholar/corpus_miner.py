# SPDX-License-Identifier: AGPL-3.0-or-later
"""Background domain-corpus miner for isolated Layer B (OpenAlex + Europe PMC -> Samsung 850 EVO SSD FTS5).

Strictly isolated from ``census/`` (zero imports). Supports polite, resumable,
multi-page continuous harvesting across 24 curated epidemiology, demography,
spatial statistics, causal inference, and ACS survey-methods domains.
"""
from __future__ import annotations

import datetime as _dt
import fcntl
import json
import os
import random
import signal
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence

from .epmc_client import EuropePMCClient, merge_and_deduplicate
from .extra_clients import ArxivClient, CrossrefClient, DOAJClient, PubMedClient
from .local_index import LocalLiteratureIndex, resolve_index_path
from .s2_client import OpenAlexClient, SemanticScholarClient

# Curated domain topics aligned with validated statistical/epidemiologic families in the engine.
DOMAIN_TOPICS: List[Dict[str, str]] = [
    {"id": "D01", "domain": "spatial_cancer_mortality", "query": "county cancer mortality poverty spatial disparities United States"},
    {"id": "D02", "domain": "bym2_disease_mapping", "query": "BYM2 Besag York Mollie Bayesian spatial disease mapping mortality"},
    {"id": "D03", "domain": "spatial_scan_clusters", "query": "Kulldorff spatial scan statistic county disease cluster detection"},
    {"id": "D04", "domain": "scpc_spatial_inference", "query": "spatial correlation principal components SCPC regression inference"},
    {"id": "D05", "domain": "fay_herriot_sae", "query": "Fay Herriot small area estimation American Community Survey poverty"},
    {"id": "D06", "domain": "temporal_sae_rao_yu", "query": "Rao Yu temporal small area estimation arcsine proportion survey"},
    {"id": "D07", "domain": "acs_margins_of_error", "query": "American Community Survey margins of error replicate weights reliability"},
    {"id": "D08", "domain": "errors_in_variables", "query": "errors in variables measurement error regression calibration SIMEX survey"},
    {"id": "D09", "domain": "medicare_age65_rdd", "query": "Medicare age 65 regression discontinuity health insurance utilization"},
    {"id": "D10", "domain": "staggered_did_policy", "query": "staggered difference in differences Callaway SantAnna health policy"},
    {"id": "D11", "domain": "interrupted_time_series", "query": "interrupted time series segmented regression public health policy"},
    {"id": "D12", "domain": "causal_aipw_positivity", "query": "augmented inverse probability weighting overlap positivity observational health"},
    {"id": "D13", "domain": "marginal_structural_gformula", "query": "marginal structural model parametric g-formula time-varying confounding"},
    {"id": "D14", "domain": "qba_evalue_sensitivity", "query": "quantitative bias analysis E-value unmeasured confounding epidemiology"},
    {"id": "D15", "domain": "life_table_arriaga", "query": "Chiang life table Arriaga decomposition life expectancy gap United States"},
    {"id": "D16", "domain": "ypll_premature_mortality", "query": "years of potential life lost premature mortality CDC WONDER counties"},
    {"id": "D17", "domain": "oaxaca_fairlie_decomposition", "query": "Oaxaca Blinder Fairlie decomposition disability earnings poverty disparities"},
    {"id": "D18", "domain": "residential_segregation", "query": "residential segregation dissimilarity isolation Theil H census tract ACS"},
    {"id": "D19", "domain": "area_deprivation_rpp", "query": "area deprivation index socioeconomic composite Regional Price Parities"},
    {"id": "D20", "domain": "ecologic_fallacy_puma", "query": "ecologic fallacy contextual effect within between multilevel survey"},
    {"id": "D21", "domain": "who_health_inequality", "query": "WHO health inequality monitoring slope index relative index attributable risk"},
    {"id": "D22", "domain": "county_ranking_uncertainty", "query": "county health rankings rank confidence intervals Klein Wright Wieczorek"},
    {"id": "D23", "domain": "drug_overdose_heart_stroke", "query": "county drug overdose heart disease stroke mortality rural urban disparities"},
    {"id": "D24", "domain": "meta_analysis_hksj", "query": "Hartung Knapp Sidik Jonkman random effects meta-analysis epidemiology"},
    {"id": "D25", "domain": "environmental_pm25_disparities", "query": "PM2.5 air pollution environmental justice county mortality disparities census"},
    {"id": "D26", "domain": "maternal_infant_mortality", "query": "maternal infant mortality county racial socioeconomic disparities United States"},
    {"id": "D27", "domain": "rural_hospital_closures", "query": "rural hospital closures access to care county mortality difference in differences"},
    {"id": "D28", "domain": "housing_eviction_health", "query": "housing affordability rent burden eviction health disparities census tract"},
    {"id": "D29", "domain": "broadband_digital_divide", "query": "broadband internet access digital divide telehealth rural ACS disparities"},
    {"id": "D30", "domain": "climate_heat_mortality", "query": "extreme heat wave climate vulnerability county mortality socioeconomic"},
    {"id": "D31", "domain": "food_deserts_snap", "query": "food insecurity food deserts SNAP participation poverty health counties"},
    {"id": "D32", "domain": "medicaid_expansion_policy", "query": "Medicaid expansion Affordable Care Act uninsured mortality quasi-experimental"},
    {"id": "D33", "domain": "opioid_fentanyl_surveillance", "query": "opioid fentanyl overdose spatial temporal surveillance county epidemiology"},
    {"id": "D34", "domain": "disability_employment_ssi", "query": "disability employment earnings gap American Community Survey PUMS"},
    {"id": "D35", "domain": "tract_harmonization_crosswalk", "query": "census tract boundary harmonization 2010 2020 crosswalk longitudinal"},
    {"id": "D36", "domain": "spatial_cv_maup", "query": "modifiable areal unit problem MAUP spatial block cross-validation epidemiology"},
]


def resolve_state_path(db_path: Optional[str | Path] = None, state_path: Optional[str | Path] = None) -> Path:
    if state_path is not None:
        return Path(state_path)
    return resolve_index_path(db_path).with_name("miner_state.json")


def load_topics(topics_file: Optional[str | Path] = None) -> List[Dict[str, str]]:
    if topics_file is None:
        return list(DOMAIN_TOPICS)
    data = json.loads(Path(topics_file).read_text(encoding="utf-8"))
    return [dict(item) for item in data]


def load_miner_status(
    db_path: Optional[str | Path] = None,
    state_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    idx = LocalLiteratureIndex(db_path)
    spath = resolve_state_path(db_path, state_path)
    state: Dict[str, Any] = {}
    state_error = None
    if spath.exists():
        try:
            state = json.loads(spath.read_text(encoding="utf-8"))
            if not isinstance(state, dict):
                raise ValueError("miner checkpoint must contain a JSON object")
        except (OSError, json.JSONDecodeError) as exc:
            state_error = f"{type(exc).__name__}: {exc}"
        except ValueError as exc:
            state_error = str(exc)
        if state_error is not None:
            state = {}
    return {
        "ok": state_error is None,
        "status": "exploratory_hypothesis_seed",
        "domain_count": len(DOMAIN_TOPICS),
        "state_path": str(spath),
        "index_stats": idx.stats(),
        "miner_state": state,
        "state_error": state_error,
    }


class CorpusMiner:
    """Polite, resumable, multi-source background harvester -> SQLite FTS5.

    Pulls from OpenAlex, Europe PMC, Crossref, NCBI PubMed/PMC, arXiv,
    Semantic Scholar, and DOAJ with
    per-source fault isolation (an HTTP 429/503 on one provider never blocks
    the others), automatic full-text XML harvesting, and vector sync.
    """

    def __init__(
        self,
        *,
        db_path: Optional[str | Path] = None,
        state_path: Optional[str | Path] = None,
        cache_dir: str | Path = ".cache/layer_b_miner",
        topics: Optional[Sequence[Dict[str, str]]] = None,
        limit_per_query: int = 25,
        max_pages_per_topic: int = 25,
        delay_seconds: float = 1.5,
        cycle_sleep_seconds: float = 1800.0,
        openalex_client: Optional[OpenAlexClient] = None,
        epmc_client: Optional[EuropePMCClient] = None,
        crossref_client: Optional[CrossrefClient] = None,
        pubmed_client: Optional[PubMedClient] = None,
        arxiv_client: Optional[ArxivClient] = None,
        semantic_scholar_client: Optional[SemanticScholarClient] = None,
        doaj_client: Optional[DOAJClient] = None,
        enable_extra_sources: Optional[bool] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        auto_sync_vectors: bool = True,
        auto_harvest_fulltext: Optional[bool] = None,
        auto_expand_citations: Optional[bool] = None,
        fulltext_batch_limit: int = 25,
        cache_ttl_seconds: Optional[float] = 86400.0,
    ) -> None:
        self.db_path = resolve_index_path(db_path)
        self.state_path = resolve_state_path(self.db_path, state_path)
        self.cache_dir = Path(cache_dir)
        self.topics = list(topics) if topics is not None else list(DOMAIN_TOPICS)
        self.limit_per_query = int(limit_per_query)
        self.max_pages_per_topic = int(max_pages_per_topic)
        self.delay_seconds = float(delay_seconds)
        self.cycle_sleep_seconds = float(cycle_sleep_seconds)
        self.index = LocalLiteratureIndex(self.db_path)
        injected_primary = openalex_client is not None or epmc_client is not None
        self.oa = openalex_client or OpenAlexClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds)
        self.epmc = epmc_client or EuropePMCClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds)
        use_extra = (not injected_primary) if enable_extra_sources is None else bool(enable_extra_sources)
        self.crossref = crossref_client or (
            CrossrefClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds) if use_extra else None
        )
        self.pubmed = pubmed_client or (
            PubMedClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds) if use_extra else None
        )
        self.arxiv = arxiv_client or (
            ArxivClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds) if use_extra else None
        )
        self.semantic_scholar = semantic_scholar_client or (
            SemanticScholarClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds) if use_extra else None
        )
        self.doaj = doaj_client or (DOAJClient(cache_dir=self.cache_dir, cache_ttl_seconds=cache_ttl_seconds) if use_extra else None)
        self._sleep = sleep_fn
        self.auto_sync_vectors = bool(auto_sync_vectors)
        self.auto_harvest_fulltext = (not injected_primary) if auto_harvest_fulltext is None else bool(auto_harvest_fulltext)
        self.auto_expand_citations = (not injected_primary) if auto_expand_citations is None else bool(auto_expand_citations)
        self.fulltext_batch_limit = int(fulltext_batch_limit)
        self._stop_requested = False

    def _load_state(self) -> Dict[str, Any]:
        if self.state_path.exists():
            try:
                state = json.loads(self.state_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise RuntimeError(f"Cannot read miner checkpoint {self.state_path}: {exc}") from exc
            if not isinstance(state, dict):
                raise RuntimeError(f"Miner checkpoint must contain a JSON object: {self.state_path}")
            state.setdefault("cycles_completed", 0)
            state.setdefault("total_ingested_records", 0)
            state.setdefault("topic_pages", {})
            state.setdefault("source_pages", {})
            state.setdefault("source_counts", {})
            state.setdefault("source_status", {})
            state.setdefault("errors_count", 0)
            state.setdefault("consecutive_zero_new_cycles", 0)
            state.setdefault("expanded_seeds", [])
            state.setdefault("last_run_utc", None)
            state.setdefault("last_topic_id", None)
            return state
        return {
            "cycles_completed": 0,
            "total_ingested_records": 0,
            "topic_pages": {},
            "source_pages": {},
            "source_counts": {},
            "source_status": {},
            "errors_count": 0,
            "consecutive_zero_new_cycles": 0,
            "expanded_seeds": [],
            "last_run_utc": None,
            "last_topic_id": None,
        }

    def _save_state(self, state: Dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=f".{self.state_path.name}.", suffix=".tmp", dir=self.state_path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(state, stream, indent=2, sort_keys=True)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp_name, self.state_path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    @contextmanager
    def _daemon_lock(self) -> Iterator[None]:
        lock_path = self.state_path.with_suffix(self.state_path.suffix + ".lock")
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a", encoding="utf-8") as lock_file:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError(f"Another corpus miner is using checkpoint {self.state_path}") from exc
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    # --- per-source circuit breaker (rate-limit etiquette) -------------------------------------------------
    BREAKER_THRESHOLD = 3          # consecutive throttle/server failures before a source is paused
    BREAKER_BASE_SECONDS = 900.0   # 15 min, doubled per consecutive trip
    BREAKER_MAX_SECONDS = 21600.0  # 6 h cap

    @staticmethod
    def _is_throttle_error(exc: Exception) -> bool:
        """True for 429/5xx/timeouts/connection errors; False for caller errors such as HTTP 400."""
        resp = getattr(exc, "response", None)
        code = getattr(resp, "status_code", None)
        if code is not None:
            return code in (408, 429) or code >= 500
        return True

    @staticmethod
    def _utcnow() -> _dt.datetime:
        return _dt.datetime.now(_dt.timezone.utc)

    def _breaker_open(self, state: Dict[str, Any], src: str) -> bool:
        until = (state.get("source_backoff") or {}).get(src, {}).get("until_utc")
        if not until:
            return False
        try:
            return self._utcnow() < _dt.datetime.fromisoformat(until)
        except ValueError:
            return False

    def _breaker_success(self, state: Dict[str, Any], src: str) -> None:
        state.setdefault("source_backoff", {}).pop(src, None)

    def _breaker_failure(self, state: Dict[str, Any], src: str, exc: Exception) -> None:
        if not self._is_throttle_error(exc):
            return
        b = state.setdefault("source_backoff", {}).setdefault(src, {})
        b["consecutive_failures"] = int(b.get("consecutive_failures", 0)) + 1
        if b["consecutive_failures"] >= self.BREAKER_THRESHOLD:
            trips = int(b.get("trips", 0))
            delay = min(self.BREAKER_MAX_SECONDS, self.BREAKER_BASE_SECONDS * (2 ** trips))
            b["trips"] = trips + 1
            b["until_utc"] = (self._utcnow() + _dt.timedelta(seconds=delay)).isoformat(timespec="seconds")
            b["last_delay_seconds"] = delay

    def mine_topic_step(
        self,
        topic: Dict[str, str],
        state: Dict[str, Any],
        *,
        log_stream=None,
        cycle_source_counts: Optional[Dict[str, int]] = None,
        cycle_source_errors: Optional[Dict[str, int]] = None,
    ) -> Dict[str, int]:
        tid = topic["id"]
        page_map = state.setdefault("source_pages", {}).setdefault(tid, {})
        legacy_page = int(state.get("topic_pages", {}).get(tid, 1))
        source_calls: List[tuple[str, int, int, Callable[[], List[Dict[str, Any]]]]] = []
        # Provider-native cursors (Europe PMC cursorMark). Stored beside, not inside, source_pages so
        # older code reading integer page cursors keeps working; old integer state simply restarts at "*".
        cursor_map = state.setdefault("source_cursors", {}).setdefault(tid, {})
        provider_next: Dict[str, Optional[str]] = {}

        def add_source(name: str, client, page_limit: int) -> None:
            if client is None:
                return
            if self._breaker_open(state, name):
                return  # source is cooling down after repeated throttling; keep its cursor untouched
            cap = max(1, min(self.max_pages_per_topic, page_limit))
            page = int(page_map.get(name, legacy_page))
            if page < 1 or page > cap:
                page = 1
            if name == "epmc" and hasattr(client, "search_papers_cursor"):
                cur = cursor_map.get(name)
                cur = cur if isinstance(cur, str) and cur else "*"
                if page == 1:
                    cur = "*"  # page wrapped/reset (or legacy integer cursor): restart provider cursor

                def call_epmc(client=client, cur=cur):
                    papers, nxt = client.search_papers_cursor(
                        topic["query"], limit=self.limit_per_query, cursor=cur
                    )
                    provider_next[name] = nxt
                    return papers

                source_calls.append((name, page, cap, call_epmc))
                return
            source_calls.append(
                (name, page, cap, lambda client=client, page=page: client.search_papers(
                    topic["query"], limit=self.limit_per_query, page=page
                ))
            )

        add_source("openalex", self.oa, self.max_pages_per_topic)
        add_source("epmc", self.epmc, self.max_pages_per_topic)
        if self.crossref is not None:
            add_source("crossref", self.crossref, self.max_pages_per_topic)
        if self.pubmed is not None:
            add_source("pubmed", self.pubmed, self.max_pages_per_topic)
        if self.arxiv is not None:
            add_source("arxiv", self.arxiv, min(self.max_pages_per_topic, 3))
        if self.semantic_scholar is not None:
            add_source("semantic_scholar", self.semantic_scholar, self.max_pages_per_topic)
        if self.doaj is not None:
            add_source("doaj", self.doaj, self.max_pages_per_topic)

        collected: List[List[Dict[str, Any]]] = []
        src_counts = state.setdefault("source_counts", {})
        source_status = state.setdefault("source_status", {}).setdefault(tid, {})
        source_errors = 0
        attempted = 0
        successful_pages: Dict[str, tuple[int, int]] = {}
        for i, (src_name, page, cap, fn) in enumerate(source_calls):
            if self._stop_requested:
                break
            attempted += 1
            status = source_status.setdefault(src_name, {})
            page_map[src_name] = page
            status["last_attempt_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
            status["last_page"] = page
            try:
                papers = fn()
                papers = [paper for paper in papers if paper.get("title")]
                status["last_success_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
                status["consecutive_failures"] = 0
                status.pop("last_error", None)
                successful_pages[src_name] = (page, cap)
                self._breaker_success(state, src_name)
                if papers:
                    collected.append(papers)
                    src_counts[src_name] = int(src_counts.get(src_name, 0)) + len(papers)
                    if cycle_source_counts is not None:
                        cycle_source_counts[src_name] = cycle_source_counts.get(src_name, 0) + len(papers)
            except Exception as exc:
                source_errors += 1
                self._breaker_failure(state, src_name, exc)
                status["consecutive_failures"] = int(status.get("consecutive_failures", 0)) + 1
                status["total_errors"] = int(status.get("total_errors", 0)) + 1
                status["last_error"] = f"{type(exc).__name__}: {exc}"
                state["errors_count"] = int(state.get("errors_count", 0)) + 1
                state["last_error"] = f"{tid}/{src_name}: {status['last_error']}"
                if cycle_source_errors is not None:
                    cycle_source_errors[src_name] = cycle_source_errors.get(src_name, 0) + 1
                if log_stream is not None:
                    print(f"[WARN] {state['last_error']}", file=log_stream, flush=True)
            self._save_state(state)
            if self._stop_requested:
                break
            if i + 1 < len(source_calls) and self.delay_seconds > 0 and not self._stop_requested:
                self._sleep(self.delay_seconds * random.uniform(0.9, 1.1))

        merged = merge_and_deduplicate(*collected) if collected else []
        source_errors_total = source_errors
        if not collected:
            if source_errors_total == len(source_calls) and source_calls:
                raise RuntimeError(f"All {len(source_calls)} sources failed for topic {tid}")
            ingest_stats = {"new": 0, "updated": 0, "unchanged": 0}
        else:
            ingest_stats = self.index.ingest_papers_detailed(
                merged,
                source=f"miner:{topic['domain']}",
            )
        for src_name, (page, cap) in successful_pages.items():
            page_map[src_name] = 1 if page >= cap else page + 1
            if src_name in provider_next:
                nxt = provider_next[src_name]
                if nxt is None:  # exhausted: wrap to the beginning
                    page_map[src_name] = 1
                    cursor_map.pop(src_name, None)
                elif page_map[src_name] == 1:
                    cursor_map.pop(src_name, None)
                else:
                    cursor_map[src_name] = nxt
            if src_name == "openalex":
                state.setdefault("topic_pages", {})[tid] = page_map[src_name]
        state["total_ingested_records"] = int(state.get("total_ingested_records", 0)) + sum(ingest_stats.values())
        state["last_topic_id"] = tid
        state["last_run_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        self._save_state(state)
        return {
            **ingest_stats,
            "source_errors": source_errors_total,
            "source_attempts": attempted,
        }

    def run_once(self, *, log_stream=None) -> Dict[str, Any]:
        with self._daemon_lock():
            return self._run_once(log_stream=log_stream)

    def _run_once(self, *, log_stream=None) -> Dict[str, Any]:
        """Run one pass across configured topics using an independent cursor per source."""
        state = self._load_state()
        cycle_stats = {"new": 0, "updated": 0, "unchanged": 0}
        cycle_source_counts: Dict[str, int] = {}
        cycle_source_errors: Dict[str, int] = {}
        topic_errors = 0
        topics_processed = 0
        for topic in self.topics:
            if self._stop_requested:
                break
            topics_processed += 1
            try:
                rep = self.mine_topic_step(
                    topic,
                    state,
                    log_stream=log_stream,
                    cycle_source_counts=cycle_source_counts,
                    cycle_source_errors=cycle_source_errors,
                )
                for key in cycle_stats:
                    cycle_stats[key] += rep[key]
                if log_stream is not None:
                    print(
                        f"[{state['last_run_utc']}] {topic['id']} ({topic['domain']}) "
                        f"-> new={rep['new']} updated={rep['updated']} unchanged={rep['unchanged']} "
                        f"(index total: {self.index.stats()['paper_count']})",
                        file=log_stream,
                        flush=True,
                    )
            except Exception as exc:
                topic_errors += 1
                state["last_topic_error"] = f"{topic['id']}: {type(exc).__name__}: {exc}"
                if log_stream is not None:
                    print(f"[WARN] {state['last_topic_error']}", file=log_stream, flush=True)
                if not self._stop_requested:
                    self._sleep(min(30.0, max(2.0, self.delay_seconds * 4.0)))

        cycle_complete = topics_processed >= len(self.topics) and not self._stop_requested
        if cycle_complete:
            state["cycles_completed"] = int(state.get("cycles_completed", 0)) + 1
            if cycle_stats["new"] > 0:
                state["consecutive_zero_new_cycles"] = 0
            else:
                state["consecutive_zero_new_cycles"] = int(state.get("consecutive_zero_new_cycles", 0)) + 1
        state["last_run_utc"] = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")
        citation_expand_added = 0
        citation_expand_seed = None
        if self.auto_expand_citations and cycle_complete and cycle_stats["new"] < 5:
            try:
                from .citation_expander import expand_seed_citations, top_openalex_seeds

                seen = set(state.get("expanded_seeds") or [])
                candidates = [s for s in top_openalex_seeds(db_path=self.db_path, limit=50) if s["paperId"] not in seen]
                if candidates:
                    citation_expand_seed = candidates[0]["paperId"]
                    ce_rep = expand_seed_citations(citation_expand_seed, db_path=self.db_path, limit=25)
                    citation_expand_added = int(ce_rep.get("added", 0))
                    cycle_stats["new"] += citation_expand_added
                    if citation_expand_added > 0:
                        state["consecutive_zero_new_cycles"] = 0
                    expanded_list = list(state.get("expanded_seeds") or []) + [citation_expand_seed]
                    state["expanded_seeds"] = expanded_list[-500:]
            except Exception as exc:
                state["last_citation_expand_error"] = f"{type(exc).__name__}: {exc}"
        fulltext_harvested = 0
        postprocess_errors: Dict[str, str] = {}
        if self.auto_harvest_fulltext and cycle_complete:
            try:
                from .fulltext_harvester import harvest_epmc_fulltext

                ft_rep = harvest_epmc_fulltext(
                    db_path=self.db_path,
                    limit=self.fulltext_batch_limit,
                    delay_seconds=min(self.delay_seconds, 1.5),
                )
                fulltext_harvested = int(ft_rep.get("passages_added", ft_rep.get("passages_indexed", 0)))
                pstats = ft_rep.get("stats") or ft_rep.get("passage_stats") or {}
                state["last_fulltext_passages"] = int(pstats.get("passage_count", 0))
                state.pop("last_fulltext_error", None)
            except Exception as exc:
                state["last_fulltext_error"] = f"{type(exc).__name__}: {exc}"
                postprocess_errors["fulltext"] = state["last_fulltext_error"]
        vectors_synced = 0
        if self.auto_sync_vectors and cycle_complete:
            try:
                from .vector_store import sync_from_literature_index
                vrep = sync_from_literature_index(db_path=self.db_path)
                vectors_synced = int(vrep.get("synced", 0))
                state["last_vector_count"] = int(vrep["stats"]["vector_count"])
                state.pop("last_vector_error", None)
            except Exception as exc:
                state["last_vector_error"] = f"{type(exc).__name__}: {exc}"
                postprocess_errors["vectors"] = state["last_vector_error"]
        state["last_cycle"] = {
            "completed": cycle_complete,
            "topics_processed": topics_processed,
            "topic_errors": topic_errors,
            "source_errors": cycle_source_errors,
            "source_records": cycle_source_counts,
            "new": cycle_stats["new"],
            "updated": cycle_stats["updated"],
            "unchanged": cycle_stats["unchanged"],
            "citation_expand_seed": citation_expand_seed,
            "citation_expand_added": citation_expand_added,
            "consecutive_zero_new_cycles": int(state.get("consecutive_zero_new_cycles", 0)),
            "postprocess_errors": postprocess_errors,
            "finished_utc": state["last_run_utc"],
        }
        self._save_state(state)
        return {
            "ok": topic_errors == 0 and not cycle_source_errors and not postprocess_errors and cycle_complete,
            "status": "exploratory_hypothesis_seed",
            "topics_processed": topics_processed,
            "cycle_complete": cycle_complete,
            "cycle_added": cycle_stats["new"],
            "new_records": cycle_stats["new"],
            "updated_records": cycle_stats["updated"],
            "unchanged_records": cycle_stats["unchanged"],
            "citation_expand_seed": citation_expand_seed,
            "citation_expand_added": citation_expand_added,
            "consecutive_zero_new_cycles": int(state.get("consecutive_zero_new_cycles", 0)),
            "topic_errors": topic_errors,
            "source_errors": cycle_source_errors,
            "source_records": cycle_source_counts,
            "postprocess_errors": postprocess_errors,
            "fulltext_passages_added": fulltext_harvested,
            "vectors_synced": vectors_synced,
            "source_counts": state.get("source_counts", {}),
            "stats": self.index.stats(),
            "state_path": str(self.state_path),
            "cycles_completed": state["cycles_completed"],
        }

    def run_forever(self, *, max_cycles: Optional[int] = None, log_stream=None) -> int:
        """Indefinite polite background mining loop with graceful SIGTERM/SIGINT shutdown."""
        out = log_stream if log_stream is not None else sys.stdout

        def _handle_stop(_signum, _frame):
            self._stop_requested = True
            print("[miner] Shutdown signal received; finishing current step cleanly.", file=out, flush=True)

        installed_signals: Dict[int, Any] = {}
        try:
            for signum in (signal.SIGTERM, signal.SIGINT):
                installed_signals[signum] = signal.signal(signum, _handle_stop)
        except ValueError:
            for signum, handler in installed_signals.items():
                signal.signal(signum, handler)
            installed_signals.clear()

        done = 0
        try:
            with self._daemon_lock():
                while not self._stop_requested:
                    rep = self._run_once(log_stream=out)
                    done += 1
                    print(
                        f"[miner] Cycle {rep['cycles_completed']} "
                        f"({'complete' if rep['cycle_complete'] else 'interrupted'}): "
                        f"new={rep['new_records']} updated={rep['updated_records']} "
                        f"index={rep['stats']['paper_count']} topic-errors={rep['topic_errors']} "
                        f"source-errors={sum(rep['source_errors'].values())}",
                        file=out,
                        flush=True,
                    )
                    if max_cycles is not None and done >= max_cycles:
                        break
                    if not self._stop_requested and self.cycle_sleep_seconds > 0:
                        # Sleep in short increments so SIGTERM exits promptly
                        remaining = self.cycle_sleep_seconds
                        while remaining > 0 and not self._stop_requested:
                            step = min(5.0, remaining)
                            self._sleep(step)
                            remaining -= step
        finally:
            for signum, handler in installed_signals.items():
                signal.signal(signum, handler)
        return 0
