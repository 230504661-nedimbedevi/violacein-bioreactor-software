"""Control dashboard. Run:  streamlit run dashboard/app.py

Sensor CSV columns: time_h, temperature, pH, DO, glucose_est, [feed_Lph]
Experiment CSV columns (for the prediction): [experiment], time_h, biomass_gL, glucose_gL, trp_gL
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import engineering as eng  # noqa: E402
from src import kinetic_model as km  # noqa: E402
from src.control import DEFAULT_CONFIG, OK, check_limits, lph_to_mlmin  # noqa: E402
from src.simulation import FAULTS, run_scenario  # noqa: E402

st.set_page_config(page_title="Violacein Bioreactor Dashboard", layout="wide")
st.title("Violacein Bioreactor — Control & Predictive Dashboard")
st.caption("Host: E. coli BL21(DE3) + vioABCDE | 1.2 L Fed-Batch | 30.0 °C | pH 7.0 | DO ≥ 30% | 1 Hz Control Cycle")

# ---------------------------------------------------------------- data source
src = st.sidebar.radio("Sensor data", ["Demo simulation", "Upload CSV"])
if src == "Demo simulation":
    fault = st.sidebar.selectbox("Fault scenario", list(FAULTS), format_func=lambda k: FAULTS[k])
    df = run_scenario(fault)
else:
    up = st.sidebar.file_uploader("Sensor CSV", type="csv")
    if up is None:
        st.info("Upload a sensor CSV or use the demo simulation.")
        st.stop()
    df = pd.read_csv(up)

sensors = [s for s in DEFAULT_CONFIG.sensors if s in df.columns]

# --------------------------------------------------------------------- alarms
st.subheader("Alarms")
last = df.iloc[-1]
cols = st.columns(len(sensors) + 1)
for c, name in zip(cols, sensors):
    spec = DEFAULT_CONFIG.sensors[name]
    v = None if pd.isna(last[name]) else float(last[name])
    lvl = check_limits(v, spec)
    c.metric(f"{name} ({spec.unit})", "n/a" if v is None else f"{v:.2f}")
    (c.success if lvl == OK else c.warning if lvl == "WARNING" else c.error)(lvl)
if "state" in df.columns:
    cols[-1].metric("Controller state", str(last["state"]))
    cols[-1].metric("Feed", f"{lph_to_mlmin(last['feed_Lph']):.3f} mL/min ({last['feed_Lph']:.4f} L/h)")
if "alarms" in df.columns:
    log = df[df["alarms"].fillna("") != ""][["time_h", "state", "alarms"]].drop_duplicates("alarms")
    if len(log):
        st.dataframe(log, use_container_width=True)

# ---------------------------------------------------------------- time series
st.subheader("Sensor time series")
for name in sensors + (["feed_Lph"] if "feed_Lph" in df.columns else []):
    st.caption(name)
    st.line_chart(df.set_index("time_h")[name])

# ------------------------------------------------------------------ prediction
st.subheader("Production forecast (Monod + Luedeking-Piret)")
exp = st.file_uploader("Experiment CSV (default: data/sample_batch.csv, synthetic)", type="csv", key="exp")
horizon = st.slider("Forecast horizon (h)", 0, 24, 6)
if st.button("Fit model and forecast"):
    data = km.load_data(exp if exp else ROOT / "data" / "sample_batch.csv")
    res = km.fit(data)
    st.json({"params": res.params.to_dict(), "MAPE_%": res.mape})
    run = km.split_runs(data)[0]
    t = list(range(0, int(run.time_h.max() + horizon) + 1))
    sim = km.simulate(res.params, km._y0(run), t)
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.plot(sim.time_h, sim.trp_gL, label="model Trp")
    ax.scatter(run.time_h, run.trp_gL, color="k", s=15, label="data")
    ax.axvline(run.time_h.max(), ls="--", c="grey")
    ax.set_xlabel("time (h)"); ax.set_ylabel("Trp (g/L)"); ax.legend()
    st.pyplot(fig)

# ------------------------------------------------------------ batch & OTR/OUR
st.subheader("Consolidated Batch Data & Oxygen Transfer (OTR / OUR)")
b_stats = eng.batch_statistics()
st.dataframe(b_stats["batches"], use_container_width=True)
col_a, col_b = st.columns(2)
with col_a:
    st.markdown("**Oxygen Transfer Balance (kLa = 520 h⁻¹, X = 13.6 g/L, DO = 30%)**")
    st.json(eng.oxygen_balance())
with col_b:
    st.markdown("**Fed-Batch Feed Rate & Safety Caps (S_feed = 500 g/L)**")
    st.json(eng.feed_rate_limits())

# ------------------------------------------------------------ logging / export
st.subheader("Data logging and export")
c1, c2 = st.columns(2)
c1.download_button("Download CSV", df.to_csv(index=False), "bioreactor_log.csv", "text/csv")
if c2.button("Append to logs/session_log.csv"):
    (ROOT / "logs").mkdir(exist_ok=True)
    p = ROOT / "logs" / "session_log.csv"
    df.to_csv(p, mode="a", header=not p.exists(), index=False)
    st.success(f"Saved to {p}")
