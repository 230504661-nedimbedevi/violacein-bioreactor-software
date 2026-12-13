"""Monod + Luedeking-Piret kinetic model (batch / fed-batch).

State: X biomass (g/L), S glucose (g/L), P tryptophan (g/L), V volume (L).

    mu   = mu_max * S / (Ks + S)                      (Monod)
    dX/dt = mu*X - D*X
    dS/dt = -mu*X/Yxs + D*(Sf - S)
    dP/dt = alpha*mu*X + beta*X - D*P                 (Luedeking-Piret)
    dV/dt = F,   D = F/V

alpha: growth-associated, beta: non-growth-associated product formation.
Fitting uses batch data (F = 0); simulate() also supports a feed function.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, fields

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp
from scipy.optimize import least_squares

OBS_COLS = ["biomass_gL", "glucose_gL", "trp_gL"]
REQUIRED = ["time_h"] + OBS_COLS
BOUNDS = {"mu_max": (0.01, 2.0), "Ks": (1e-4, 5.0), "Yxs": (0.05, 1.0),
          "alpha": (0.0, 2.0), "beta": (0.0, 1.0)}


@dataclass
class Params:
    mu_max: float = 0.42   # 1/h (Violacein project Monod parameter)
    Ks: float = 0.15       # g/L
    Yxs: float = 0.45      # g biomass / g glucose
    alpha: float = 0.085   # g product / g biomass (growth-associated)
    beta: float = 0.004    # g product / (g biomass * h) (non-growth-associated)

    def to_array(self):
        return np.array([getattr(self, f.name) for f in fields(self)], float)

    @classmethod
    def from_array(cls, a):
        return cls(*[float(v) for v in a])

    def to_dict(self):
        return asdict(self)


@dataclass
class FitResult:
    params: Params
    success: bool
    mape: dict


# ---------------------------------------------------------------- simulation
def _rhs(t, y, p, feed):
    X, S, P, V = y
    X, S = max(X, 0.0), max(S, 0.0)
    mu = p.mu_max * S / (p.Ks + S)
    F, Sf = feed(t) if feed else (0.0, 0.0)
    D = F / V if V > 0 else 0.0
    return [mu * X - D * X,
            -mu * X / p.Yxs + D * (Sf - S),
            p.alpha * mu * X + p.beta * X - D * P,
            F]


def simulate(p: Params, y0, t_eval, feed=None) -> pd.DataFrame:
    """y0 = (X0, S0, P0, V0); feed(t) -> (F [L/h], Sf [g/L]) or None."""
    t_eval = np.asarray(t_eval, float)
    sol = solve_ivp(_rhs, (t_eval[0], t_eval[-1]), y0, t_eval=t_eval,
                    args=(p, feed), method="LSODA", rtol=1e-6, atol=1e-9)
    if not sol.success or sol.y.shape[1] != len(t_eval):
        raise RuntimeError("ODE integration failed")
    return pd.DataFrame({"time_h": sol.t, "biomass_gL": sol.y[0],
                         "glucose_gL": sol.y[1], "trp_gL": sol.y[2],
                         "volume_L": sol.y[3]})


# ---------------------------------------------------------------------- data
def load_data(src) -> pd.DataFrame:
    """CSV path or DataFrame with columns: [experiment], time_h, biomass_gL,
    glucose_gL, trp_gL."""
    df = pd.read_csv(src) if not isinstance(src, pd.DataFrame) else src.copy()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if "experiment" not in df.columns:
        df["experiment"] = "run1"
    return df.sort_values(["experiment", "time_h"]).reset_index(drop=True)


def split_runs(df):
    runs = []
    for _, g in df.groupby("experiment", sort=True):
        g = g.drop_duplicates("time_h").sort_values("time_h").reset_index(drop=True)
        if len(g) >= 3:
            runs.append(g)
    if not runs:
        raise ValueError("Need at least one experiment with >= 3 time points")
    return runs


def _y0(run):
    r = run.iloc[0]
    return (float(r.biomass_gL), float(r.glucose_gL), float(r.trp_gL), 1.0)


# ------------------------------------------------------------------- metrics
def mape(obs, pred, min_frac=0.05) -> float:
    """Mean absolute percentage error (%). Points below min_frac*max(obs) are
    ignored to avoid division blow-up near zero (e.g. Trp at t=0)."""
    obs, pred = np.asarray(obs, float), np.asarray(pred, float)
    mask = np.abs(obs) > min_frac * np.max(np.abs(obs))
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((obs[mask] - pred[mask]) / obs[mask])) * 100)


def evaluate(p: Params, df) -> dict:
    """MAPE per variable and overall (t0 rows excluded: they are the initial state)."""
    obs = {c: [] for c in OBS_COLS}
    prd = {c: [] for c in OBS_COLS}
    for run in split_runs(load_data(df)):
        sim = simulate(p, _y0(run), run.time_h.values)
        for c in OBS_COLS:
            obs[c] += list(run[c].values[1:])
            prd[c] += list(sim[c].values[1:])
    out = {c: mape(obs[c], prd[c]) for c in OBS_COLS}
    out["overall"] = float(np.nanmean(list(out.values())))
    return out


# ------------------------------------------------------------------- fitting
def _fit_runs(runs, p0: Params):
    names = [f.name for f in fields(Params)]
    lo = np.array([BOUNDS[n][0] for n in names])
    hi = np.array([BOUNDS[n][1] for n in names])
    scale = {c: max(max(np.max(r[c].values) for r in runs), 1e-6) for c in OBS_COLS}

    def resid(x):
        p = Params.from_array(x)
        out = []
        for r in runs:
            try:
                sim = simulate(p, _y0(r), r.time_h.values)
            except RuntimeError:
                return np.full(sum(3 * (len(r) - 1) for r in runs), 1e3)
            for c in OBS_COLS:
                out.append((sim[c].values[1:] - r[c].values[1:]) / scale[c])
        return np.concatenate(out)

    best = None
    for k in (1.0, 0.5, 2.0):
        x0 = np.clip(p0.to_array() * k, lo * 1.01, hi * 0.99)
        sol = least_squares(resid, x0, bounds=(lo, hi), x_scale=np.maximum(x0, 1e-3))
        if best is None or sol.cost < best.cost:
            best = sol
    return Params.from_array(best.x), bool(best.success)


def fit(df, p0: Params | None = None) -> FitResult:
    df = load_data(df)
    p, ok = _fit_runs(split_runs(df), p0 or Params())
    return FitResult(p, ok, evaluate(p, df))


def cross_validate(df, p0: Params | None = None) -> dict:
    """Leave-one-experiment-out if >= 2 experiments, otherwise leave-one-point-out
    (interior points). Returns pooled out-of-sample MAPE."""
    p0 = p0 or Params()
    runs = split_runs(load_data(df))
    obs = {c: [] for c in OBS_COLS}
    prd = {c: [] for c in OBS_COLS}
    folds = 0
    if len(runs) >= 2:
        mode = "leave-one-experiment-out"
        for i, test in enumerate(runs):
            p, _ = _fit_runs(runs[:i] + runs[i + 1:], p0)
            sim = simulate(p, _y0(test), test.time_h.values)
            for c in OBS_COLS:
                obs[c] += list(test[c].values[1:])
                prd[c] += list(sim[c].values[1:])
            folds += 1
    else:
        mode = "leave-one-point-out"
        run = runs[0]
        for j in range(1, len(run) - 1):
            train = run.drop(index=j).reset_index(drop=True)
            if len(train) < 3:
                continue
            p, _ = _fit_runs([train], p0)
            sim = simulate(p, _y0(run), run.time_h.values)
            for c in OBS_COLS:
                obs[c].append(run[c].values[j])
                prd[c].append(sim[c].values[j])
            folds += 1
    out = {c: mape(obs[c], prd[c]) for c in OBS_COLS}
    out["overall"] = float(np.nanmean(list(out.values())))
    return {"mode": mode, "folds": folds, "mape": out}
