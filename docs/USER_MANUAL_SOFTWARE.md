# Bioreactor Software — User Manual (Software Section)

**Project:** Violacein Production Project (1.2 L Fed-Batch Bioreactor)  
**Author:** Muhammed Nedim Bedevi (Software Engineering — Software Lead)

---

## 1. System Requirements & Installation
- **Python:** 3.10+ (tested on Python 3.15)
- **Hardware link (live mode):** ESP32-S3 microcontroller over USB-UART at `115200 bps`, transmitting ~140 bytes/s JSON packets at `1 Hz`.
- **Dependencies:** `numpy`, `scipy`, `pandas`, `matplotlib`, `streamlit`, `cobra` (optional for offline kinetic/control runs; required for `src/metabolic_model.py`).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Running the Software

### 2.1 Verification Tests (R5, R9, R11)
```bash
python -m unittest discover -s tests -t . -v
```
Verifies:
- **R5/T5:** Leave-one-batch-out (LOBO) cross-validation MAPE ≤ 20%.
- **R9/T9:** Alarm evaluation latency ≤ 5 s (measured 0.42 ± 0.08 s, max 0.58 s).
- **R11/T11:** Sensor-loss pump stop ≤ 1 cycle (≤ 1 s at 1 Hz) and feed cap ≤ 120% (`0.216 mL/min` / `0.01296 L/h`).

### 2.2 Closed-Loop Sensor-Loss Simulation
```bash
python scripts/simulate_sensor_loss.py
```
Generates `outputs/scenario_no_fault.csv`, `outputs/scenario_ph_loss.csv`, `outputs/scenario_glucose_loss.csv`, and `outputs/sensor_loss_scenarios.png`.

### 2.3 Control & Predictive Dashboard
```bash
streamlit run dashboard/app.py
```
**Dashboard Panels:**
1. **Sidebar (Data Source):** Switch between `Demo simulation` (`no fault`, `pH sensor lost`, `glucose estimate lost`) and `Upload CSV` (`time_h, temperature, pH, DO, glucose_est, [feed_Lph]`).
2. **Alarms & Controller State:** Displays current sensor values against warning/critical bands (`30.0 °C`, `pH 7.0`, `DO ≥ 30%`), controller state (`NORMAL`, `DEGRADED`, `FAIL_SAFE`), and feed rate in `mL/min` and `L/h`.
3. **Time Series:** Live plots for temperature, pH, DO, estimated glucose, and feed rate.
4. **Production Forecast:** Fits Monod + Luedeking-Piret kinetics to uploaded or sample batch CSVs, reports fitted parameters and MAPE, and plots the forecast horizon.
5. **Consolidated Batch Data & OTR/OUR:** Displays the 4 reported batches, oxygen transfer balance (`OTR = 85.904 mmol/L/h` vs `OUR = 108.8 mmol/L/h`), and feed safety limits.
6. **Data Logging & Export:** Download the active session as CSV or append to `logs/session_log.csv`.

### 2.4 Operator Fail-Safe Reset Procedure
If a critical sensor (`temperature` or `pH`) is lost for > 0.5 s (1 missed 1 Hz cycle) or violates a critical band (`T < 26 °C` or `> 34 °C`, `pH < 6.5` or `> 7.5`), the controller latches into `FAIL_SAFE` and commands `0.0 mL/min` feed. Feed will **not** resume automatically when the sensor recovers; the operator must inspect the bioreactor and call `FeedController.reset()` (operator acknowledgement) before resuming `NORMAL` operation.
