"""Engineering calculations for the Violacein Production Project (Appendix A)."""
from __future__ import annotations

from pathlib import Path
import pandas as pd


BATCH_CSV = Path(__file__).resolve().parents[1] / "data" / "violacein_batches.csv"


def oxygen_balance(kLa: float = 520.0, c_star: float = 0.236,
                   do_fraction: float = 0.30, qO2: float = 8.0,
                   X: float = 13.6) -> dict:
    """OTR / OUR reconciliation at given kLa (1/h), C* (mmol/L), DO fraction,
    qO2 (mmol O2/g DCW/h), and biomass X (g DCW/L)."""
    c_l = do_fraction * c_star
    otr = kLa * (c_star - c_l)
    our = qO2 * X
    deficit = our - otr
    min_kla = our / (c_star * (1.0 - do_fraction))
    max_qo2 = otr / X
    return {
        "OTR_mmol_L_h": round(otr, 3),
        "OUR_mmol_L_h": round(our, 3),
        "deficit_mmol_L_h": round(deficit, 3),
        "OTR_to_OUR_pct": round(100.0 * otr / our, 2),
        "required_min_kLa_1_h": round(min_kla, 1),
        "max_qO2_compatible": round(max_qo2, 2),
    }


def feed_rate_limits(mu: float = 0.15, X: float = 13.5, V: float = 1.2,
                     Yxs: float = 0.45, S_feed: float = 500.0) -> dict:
    """Fed-batch feed rate F = mu * X * V / (Yxs * S_feed) and safety caps."""
    f_lph = (mu * X * V) / (Yxs * S_feed)
    f_mlmin = f_lph * 1000.0 / 60.0
    return {
        "F_max_L_h": round(f_lph, 6),
        "F_max_mL_h": round(f_lph * 1000.0, 2),
        "F_max_mL_min": round(f_mlmin, 4),
        "cap_120_mL_min": round(1.20 * f_mlmin, 4),
        "cap_120_L_h": round(1.20 * f_lph, 6),
        "locked_115_mL_min": round(1.15 * f_mlmin, 4),
        "locked_115_L_h": round(1.15 * f_lph, 6),
    }


def batch_statistics(csv_path: Path = BATCH_CSV) -> dict:
    """Compute consistency checks, mean +/- SD (n-1), bioreactor-only mean,
    and apparent product/glucose ratio from the 4 reported batches."""
    df = pd.read_csv(csv_path)
    df["calc_productivity_mg_L_h"] = (df["crude_titer_gL"] * 1000.0 / df["duration_h"]).round(2)
    df["apparent_ratio_g_g"] = (df["crude_titer_gL"] / df["glucose_consumed_gL"]).round(4)
    bio = df[df["mode"] == "fed-batch"]
    metrics = ["glucose_consumed_gL", "max_biomass_gL", "crude_titer_gL",
               "productivity_mg_L_h", "selectivity_pct"]
    summary = {m: {"mean": round(float(df[m].mean()), 2),
                   "sd": round(float(df[m].std(ddof=1)), 2)} for m in metrics}
    return {
        "batches": df,
        "summary_all_4": summary,
        "bioreactor_only_mean_titer_gL": round(float(bio["crude_titer_gL"].mean()), 4),
    }
