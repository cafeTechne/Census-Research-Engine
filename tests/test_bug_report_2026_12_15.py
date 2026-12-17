"""Regression tests for BUG_REPORT 2026-12-15 (no network; all state in tmp_path)."""
from __future__ import annotations

import pickle
import stat
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from census.manifest import run as runmod
from census.workflows_screens import aggregate_pums_areas
from layer_b_openscholar.epmc_client import EuropePMCClient


# ---- 1. Europe PMC cursorMark pagination ------------------------------------------------------
def _rec(i):
    return {"title": f"Paper {i}", "doi": f"10.1/{i}", "pmid": str(i)}


def test_epmc_sends_cursormark_and_returns_next():
    calls = []

    def http_get(url, params, headers):
        calls.append(dict(params))
        if params["cursorMark"] == "*":
            return {"resultList": {"result": [_rec(1)]}, "nextCursorMark": "AAA"}
        if params["cursorMark"] == "AAA":
            return {"resultList": {"result": [_rec(2)]}, "nextCursorMark": "AAA"}  # unchanged -> end
        raise AssertionError(params)

    c = EuropePMCClient(http_get=http_get)
    papers, nxt = c.search_papers_cursor("q", cursor=None)
    assert calls[0]["cursorMark"] == "*" and nxt == "AAA" and len(papers) == 1
    papers, nxt = c.search_papers_cursor("q", cursor=nxt)
    assert calls[1]["cursorMark"] == "AAA" and nxt is None


def test_epmc_absent_next_cursor_stops():
    c = EuropePMCClient(http_get=lambda u, p, h: {"resultList": {"result": [_rec(1)]}})
    assert c.search_papers_cursor("q")[1] is None


def test_miner_persists_cursor_and_accepts_old_integer_state(tmp_path):
    from layer_b_openscholar.corpus_miner import CorpusMiner

    seen = []

    def http_get(url, params, headers):
        seen.append(params["cursorMark"])
        nxt = {"*": "C1", "C1": "C2"}.get(params["cursorMark"])
        d = {"resultList": {"result": [_rec(len(seen))]}}
        if nxt:
            d["nextCursorMark"] = nxt
        return d

    class Empty:
        def search_papers(self, *a, **k):
            return []

    import inspect
    kw = {}
    sig = inspect.signature(CorpusMiner.__init__).parameters
    for name, val in (("db_path", tmp_path / "idx.sqlite"), ("state_path", tmp_path / "state.json"),
                      ("cache_dir", tmp_path / "cache"), ("openalex_client", Empty()),
                      ("epmc_client", EuropePMCClient(http_get=http_get)), ("delay_seconds", 0)):
        if name in sig:
            kw[name] = val
    miner = CorpusMiner(**kw)
    topic = {"id": "t1", "query": "q", "domain": "d"}
    # old-format state written by the previous daemon: integer page cursors only
    state = {"source_pages": {"t1": {"epmc": 3, "openalex": 1}}, "topic_pages": {"t1": 1}}
    miner.mine_topic_step(topic, state)
    assert seen[0] == "*"  # legacy integer accepted, provider cursor restarts
    assert state["source_cursors"]["t1"]["epmc"] == "C1" and state["source_pages"]["t1"]["epmc"] == 4
    miner.mine_topic_step(topic, state)
    assert seen[1] == "C1" and state["source_cursors"]["t1"]["epmc"] == "C2"
    miner.mine_topic_step(topic, state)  # C2 has no nextCursorMark -> wraps
    assert seen[2] == "C2" and "epmc" not in state["source_cursors"]["t1"]
    assert state["source_pages"]["t1"]["epmc"] == 1


# ---- 2. PUMS output_format ----------------------------------------------------------------------
def _pums(tmp_path):
    rng = np.random.default_rng(0)
    n = 60
    df = pd.DataFrame({"GEOID": ["A", "B", "C"] * (n // 3), "PWGTP": rng.integers(10, 50, n)})
    for r in range(1, 81):
        df[f"PWGTP{r}"] = df["PWGTP"] + rng.integers(-3, 4, n)
    df["x"] = rng.integers(0, 2, n)
    p = tmp_path / "pums.csv"
    df.to_csv(p, index=False)
    return str(p)


SPECS = [{"name": "tot", "kind": "total"}]


def test_replicate_dict_passes_through(tmp_path):
    res = aggregate_pums_areas(_pums(tmp_path), "GEOID", SPECS, output_format="replicate_dict")
    assert res["ok"] and set(res["replicates"]) == {"tot"}
    assert len(res["replicates"]["tot"]) == 3 and len(res["replicates"]["tot"][0]) == 80


def test_wide_and_long_still_work(tmp_path):
    path = _pums(tmp_path)
    wide = aggregate_pums_areas(path, "GEOID", SPECS, output_format="wide_screener")
    assert "tot_rep1" in wide["table_columns"]
    long = aggregate_pums_areas(path, "GEOID", SPECS, output_format="long")
    assert "variable" in long["table_columns"]


def test_bad_output_format_raises(tmp_path):
    with pytest.raises(ValueError):
        aggregate_pums_areas(_pums(tmp_path), "GEOID", SPECS, output_format="bogus")


# ---- 3/4. checkpoints ---------------------------------------------------------------------------
def _ck(tmp_path, coords=None, h="manifest-hash"):
    state = SimpleNamespace(out=tmp_path / "out", frame=pd.DataFrame({"a": [1, 2]}), work_reps=None,
                            h=h, coords=coords, checkpoint_log=None)
    state.out.mkdir(exist_ok=True)
    return runmod._Checkpoint(state)


@pytest.fixture(autouse=True)
def _keyfile(tmp_path, monkeypatch):
    monkeypatch.setenv("CENSUS_CHECKPOINT_KEY_FILE", str(tmp_path / "keys" / "checkpoint.key"))


A = {"id": "an1", "method": "x"}


def test_roundtrip_and_key_file_mode(tmp_path):
    ck = _ck(tmp_path)
    ck.save(A, {"v": 1}, [])
    assert _ck(tmp_path).load(A) == ({"v": 1}, [])
    assert stat.S_IMODE((tmp_path / "keys" / "checkpoint.key").stat().st_mode) == 0o600


class _Boom:
    def __init__(self, marker):
        self.marker = marker

    def __reduce__(self):
        return (open, (self.marker, "w"))


def test_unauthenticated_pickle_never_loaded(tmp_path):
    marker = tmp_path / "pwned"
    ck = _ck(tmp_path)
    (ck.folder / "an1.pkl").write_bytes(pickle.dumps(_Boom(str(marker))))
    with pytest.warns(UserWarning):
        assert ck.load(A) is None
    assert not marker.exists()


def test_tampered_checkpoint_not_unpickled(tmp_path):
    marker = tmp_path / "pwned2"
    ck = _ck(tmp_path)
    ck.save(A, {"v": 1}, [])
    path = ck.folder / "an1.pkl"
    mac = path.read_bytes()[:32]
    path.write_bytes(mac + pickle.dumps(_Boom(str(marker))))  # valid-looking MAC for a different payload
    with pytest.warns(UserWarning):
        assert ck.load(A) is None
    assert not marker.exists()


def test_key_changes_with_coords_and_version(tmp_path, monkeypatch):
    c1 = pd.DataFrame({"lat": [1.0, 2.0], "lon": [3.0, 4.0]})
    c2 = pd.DataFrame({"lat": [1.0, 2.5], "lon": [3.0, 4.0]})
    k_none, k1, k2 = _ck(tmp_path)._key(A), _ck(tmp_path, c1)._key(A), _ck(tmp_path, c2)._key(A)
    assert len({k_none, k1, k2}) == 3
    assert _ck(tmp_path, c1)._key(A) == k1
    monkeypatch.setattr("census.__version__", "999.0.0")
    assert _ck(tmp_path, c1)._key(A) != k1


# ---- rate-limit circuit breaker ------------------------------------------------------------------
class _HttpErr(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.response = SimpleNamespace(status_code=code)


def _breaker_miner(tmp_path, oa):
    import inspect
    from layer_b_openscholar.corpus_miner import CorpusMiner

    class Empty:
        def search_papers(self, *a, **k):
            return []

    sig = inspect.signature(CorpusMiner.__init__).parameters
    kw = {}
    for name, val in (("db_path", tmp_path / "idx.sqlite"), ("state_path", tmp_path / "state.json"),
                      ("cache_dir", tmp_path / "cache"), ("openalex_client", oa),
                      ("epmc_client", Empty()), ("delay_seconds", 0)):
        if name in sig:
            kw[name] = val
    return CorpusMiner(**kw)


def test_breaker_pauses_throttled_source_and_keeps_cursor(tmp_path):
    calls = []

    class Throttled:
        def search_papers(self, *a, **k):
            calls.append(1)
            raise _HttpErr(429)

    miner = _breaker_miner(tmp_path, Throttled())
    topic = {"id": "t1", "query": "q", "domain": "d"}
    state = {"source_pages": {"t1": {"openalex": 5}}}
    for _ in range(3):
        miner.mine_topic_step(topic, state)
    assert len(calls) == 3 and "until_utc" in state["source_backoff"]["openalex"]
    miner.mine_topic_step(topic, state)
    assert len(calls) == 3  # paused: no request sent
    assert state["source_pages"]["t1"]["openalex"] == 5  # cursor untouched
    # cooldown over -> one probe; failing again doubles the delay
    state["source_backoff"]["openalex"]["until_utc"] = "2000-01-01T00:00:00+00:00"
    first = state["source_backoff"]["openalex"]["last_delay_seconds"]
    miner.mine_topic_step(topic, state)
    assert len(calls) == 4 and state["source_backoff"]["openalex"]["last_delay_seconds"] == first * 2


def test_breaker_ignores_bad_request_and_resets_on_success(tmp_path):
    mode = {"err": 400}

    class Flaky:
        def search_papers(self, *a, **k):
            if mode["err"]:
                raise _HttpErr(mode["err"])
            return []

    miner = _breaker_miner(tmp_path, Flaky())
    topic = {"id": "t1", "query": "q", "domain": "d"}
    state = {}
    for _ in range(4):
        miner.mine_topic_step(topic, state)
    assert not state.get("source_backoff", {}).get("openalex")  # HTTP 400 never trips the breaker
    mode["err"] = 503
    miner.mine_topic_step(topic, state)
    mode["err"] = 0
    miner.mine_topic_step(topic, state)
    assert "openalex" not in state["source_backoff"]
