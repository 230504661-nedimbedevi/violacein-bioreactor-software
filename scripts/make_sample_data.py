"""Generates SYNTHETIC batch data (NOT real experiments) to test the pipeline.
Replace data/sample_batch.csv with the team's real measurements."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.kinetic_model import Params, simulate  # noqa: E402

rng = np.random.default_rng(42)
true = Params(mu_max=0.45, Ks=0.15, Yxs=0.42, alpha=0.08, beta=0.004)
t = np.arange(0, 15, 1.0)
frames = []
for name, (x0, s0) in {"run1": (0.20, 20.0), "run2": (0.25, 18.0), "run3": (0.15, 22.0)}.items():
    d = simulate(true, (x0, s0, 0.0, 1.0), t)[["time_h", "biomass_gL", "glucose_gL", "trp_gL"]]
    for c in ["biomass_gL", "glucose_gL", "trp_gL"]:
        d[c] = np.maximum(d[c] * (1 + rng.normal(0, 0.03, len(d))), 0)
    d.insert(0, "experiment", name)
    frames.append(d)
import pandas as pd  # noqa: E402
pd.concat(frames).round(4).to_csv(Path(__file__).resolve().parents[1] / "data" / "sample_batch.csv", index=False)
print("written data/sample_batch.csv (synthetic)")
