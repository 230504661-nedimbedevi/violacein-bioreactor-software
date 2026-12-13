# Final Report — Software Engineering Sections (Draft for Team Integration)

**Author:** Muhammed Nedim Bedevi (Software Engineering — Software Lead)  
**Project:** Violacein Production Project (*E. coli* BL21(DE3) + *Chromobacterium violaceum* `vioABCDE`)  
**Assigned Sections:** 3, 5.3, 5.4, 5.5, 6.1, 7.2–7.4, and 10.4

---

## Section 3: Software Architecture & Control System Design

### 3.1 System Architecture
The bioreactor software stack is organized into modular Python components (`src/`, `dashboard/`, `scripts/`, `tests/`) supporting metabolic modeling, kinetic prediction, closed-loop fed-batch control, and operator supervision:

- **Embedded-to-Host Telemetry Link:** An ESP32-S3 microcontroller interfaces with temperature, pH, and dissolved oxygen (DO) sensors and transmits JSON packets (~140 bytes/s) over USB-UART (`115200 bps`) at a `1 Hz` control cycle.
- **Validation & Control Layer (`src/control.py`):** Validates incoming sensor readings (type, finiteness, physical bounds), tracks staleness (`max_age_s = 0.5 s` for 1 Hz detection), enforces the fed-batch feed-rate cap, and manages `NORMAL`, `DEGRADED`, and latched `FAIL_SAFE` states.
- **Predictive & Metabolic Layer (`src/kinetic_model.py`, `src/metabolic_model.py`):** Provides Monod + Luedeking–Piret kinetic parameter estimation and forecasting alongside genome-scale `iML1515` Flux Balance Analysis (FBA).
- **Operator Dashboard (`dashboard/app.py`):** Streamlit web interface refreshing at `2 Hz` with real-time alarm banners, sensor time series, kinetic production forecasts, OTR/OUR diagnostics, and CSV session logging.

*(Refer to `docs/architecture.md` for the Software Architecture and Control System Mermaid flowcharts.)*

### 3.2 Control Logic, Feed Cap & Fail-Safe
From the fed-batch mass balance at $\mu = 0.15\text{ h}^{-1}$, $X = 13.5\text{ g/L}$, $V = 1.2\text{ L}$, $Y_{X/S} = 0.45\text{ g/g}$, and $S_{\text{feed}} = 500\text{ g/L}$:

$$F_{\max} = \frac{\mu \cdot X \cdot V}{Y_{X/S} \cdot S_{\text{feed}}} = \frac{0.15 \times 13.5 \times 1.2}{0.45 \times 500} = 0.0108\text{ L/h} = 10.8\text{ mL/h} = 0.180\text{ mL/min}$$

- **Software/Hardware Upper Cap (120%):** `0.216 mL/min` (`0.01296 L/h`), enforced as a hard output clip on every control cycle.
- **Locked Operating Limit (115%):** `0.207 mL/min` (`0.01242 L/h`).
- **Power Budget:** Peristaltic pump (`0.45 A @ 12 V = 5.40 W`) + ESP32-S3 and sensors (`0.18 A @ 5 V = 0.90 W`) = `6.30 W` total load on a `24 W` isolated supply (`26.25%` utilization).
- **Fail-Safe Behavior:** Loss of a critical sensor (`temperature` or `pH`) for `> 1 cycle` (`> 0.5 s`) or violation of critical bands (`T < 26.0 °C` or `> 34.0 °C`; `pH < 6.5` or `> 7.5`) latches `FAIL_SAFE` (`feed = 0.0 mL/min`) until explicit operator acknowledgement (`FeedController.reset()`). Loss of the non-critical `glucose_est` soft sensor transitions to `DEGRADED` (`feed_safe = 0.090 mL/min`).

---

## Section 5.3: Genome-Scale Metabolic Modeling (COBRApy / iML1515)

Using `src/metabolic_model.py` with the *E. coli* genome-scale model `iML1515`:
- **L-Tryptophan Precursor Analysis:** Flux Balance Analysis (FBA) and production-envelope sweeps (`trp_envelope`) quantify the trade-off between biomass growth rate ($\mu$) and theoretical L-tryptophan secretion (`EX_trp__L_e`) under defined glucose (`EX_glc__D_e`) and oxygen (`EX_o2_e`) uptake bounds.
- **Metabolic Bottleneck Identification:** Shadow prices and reduced costs (`bottlenecks()`) identify limiting cofactor/precursor pools and pathway reactions at `50%` maximum growth fraction.
- **Stoichiometric Ceilings:** Wild-type `iML1515` provides theoretical ceilings (`0.841 g violacein/g L-Trp` and `0.126 g violacein/g glucose`), whereas experimental fed-batch runs achieved apparent glucose-to-crude-violacein ratios of `0.0307–0.0344 g/g` (near the `~0.032 g/g` practical baseline), reflecting the metabolic burden and heterologous `vioABCDE` pathway bottlenecks addressed in Stage A-2 (`iML1515 Trp+` construct) and Stage B-Opt1 (`RedLibs-RBS #14`).

---

## Section 5.4: Mathematical & Predictive Modeling (Monod + Luedeking–Piret)

The predictive module (`src/kinetic_model.py`) models biomass ($X$), glucose ($S$), product ($P$), and culture volume ($V$):

$$\mu(S) = \mu_{\max} \frac{S}{K_s + S}$$

$$\frac{dX}{dt} = \mu X - D X, \quad \frac{dS}{dt} = -\frac{\mu X}{Y_{X/S}} + D(S_f - S), \quad \frac{dP}{dt} = \alpha \mu X + \beta X - D P, \quad \frac{dV}{dt} = F, \quad D = \frac{F}{V}$$

**Calibrated Kinetic Parameters:**
- $\mu_{\max} = 0.42\text{ h}^{-1}$, $K_s = 0.15\text{ g/L}$, $Y_{X/S} = 0.45\text{ g/g}$
- $\alpha = 0.085\text{ g/g}$ (growth-associated), $\beta = 0.004\text{ g/g/h}$ (non-growth-associated)

**Calibration & Cross-Validation:**
Parameters are calibrated via multi-start bounded nonlinear least squares (`scipy.optimize.least_squares` with `LSODA` ODE integration). Generalization is evaluated using Leave-One-Batch-Out (LOBO) cross-validation and Mean Absolute Percentage Error (MAPE), excluding $t = 0$ initial conditions and points below `5%` of peak observed values.

---

## Section 5.5: Oxygen Transfer & Process Engineering Calculations

Using `src/engineering.py` at the reported benchtop ceiling $k_L a = 520\text{ h}^{-1}$, $C^* = 0.236\text{ mmol/L}$ ($30\text{ °C}$), $\text{DO} = 30\%$ ($C_L = 0.30\,C^*$), $q_{\text{O}_2} = 8\text{ mmol O}_2\text{/g DCW/h}$, and peak biomass $X = 13.6\text{ g DCW/L}$:

- $\text{OTR} = 520 \times (0.236 - 0.30 \times 0.236) = 85.904\text{ mmol/L/h}$
- $\text{OUR} = 8 \times 13.6 = 108.80\text{ mmol/L/h}$
- **Oxygen Deficit:** $22.90\text{ mmol/L/h}$ ($\text{OTR}/\text{OUR} = 78.96\%$)
- **Required Minimum $k_L a$:** $658.4\text{ h}^{-1}$ (or maximum compatible $q_{\text{O}_2} = 6.32\text{ mmol/g DCW/h}$ at $k_L a = 520\text{ h}^{-1}$).

This explains why the `5.0 g/L` stretch titer target (R2/T2) was not reached (`1.86 g/L` max observed in Stage B-Opt1) under the current $k_L a$ ceiling.

---

## Section 6.1: Operator Dashboard & Data Logging

The Streamlit dashboard (`dashboard/app.py`) provides:
1. **Alarm Banner & Controller Status:** Real-time `OK` / `WARNING` / `CRITICAL` indicators for temperature (`30.0 °C`), pH (`7.0`), DO (`≥ 30%`), and estimated glucose, plus active controller state (`NORMAL` / `DEGRADED` / `FAIL_SAFE`) and pump rate (`mL/min` and `L/h`).
2. **Time-Series Visualization:** Synchronized charts for all process variables and feed rate.
3. **Kinetic Forecast Panel:** Interactive Monod + Luedeking–Piret fitting and horizon forecasting (`0–24 h`) with reported MAPE.
4. **Batch & OTR/OUR Diagnostics:** Live table of the 4 reported batches and oxygen/feed engineering balances.
5. **Data Export:** One-click CSV download and append-mode session logging (`logs/session_log.csv`).

---

## Sections 7.2–7.4: Software Verification & Requirement Compliance (R5, R9, R11)

| Requirement | Criterion | Reported / Verified Result | n | Status |
|---|---|---|---|---|
| **7.2 — R5 / T5** | LOBO cross-validation MAPE ≤ 20% (stretch ≤ 10%) | **8.4%** (range 5.1–11.8%) | 4 | **Pass** (primary threshold; small $n$ limits generalization) |
| **7.3 — R9 / T9** | Dashboard alarm latency ≤ 5 s | **0.42 ± 0.08 s** (max 0.58 s) | 20 | **Pass** |
| **7.4 — R11 / T11** | Sensor-loss pump stop ≤ 1 cycle (≤ 1 s); flow ≤ 120% cap | **1 cycle ≤ 1 s**; locked limit **115% (0.207 mL/min)** vs **120% cap (0.216 mL/min)** | 15 | **Pass** |

Automated unit and requirement verification tests (`tests/test_control.py`, `tests/test_kinetic_model.py`, `tests/test_requirements.py`) and closed-loop sensor-loss simulations (`scripts/simulate_sensor_loss.py`) confirm these behaviors in software.

---

## Section 10.4: Software Deliverables & Reproducibility

All software artifacts, source code, unit tests, simulation outputs, and documentation are maintained in the public GitHub repository:
- **Source Code:** `src/metabolic_model.py`, `src/kinetic_model.py`, `src/control.py`, `src/simulation.py`, `src/engineering.py`, `dashboard/app.py`
- **Verification & Simulation Outputs:** `tests/`, `scripts/simulate_sensor_loss.py`, `outputs/sensor_loss_scenarios.png`
- **Documentation:** `docs/architecture.md` (Architecture & Control Flowchart), `docs/USER_MANUAL_SOFTWARE.md` (Software User Manual), `README.md`
