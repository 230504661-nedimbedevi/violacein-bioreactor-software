"""Closed-loop simulation (kinetic model as plant + FeedController) with
optional sensor-loss faults. Used for the sensor-loss scenarios, the dashboard
demo and the tests."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .control import DEFAULT_CONFIG, FeedController
from .kinetic_model import Params, simulate

FAULTS = {None: "no fault", "ph_loss": "pH sensor lost at t_fault (critical)",
          "glucose_loss": "glucose estimate lost at t_fault (non-critical)"}


def run_scenario(fault=None, t_fault_h=9.0, t_end_h=14.0, dt_h=0.05, seed=1,
                 params: Params | None = None, cfg=DEFAULT_CONFIG,
                 sf_gL=500.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    p = params or Params(mu_max=0.42, Ks=0.15, Yxs=0.45, alpha=0.085, beta=0.004)
    ctl = FeedController(cfg)
    y = (0.2, 10.0, 0.0, 1.2)
    rows = []
    for k in range(int(t_end_h / dt_h) + 1):
        t_h = k * dt_h
        X, S, P, V = y
        r = {"temperature": 30.0 + rng.normal(0, 0.1), "pH": 7.0 + rng.normal(0, 0.03),
             "DO": 40.0 + rng.normal(0, 1.0), "glucose_est": max(S + rng.normal(0, 0.02), 0)}
        if fault and t_h >= t_fault_h:
            r["pH" if fault == "ph_loss" else "glucose_est"] = None
        act = ctl.update(t_h * 3600, r)
        rows.append({"time_h": t_h, **{k_: r[k_] for k_ in r}, "feed_Lph": act.feed_Lph,
                     "state": act.state, "alarms": "; ".join(m for _, m in act.alarms),
                     "biomass_true": X, "glucose_true": S, "trp_true": P, "volume_L": V})
        if k < int(t_end_h / dt_h):
            sim = simulate(p, y, [t_h, t_h + dt_h], feed=lambda _t, F=act.feed_Lph: (F, sf_gL))
            y = tuple(sim.iloc[-1][["biomass_gL", "glucose_gL", "trp_gL", "volume_L"]])
    return pd.DataFrame(rows)
