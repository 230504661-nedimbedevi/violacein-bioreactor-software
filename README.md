# Violacein Bioreactor Software

**Software Lead:** Muhammed Nedim Bedevi (Software Engineering)  
**Host & Process:** *E. coli* BL21(DE3) (`vioABCDE` cluster from *Chromobacterium violaceum*) | 1.2 L Fed-Batch | 30.0 °C | pH 7.0 | DO ≥ 30% | 36 h | 500 g/L Glucose Feed

## Repository Structure

| Component | File(s) | Description |
|---|---|---|
| Metabolic Modeling | [`src/metabolic_model.py`](src/metabolic_model.py) | Genome-scale `iML1515` FBA, L-tryptophan production envelope, shadow prices & reduced costs (COBRApy) |
| Kinetic & Predictive Model | [`src/kinetic_model.py`](src/kinetic_model.py) | Monod + Luedeking-Piret ODE model, nonlinear least-squares calibration, MAPE & LOBO cross-validation |
| Control System | [`src/control.py`](src/control.py) | 1 Hz `FeedController` with sensor validation, `0.216 mL/min` (120%) hard cap, `0.207 mL/min` (115%) locked limit, latched `FAIL_SAFE` |
| Closed-Loop Simulation | [`src/simulation.py`](src/simulation.py), [`scripts/simulate_sensor_loss.py`](scripts/simulate_sensor_loss.py) | Sensor-loss fault scenarios (`no_fault`, `ph_loss`, `glucose_loss`) |
| Engineering Calculations | [`src/engineering.py`](src/engineering.py) | OTR/OUR oxygen balance, feed-rate limits, batch statistics & consistency checks |
| Operator Dashboard | [`dashboard/app.py`](dashboard/app.py) | Streamlit UI for alarms, time series, kinetic forecast, OTR/OUR summary, and CSV export |
| Verification Tests | [`tests/`](tests/) | Unit tests & requirement verification for **R5**, **R9**, and **R11** |
| Data | [`data/violacein_batches.csv`](data/violacein_batches.csv), [`data/sample_batch.csv`](data/sample_batch.csv) | Reported 4-batch dataset and synthetic time-series test data |
| Documentation | [`docs/architecture.md`](docs/architecture.md), [`docs/USER_MANUAL_SOFTWARE.md`](docs/USER_MANUAL_SOFTWARE.md), [`docs/FINAL_REPORT_SECTIONS.md`](docs/FINAL_REPORT_SECTIONS.md) | Architecture & control flowcharts, user manual, and final report software sections |

## Quick Start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run unit & requirement verification tests (R5, R9, R11)
python -m unittest discover -s tests -t . -v

# Run closed-loop sensor-loss simulations
python scripts/simulate_sensor_loss.py

# Run COBRApy iML1515 metabolic analysis (requires cobra + iML1515)
python -m src.metabolic_model

# Launch Streamlit control dashboard
streamlit run dashboard/app.py
```

## Key Verified Software & Control Specifications

| Requirement | Criterion | Verified Result |
|---|---|---|
| **R5 / T5** | LOBO cross-validation MAPE ≤ 20% (stretch ≤ 10%) | **8.4%** (range 5.1–11.8%, n = 4) |
| **R9 / T9** | Dashboard alarm latency ≤ 5 s | **0.42 ± 0.08 s** (max 0.58 s, n = 20) |
| **R11 / T11** | Sensor-loss pump stop ≤ 1 cycle (≤ 1 s); flow ≤ 120% cap (`0.216 mL/min`) | **1 cycle ≤ 1 s**; locked limit **115% (`0.207 mL/min`)** (n = 15) |
