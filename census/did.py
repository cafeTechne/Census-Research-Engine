# SPDX-License-Identifier: AGPL-3.0-or-later
"""Difference-in-differences on ACS area-level estimates (PLAN_ROUND_10.md workstream D).

Model for area i in non-overlapping period t (two-way fixed effects)::

    y_it = alpha_i + lambda_t + delta' w_it + u_it + e_it
    u_it ~ N(0, A)        area-by-period model error (estimated, REML)
    e_it ~ N(0, D_it)     ACS sampling error, D_it = SE_it^2 known

``w_it`` is ``treated_i * post_t`` (``design="two_group"``) or one
indicator ``treated_i * 1[t = k]`` per non-reference period k
(``design="event"``; leads before treatment, lags after). Area effects are
removed exactly by differencing against a reference period r (default: the
last pre-treatment period): for each area the K-1 differences have
covariance A (I + J) + diag(D_it) + D_ir J, independent across areas, so
GLS/REML on the differences equals GLS/REML of the fixed-effects model. A is
estimated by REML with the one-dimensional maximizer of census.sae (the
Fay-Herriot likelihood with block-diagonal V). Sampling errors are
independent across periods only when the ACS periods share no sample years,
so the Round 8 overlap check (census.trends.overlap_design_check) is
enforced: overlapping periods raise ValueError.

Interval targets as in census.models: "population" (default; se_model from
GLS with estimated A, which includes the known sampling variances) and
"these_areas" (se_sampling from 80 replicate GLS refits; needs replicates).

Serial correlation (PLAN_ROUND_11 Q1/D8). The model assumes the area-by-
period errors u_it are independent across periods given the area and period
effects. Bertrand, Duflo & Mullainathan (2004, QJE 119(1), 249-275) showed
that serially correlated shocks make conventional DiD SEs far too small in long
panels, and Cameron & Miller (2015, JHR 50(2), 317-372) recommend
cluster-robust SEs then. ACS DiD panels are short: non-overlapping 5-year
releases give 2 to 4 periods (e.g. 2009/2014/2019/2024). Measured 90%
coverage with AR(1) u_it (census.simulation.study_did_serial, 150 areas, known
sampling variances; 1000 repetitions for "population", 200 for
"these_areas"; event rows pool 3 effect terms per repetition). The
these_areas target is the estimator's weighting rule applied to the true
area-period values: the GLS DiD with the estimator's full-sample REML A
(under AR(1) the working covariance is misspecified, so the generating
variance is not the estimator's weight):

    layout     design     rho=0.0  rho=0.5  rho=0.8   target
    2 periods  two_group  0.872    0.902    0.897     population
    4 periods  two_group  0.887    0.896    0.905     population
    4 periods  event      0.887    0.898    0.897     population
    2 periods  two_group  0.930    0.965    0.915     these_areas
    4 periods  two_group  0.940    0.940    0.900     these_areas
    4 periods  event      0.905    0.922    0.898     these_areas

No configuration falls below 0.88 at rho 0.5 or 0.8 (MC SE about 0.01 for
population, 0.012-0.021 for these_areas): with
2 periods the single difference absorbs any correlation into A, and with 4
periods the misspecified block covariance changes the GLS weights but not the
validity of the variance. A CR1 cluster-by-area sandwich (Liang-Zeger with
G/(G-1)(N-1)/(N-K)) was measured and did no better (0.873-0.909, 0.881-0.883
at rho=0), so no cluster option is offered; the independence assumption
above is stated in results instead. Panels with more than 4 periods (not
possible with non-overlapping 5-year ACS releases; possible with 1-year
releases) are not validated: results then carry a "SERIAL CORRELATION NOT
VALIDATED" note instead of the validation note.

AR(1) sensitivity of the default intervals (PLAN_ROUND_13 C2; report only,
owner decision D13-3; census.simulation.study_did_ar1_sensitivity, run with
``scripts/inference_validation.py --studies did_ar1_sensitivity``). The
did_two_group / did_event study designs (150 areas; 4 periods two_group, 5
periods event with 2 leads and 2 lags; population target, 1000 repetitions
per cell, MC SE about 0.01 two_group and 0.006 event) with stationary AR(1)
u_it, 90% coverage:

    design            rho=0.0  rho=0.3  rho=0.6  rho=0.9
    two_group (4 p)   0.914    0.892    0.882    0.896
    event (5 p)       0.890    0.913    0.899    0.896
    PT test 1 - size  0.879    0.904    0.914    0.906

No degradation with rho was observed in these short panels; the
independence assumption is still the stated model scope (no clustered-SE
option), and the 5-period event panel carries the "NOT VALIDATED" note above
because that note counts periods, not this study.

Parallel trends: with at least three pre-treatment periods the event-style
leads (pre-period treated-control differences relative to the reference) are
tested jointly (Wald chi-square); a non-rejection is not proof of parallel
trends.

Reference reproduction (tests/test_did.py): Card & Krueger (1994), AER
84(4):772-793, Table 3 (FTE employment, NJ vs PA, mean and SE by state and
wave): DiD 2.76 (SE 1.36) from the change estimates.
"""

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats as sps

from .models import INTERVAL_TARGETS, _table
from .multilevel import BlockGLS
from .results import (SOURCE_MODEL, SOURCE_SAMPLING_MODEL, SOURCE_SAMPLING_REPLICATE, ModelResult,
                      check_refit_count, check_replicate_policy, precheck_replicates,
                      replicate_completeness)
from .sae import _maximize
from .trends import PERIOD_YEARS, overlap_design_check
from .variance import REPLICATE_COLUMNS, REPLICATE_COUNT, REPLICATE_FACTOR

DESIGNS = ("two_group", "event")
# Largest panel (number of periods) covered by the PLAN_ROUND_11 Q1 AR(1) coverage study.
SERIAL_VALIDATED_PERIODS = 4
REFERENCES = [
    "Card, D. & Krueger, A.B. (1994). Minimum wages and employment. AER 84(4), 772-793, Table 3.",
    "Angrist, J.D. & Pischke, J.-S. (2009). Mostly Harmless Econometrics, sec. 5.2.",
    "Fay, R.E. & Herriot, R.A. (1979). JASA 74(366), 269-277 (known sampling variances).",
]


def _did_vfun(theta, cls):
    A = float(theta[0])
    n = cls["D"].shape[1]
    V = np.broadcast_to((A + cls["Dr"][:, :1])[:, :, None], (cls["Dr"].shape[0], n, n)).copy()
    V[:, np.arange(n), np.arange(n)] += A + cls["D"]
    return V


def _wald(b: np.ndarray, cov: np.ndarray) -> Dict[str, float]:
    stat = float(b @ np.linalg.solve(cov, b))
    df = len(b)
    return {"chi2": stat, "df": df, "p_value": float(sps.chi2.sf(stat, df))}


class _Prepared:
    pass


def _prepare(frame, outcome, treated, period, unit, treatment_period, se, design, reference, period_years):
    for c in (outcome, treated, period, unit):
        if c not in frame.columns:
            raise KeyError(f"column {c!r} not in frame")
    se_col = se if se is not None else (f"{outcome}_se" if f"{outcome}_se" in frame.columns else None)
    if se_col is not None and se_col not in frame.columns:
        raise KeyError(f"SE column {se_col!r} not in frame")
    cols = [unit, period, outcome, treated] + ([se_col] if se_col else [])
    data = frame[cols].dropna().copy()
    if se_col:
        sampling_se_values = data[se_col].to_numpy(float)
        if not np.isfinite(sampling_se_values).all() or np.any(sampling_se_values < 0):
            raise ValueError("sampling SEs must be finite and non-negative")
    data[unit] = data[unit].astype(str)
    data[period] = data[period].astype(int)
    if data.duplicated([unit, period]).any():
        raise ValueError("more than one row per unit and period")
    tr = data.groupby(unit)[treated].nunique()
    if (tr > 1).any():
        raise ValueError(f"treatment indicator varies within unit for {int((tr > 1).sum())} unit(s)")
    data[treated] = data[treated].astype(float)
    if not set(data[treated].unique()) <= {0.0, 1.0}:
        raise ValueError("treated must be 0/1")
    periods = sorted(data[period].unique().tolist())
    overlap = overlap_design_check(periods, period_years)
    if overlap["overlapping"]:
        raise ValueError(
            "ACS periods overlap (shared sample years), so sampling errors are correlated across periods and "
            f"the DiD variance would be wrong. Use non-overlapping releases, e.g. {overlap['suggested_nonoverlapping']}. "
            + " ".join(overlap["notes"]))
    if treatment_period is None:
        raise ValueError("treatment_period (first post-treatment period) is required")
    pre = [p for p in periods if p < treatment_period]
    post = [p for p in periods if p >= treatment_period]
    if not pre or not post:
        raise ValueError(f"need at least one pre and one post period around {treatment_period}; have {periods}")
    ref = pre[-1] if reference is None else int(reference)
    if ref not in periods:
        raise ValueError(f"reference period {ref} not in data periods {periods}")
    if design == "two_group" and ref >= treatment_period:
        # The two-group regressor treated * post is only correct when the
        # reference is pre-treatment; a post-treatment reference would leave a
        # singular or mis-differenced design (PLAN_ROUND_11 C6, decision D5).
        raise ValueError(
            f"reference period {ref} is not before treatment_period {treatment_period}; the two-group DiD "
            f"needs a pre-treatment reference (one of {pre})")
    if data[treated].nunique() < 2:
        raise ValueError("need both treated and control units")
    P = _Prepared()
    P.__dict__.update(data=data, se_col=se_col, periods=periods, pre=pre, post=post, ref=ref, overlap=overlap)
    return P


def _differences(P, outcome, treated, period, unit, design, y_override=None):
    data = P.data
    y = data[outcome].to_numpy(float) if y_override is None else y_override
    D = data[P.se_col].to_numpy(float) ** 2 if P.se_col else np.zeros(len(data))
    t = data[period].to_numpy(int)
    u = data[unit].to_numpy()
    is_ref = t == P.ref
    ref_y = pd.Series(y[is_ref], index=u[is_ref])
    ref_D = pd.Series(D[is_ref], index=u[is_ref])
    keep = (~is_ref) & pd.Series(u).isin(ref_y.index).to_numpy()
    dy = y[keep] - ref_y.reindex(u[keep]).to_numpy()
    others = [p for p in P.periods if p != P.ref]
    tk, Tk = t[keep], data[treated].to_numpy(float)[keep]
    cols, names = [], []
    for p in others:
        cols.append((tk == p).astype(float))
        names.append(f"period[{p}]")
    effect_terms = []
    if design == "two_group":
        cols.append(Tk * (tk >= min(P.post)))
        names.append("did")
        effect_terms.append("did")
    else:
        for p in others:
            nm = f"{'lead' if p < min(P.post) else 'lag'}[{p}]"
            cols.append(Tk * (tk == p))
            names.append(nm)
            effect_terms.append(nm)
    X = np.column_stack(cols)
    return {"dy": dy, "X": X, "names": names, "effects": effect_terms, "unit": u[keep], "D": D[keep],
            "Dr": ref_D.reindex(u[keep]).to_numpy(), "keep": keep,
            "n_dropped_units": int(len(set(u)) - len(ref_y.index))}


def _fit(diff, method):
    eng = BlockGLS(diff["unit"], diff["dy"], diff["X"], _did_vfun, D=diff["D"], extra={"Dr": diff["Dr"]})
    scale = float(np.var(diff["dy"])) if len(diff["dy"]) > 1 else 1.0
    upper = max(scale * 10.0, float(np.max(diff["D"] + diff["Dr"])) * 10.0 if len(diff["D"]) else 0.0, 1e-12)
    A = _maximize(lambda a: eng.loglik(np.array([a]), method), upper)
    sol = eng._solve(np.array([A]), keep=True)
    return eng, A, sol


def difference_in_differences(
    frame: pd.DataFrame,
    outcome: str,
    treated: str,
    treatment_period: int,
    period: str = "Year",
    unit: str = "GEOID",
    se: Optional[str] = None,
    design: str = "two_group",
    reference: Optional[int] = None,
    replicates: Optional[pd.DataFrame] = None,
    target: str = "population",
    confidence_level: float = 0.90,
    period_years: int = PERIOD_YEARS,
    method: str = "REML",
    max_failed_replicates: int = 0,
    replicate_refit: str = "full",
    replicate_policy: str = "flag",
) -> ModelResult:
    """Two-group or event-style DiD on area-level estimates with known variances.

    ``frame``: one row per unit and period (``period`` = ACS release end
    year), with ``outcome``, its SE (``se``, default "<outcome>_se" if present;
    without SEs D = 0 and A absorbs all noise), and a time-invariant 0/1
    ``treated``. ``treatment_period``: first post-treatment period.
    ``period_years``: 5 for ACS 5-year releases, 1 for 1-year.
    ``replicates``: long frame with GEOID, Year, variable (= outcome) and
    rep_1..rep_80. ``replicate_refit``: "full" (default) re-estimates A in
    every replicate refit, replicating the whole estimator (Wolter 2007,
    Introduction to Variance Estimation, 2nd ed., ch. 4); "gls" holds A at
    its full-sample value, which understates se_sampling because the GLS
    weights depend on the data (validated coverage 0.875 vs 0.90 nominal).
    ``replicate_policy``: "flag" (default) records failed refits (up to
    ``max_failed_replicates``) and unit-periods without replicates in
    diagnostics["replicates_incomplete"]; "strict" raises ValueError
    (census.results.replicate_completeness, PLAN_ROUND_11 Q2/D7).
    se_model assumes area-by-period errors independent across periods; with
    AR(1) errors (rho up to 0.8) on 2-4 non-overlapping periods coverage was
    measured at 0.896-0.905, so no cluster-robust option is needed (module
    docstring, PLAN_ROUND_11 Q1/D8). Panels with more than 4 periods were
    not validated and get a "SERIAL CORRELATION NOT VALIDATED" note.
    Returns a ModelResult whose coefficients include the
    period effects and the DiD term(s) ("did", or "lead[...]"/"lag[...]").
    """
    method = method.upper()
    check_replicate_policy(replicate_policy)
    if design not in DESIGNS:
        raise ValueError(f"design must be one of {DESIGNS}")
    if target not in INTERVAL_TARGETS:
        raise ValueError(f"target must be one of {INTERVAL_TARGETS}")
    if target == "these_areas" and (replicates is None or not len(replicates)):
        raise ValueError("target='these_areas' needs replicates (se_sampling)")
    if replicate_refit not in ("full", "gls"):
        raise ValueError("replicate_refit must be 'full' or 'gls'")
    P = _prepare(frame, outcome, treated, period, unit, treatment_period, se, design, reference, period_years)
    diff = _differences(P, outcome, treated, period, unit, design)
    if diff["X"].shape[0] <= diff["X"].shape[1]:
        raise ValueError("not enough area-period differences for the number of parameters")
    eng, A, sol = _fit(diff, method)
    names = diff["names"]
    params = pd.Series(sol["beta"], index=names)
    se_model = pd.Series(np.sqrt(np.diag(sol["Q"])), index=names)
    notes: List[str] = []
    sources = [SOURCE_MODEL] + ([SOURCE_SAMPLING_MODEL] if P.se_col else [])
    if diff["n_dropped_units"]:
        notes.append(f"{diff['n_dropped_units']} unit(s) without the reference period {P.ref} dropped")
    if not P.se_col:
        notes.append("no SE column: sampling error is not modelled separately (absorbed into A)")
    # Sampling covariance in the difference metric includes the shared reference-period error.
    S = _diff_sampling_cov(eng, sol, diff) if P.se_col else np.zeros_like(sol["Q"])
    diagnostics: Dict[str, Any] = {
        "A_area_period_var": A, "reference_period": P.ref, "pre_periods": P.pre, "post_periods": P.post,
        "overlap_check": P.overlap, "n_units": int(len(set(diff["unit"]))),
        "se_sampling_analytic": dict(zip(names, np.sqrt(np.clip(np.diag(S), 0, None)).tolist())),
    }
    se_sampling = pd.Series(np.nan, index=names)
    method_label = "gls_reml"
    if replicates is not None and len(replicates):
        se_sampling, rep_notes = _replicate_se(P, diff, eng, A, sol, replicates, outcome, treated, period, unit,
                                               design, params, replicate_refit, method, replicate_policy,
                                               max_failed_replicates, diagnostics, notes)
        notes += rep_notes
        sources.append(SOURCE_SAMPLING_REPLICATE)
        method_label = f"gls_reml_replicate_{replicate_refit}"
    table = _table(params, se_model, se_sampling, confidence_level, target)
    table["role"] = ["effect" if n in diff["effects"] else "period" for n in names]
    # Parallel-trends diagnostic from the event-style leads.
    if len(P.pre) >= 3:
        ev = diff if design == "event" else _differences(P, outcome, treated, period, unit, "event")
        if design == "event":
            evb, evQ = sol["beta"], sol["Q"]
        else:
            _, _, evsol = _fit(ev, method)
            evb, evQ = evsol["beta"], evsol["Q"]
        idx = [i for i, n in enumerate(ev["names"]) if n.startswith("lead[")]
        pt = _wald(evb[idx], evQ[np.ix_(idx, idx)])
        pt.update({"leads": [ev["names"][i] for i in idx], "estimates": evb[idx].tolist(),
                   "note": "joint Wald test that pre-period treated-control differences equal the reference "
                           "period's (population SEs); failing to reject is not proof of parallel trends"})
        diagnostics["parallel_trends"] = pt
        if pt["p_value"] < 1 - confidence_level:
            notes.append(f"PARALLEL TRENDS: pre-period leads differ jointly (p={pt['p_value']:.3g}); the DiD "
                         "estimate may be biased")
    else:
        diagnostics["parallel_trends"] = None
        notes.append(f"parallel-trends diagnostic needs >= 3 non-overlapping pre-periods (have {len(P.pre)})")
    diagnostics["interval_target"] = target
    n_periods = len(P.periods)
    if n_periods <= SERIAL_VALIDATED_PERIODS:
        notes.append("se_model assumes area-by-period errors independent across periods (validated with AR(1) "
                     "errors up to rho=0.8 on 2-4 non-overlapping periods; see census.did)")
    else:
        notes.append(f"SERIAL CORRELATION NOT VALIDATED: se_model assumes area-by-period errors independent across "
                     f"periods; coverage was validated only for 2-{SERIAL_VALIDATED_PERIODS} periods and this panel "
                     f"has {n_periods}. With serially correlated shocks over more periods conventional DiD SEs can "
                     "be understated (Bertrand, Duflo & Mullainathan 2004, QJE 119(1):249-275)")
    notes.append(f"intervals and p-values use the '{target}' target")
    return ModelResult(
        model_type=f"did_{design}", formula=f"{outcome} ~ unit FE + period FE + treated x post ({design})",
        n_obs=int(len(P.data)), coefficients=table, method=method_label, uncertainty_sources=sources,
        confidence_level=confidence_level, notes=notes, diagnostics=diagnostics,
        provenance={"references": REFERENCES, "period_years": period_years, "treatment_period": treatment_period,
                    "unit": unit, "period": period, "se_column": P.se_col, "method": method})


def _diff_sampling_cov(eng: BlockGLS, sol, diff) -> np.ndarray:
    """Q X'V^-1 S V^-1 X Q with S = diag(D_it) + D_ir J per unit (sampling part of Var(dy))."""
    p = eng.p
    M = np.zeros((p, p))
    for cls, Vi in zip(eng.classes, sol["vinv"]):
        n = cls["D"].shape[1]
        S = np.broadcast_to(cls["Dr"][:, :1, None], (cls["Dr"].shape[0], n, n)).copy()
        S[:, np.arange(n), np.arange(n)] += cls["D"]
        W = Vi @ eng.X[cls["idx"]]
        M += np.einsum("mnp,mnk,mkq->pq", W, S, W)
    return sol["Q"] @ M @ sol["Q"]


def _refit_A(eng: BlockGLS, dy: np.ndarray, A0: float, method: str) -> float:
    """Re-estimate A for replicate data, searching log A near the full-sample value."""
    from scipy import optimize
    f = lambda a: eng.loglik(np.array([a]), method, dy)  # noqa: E731
    if A0 <= 0:
        cand = [0.0] + list(np.geomspace(1e-6, 1.0, 13) * max(float(np.var(dy)), 1e-12))
        return float(max(cand, key=f)) if max(f(c) for c in cand) > f(0.0) else 0.0
    res = optimize.minimize_scalar(lambda t: -f(float(np.exp(t))), bounds=(np.log(A0) - 3, np.log(A0) + 3),
                                   method="bounded", options={"xatol": 1e-6})
    a = float(np.exp(res.x))
    return 0.0 if f(0.0) >= f(a) else a


def _replicate_se(P, diff, eng, A, sol, replicates, outcome, treated, period, unit, design, params,
                  replicate_refit="full", method="REML", replicate_policy="flag", max_failed=0,
                  diagnostics=None, notes=None):
    rep = replicates[replicates["variable"] == outcome] if "variable" in replicates.columns else replicates
    if not len(rep) or (period not in rep.columns and "Year" not in rep.columns):
        raise ValueError(f"replicates need GEOID, {period}, variable={outcome!r} and rep_1..rep_80")
    pcol = period if period in rep.columns else "Year"
    ucol = unit if unit in rep.columns else "GEOID"
    rep = rep.assign(**{ucol: rep[ucol].astype(str), pcol: rep[pcol].astype(int)}).set_index([ucol, pcol])
    key = pd.MultiIndex.from_arrays([P.data[unit].to_numpy(), P.data[period].to_numpy(int)])
    R = rep[REPLICATE_COLUMNS].reindex(key).to_numpy(float, copy=True)
    miss = ~np.isfinite(R).all(axis=1)
    y0 = P.data[outcome].to_numpy(float)
    n_fixed = int(miss.sum())
    fixed = {outcome: n_fixed} if n_fixed else None
    precheck_replicates(replicate_policy, rows_held_fixed=fixed, context="difference_in_differences")
    if miss.any():
        R[miss] = y0[miss, None]
    coefs, failed = [], 0
    for r in range(REPLICATE_COUNT):
        try:
            d = _differences(P, outcome, treated, period, unit, design, y_override=R[:, r])
            if replicate_refit == "gls":
                coefs.append(eng.gls(np.array([A]), d["dy"], None, sol["vinv"]))
            else:
                coefs.append(eng.gls(np.array([_refit_A(eng, d["dy"], A, method)]), d["dy"]))
        except Exception:  # noqa: BLE001
            failed += 1
    replicate_completeness(replicate_policy, failed_refits=failed, rows_held_fixed=fixed,
                           context="difference_in_differences", diagnostics=diagnostics, notes=notes)
    check_refit_count(failed, len(coefs), max_failed, "difference_in_differences")
    B = np.vstack(coefs)
    se = pd.Series(np.sqrt(REPLICATE_FACTOR * ((B - params.to_numpy(float)) ** 2).sum(axis=0)), index=params.index)
    return se, ["replicate refits hold A at its full-sample value (GLS linearization; understates se_sampling)"
                if replicate_refit == "gls" else "replicate refits re-estimate A (full replication of the estimator)"]


def did_from_changes(changes: Sequence[float], change_ses: Sequence[float], treated: Sequence[int],
                     confidence_level: float = 0.90) -> Dict[str, float]:
    """Two-group DiD from per-group change estimates and their SEs (independent groups).

    delta = change_treated - change_control, SE = sqrt(se_t^2 + se_c^2). This is
    the published-table special case (one aggregate per group), e.g. Card &
    Krueger (1994) Table 3, row 3.
    """
    c = np.asarray(changes, float)
    s = np.asarray(change_ses, float)
    t = np.asarray(treated, int)
    if sorted(t.tolist()) != [0, 1]:
        raise ValueError("expect exactly one treated and one control group")
    est = float(c[t == 1][0] - c[t == 0][0])
    se = float(math.sqrt(s[t == 1][0] ** 2 + s[t == 0][0] ** 2))
    z = float(sps.norm.ppf(0.5 + confidence_level / 2))
    return {"estimate": est, "se": se, "ci_lower": est - z * se, "ci_upper": est + z * se}


def doubly_robust_did(
    frame: pd.DataFrame,
    outcome: str,
    treated: str,
    treatment_period: int,
    covariates: Sequence[str],
    *,
    period: str = "Year",
    unit: str = "GEOID",
    cluster_col: Optional[str] = None,
    trim: float = 0.01,
    confidence_level: float = 0.90,
) -> Dict[str, Any]:
    """Round 215: Sant'Anna & Zhao (2020) Doubly-Robust 2-period DiD with optional CR1 cluster SEs.

    Addresses baseline compositional confounding (e.g., poverty-stratum imbalance across states) by
    combining logistic propensity-score IPW with control-group outcome regression on ``Delta Y_i``.
    When ``cluster_col`` is given (e.g., ``state_fips`` for state-level policy assignment across
    counties), computes CR1 cluster-robust standard errors on the exact DR influence function with
    ``t(G - 1)`` critical values.
    """
    covs = [str(c) for c in covariates]
    if not covs:
        raise ValueError("doubly_robust_did requires at least one baseline covariate")
    need = [unit, period, outcome, treated, *covs] + ([cluster_col] if cluster_col else [])
    miss = [c for c in need if c not in frame.columns]
    if miss:
        raise ValueError(f"missing required columns: {miss}")

    f = frame[need].copy()
    f[unit] = f[unit].astype(str)
    f[period] = pd.to_numeric(f[period], errors="raise").astype(int)
    f[outcome] = pd.to_numeric(f[outcome], errors="coerce")
    f[treated] = pd.to_numeric(f[treated], errors="coerce")
    for c in covs:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f.dropna(subset=[outcome, treated, *covs])

    periods = sorted(f[period].unique())
    if len(periods) != 2 or int(treatment_period) != periods[1]:
        raise ValueError(
            f"doubly_robust_did requires a 2-period panel with treatment_period == post period ({periods})"
        )
    t_pre, t_post = periods[0], periods[1]

    pre = f[f[period] == t_pre].drop_duplicates(subset=[unit]).set_index(unit)
    post = f[f[period] == t_post].drop_duplicates(subset=[unit]).set_index(unit)
    common = pre.index.intersection(post.index)
    if len(common) < 10:
        raise ValueError(f"need at least 10 balanced units across ({t_pre}, {t_post}), got {len(common)}")

    pre = pre.loc[common]
    post = post.loc[common]
    dy = (post[outcome] - pre[outcome]).to_numpy(float)
    d = (post[treated].to_numpy(float) > 0).astype(float)
    if d.sum() < 3 or (1.0 - d).sum() < 3:
        raise ValueError("need at least 3 treated and 3 control units")

    X_raw = pre[covs].to_numpy(float)
    # Standardize covariates for numerical stability in logistic propensity fit
    mu_x = np.mean(X_raw, axis=0)
    sd_x = np.where(np.std(X_raw, axis=0) > 1e-12, np.std(X_raw, axis=0), 1.0)
    Z = (X_raw - mu_x) / sd_x
    X = np.column_stack([np.ones(len(common), dtype=float), Z])

    # Logistic propensity score via L2-regularized Newton-Raphson (handles quasi-separation cleanly)
    beta = np.zeros(X.shape[1], dtype=float)
    reg = np.eye(X.shape[1], dtype=float) * 1e-4
    reg[0, 0] = 0.0
    for _ in range(30):
        eta = np.clip(X @ beta, -25.0, 25.0)
        p_hat = 1.0 / (1.0 + np.exp(-eta))
        w_ir = np.maximum(p_hat * (1.0 - p_hat), 1e-9)
        grad = X.T @ (d - p_hat) - reg @ beta
        hess = (X.T * w_ir) @ X + reg
        step = np.linalg.solve(hess, grad)
        beta = beta + step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    p_hat = np.clip(1.0 / (1.0 + np.exp(-np.clip(X @ beta, -25.0, 25.0))), float(trim), 1.0 - float(trim))

    # Control-group outcome regression m_0(X) = E[Delta Y | D = 0, X]
    ctrl = d == 0.0
    coef_0, *_ = np.linalg.lstsq(X[ctrl], dy[ctrl], rcond=None)
    m0 = X @ coef_0

    # Sant'Anna & Zhao (2020) normalized DR weights & influence function
    w1 = d / float(np.mean(d))
    odds = (1.0 - d) * (p_hat / (1.0 - p_hat))
    w0 = odds / float(np.mean(odds))
    psi = (w1 - w0) * (dy - m0)
    att_dr = float(np.mean(psi))
    naive_did = float(np.mean(dy[d == 1.0]) - np.mean(dy[ctrl]))

    n = len(common)
    centered = psi - att_dr
    se_iid = float(np.sqrt(np.sum(centered ** 2) / (n * max(n - 1, 1))))

    n_clusters: Optional[int] = None
    if cluster_col is not None:
        cl_codes, cl_uniq = pd.factorize(pre[cluster_col].astype(str))
        G = int(len(cl_uniq))
        if G < 2:
            raise ValueError("cluster_col must have at least 2 clusters")
        n_clusters = G
        cl_sums = np.bincount(cl_codes, weights=centered, minlength=G)
        var_cl = (G / float(G - 1)) * float(np.sum(cl_sums ** 2)) / float(n ** 2)
        se = float(np.sqrt(max(var_cl, 1e-18)))
        crit = float(sps.t.ppf(0.5 + float(confidence_level) / 2.0, df=G - 1))
        pval = float(2.0 * sps.t.sf(abs(att_dr / se), df=G - 1)) if se > 0 else 1.0
        se_basis = f"cr1_cluster({cluster_col}, G={G})"
    else:
        se = se_iid
        crit = float(sps.norm.ppf(0.5 + float(confidence_level) / 2.0))
        pval = float(2.0 * sps.norm.sf(abs(att_dr / se))) if se > 0 else 1.0
        se_basis = "influence_function_hc"

    # Weighted covariate balance check (standardized mean difference after IPW)
    smd_before: Dict[str, float] = {}
    smd_after: Dict[str, float] = {}
    for j, cname in enumerate(covs):
        x_j = X_raw[:, j]
        sd_pool = float(np.sqrt(0.5 * (np.var(x_j[d == 1.0]) + np.var(x_j[ctrl]))))
        denom = sd_pool if sd_pool > 1e-12 else 1.0
        smd_before[cname] = round(float((np.mean(x_j[d == 1.0]) - np.mean(x_j[ctrl])) / denom), 4)
        m1_w = float(np.sum(w1 * x_j) / np.sum(w1))
        m0_w = float(np.sum(w0 * x_j) / np.sum(w0))
        smd_after[cname] = round(float((m1_w - m0_w) / denom), 4)

    return {
        "ok": True,
        "estimator": "santanna_zhao_dr_did",
        "n_units": int(n),
        "n_treated": int(d.sum()),
        "n_control": int(ctrl.sum()),
        "n_clusters": n_clusters,
        "periods": [int(t_pre), int(t_post)],
        "covariates": covs,
        "att_dr": round(att_dr, 6),
        "se": round(se, 6),
        "se_iid": round(se_iid, 6),
        "ci_lower": round(att_dr - crit * se, 6),
        "ci_upper": round(att_dr + crit * se, 6),
        "p_value": round(pval, 6),
        "confidence_level": float(confidence_level),
        "se_basis": se_basis,
        "unadjusted_did": round(naive_did, 6),
        "compositional_shift": round(att_dr - naive_did, 6),
        "smd_before": smd_before,
        "smd_after": smd_after,
        "validated": False,
        "note": (
            "Sant'Anna & Zhao (2020) Doubly-Robust 2-period DiD combining IPW propensity balancing and "
            "control-group outcome regression; exploratory until Monte Carlo coverage audit is archived."
        ),
    }
