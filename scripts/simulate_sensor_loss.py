"""Runs the 3 scenarios (no fault, pH loss, glucose-sensor loss), saves plot + CSV logs."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from src.simulation import FAULTS, run_scenario  # noqa: E402

out = root / "outputs"
out.mkdir(exist_ok=True)
fig, ax = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
for fault, label in FAULTS.items():
    df = run_scenario(fault)
    df.to_csv(out / f"scenario_{fault or 'no_fault'}.csv", index=False)
    ax[0].plot(df.time_h, df.glucose_true, label=label)
    ax[1].plot(df.time_h, df.feed_Lph)
    ax[2].plot(df.time_h, df.state.map({"NORMAL": 0, "DEGRADED": 1, "FAIL_SAFE": 2}), drawstyle="steps-post")
    print(f"{str(fault):13s} max feed={df.feed_Lph.max():.3f} L/h  final state={df.state.iloc[-1]}  "
          f"final feed={df.feed_Lph.iloc[-1]:.3f}")
ax[0].set_ylabel("glucose (g/L)"); ax[0].legend(fontsize=8)
ax[1].set_ylabel("feed (L/h)")
ax[2].set_yticks([0, 1, 2]); ax[2].set_yticklabels(["NORMAL", "DEGRADED", "FAIL_SAFE"]); ax[2].set_xlabel("time (h)")
fig.tight_layout(); fig.savefig(out / "sensor_loss_scenarios.png", dpi=120)
