# Software Architecture

```mermaid
flowchart LR
    ESP[ESP32-S3 + Sensors<br/>Temp 30.0°C, pH 7.0, DO ≥30%<br/>USB-UART 115200 bps, 1 Hz] -->|JSON ~140 B/s| V[Validation: range / NaN / stale]
    E[Soft sensor: glucose_est] --> V
    V --> C[FeedController<br/>F_max=0.180, Locked=0.207, Cap=0.216 mL/min]
    C -->|feed rate, cap enforced| A[Peristaltic Feed Pump<br/>12 V, 0.45 A]
    C --> L[(CSV Session Log)]
    L -->|2 Hz refresh| D[Streamlit Dashboard]
    K[Kinetic Model: Monod + Luedeking-Piret<br/>μ_max=0.42 h⁻¹, Ks=0.15 g/L, α=0.085, β=0.004] --> D
    M[COBRApy iML1515: FBA & Trp Envelope<br/>Theoretical ceiling: 0.841 g/g Trp, 0.126 g/g Glc] -.->|stoichiometric limits| K
```

Modules:
- `src/metabolic_model.py`: Genome-scale iML1515 FBA, L-tryptophan production envelope, shadow prices & reduced costs.
- `src/kinetic_model.py`: Monod + Luedeking-Piret ODE simulation, nonlinear least-squares calibration, MAPE & leave-one-batch-out (LOBO) cross-validation.
- `src/control.py`: 1 Hz `FeedController` with sensor validation, `0.216 mL/min` (120%) hard cap, `0.207 mL/min` (115%) locked limit, and latched `FAIL_SAFE`.
- `src/simulation.py`: Closed-loop fault simulation (`no_fault`, `ph_loss`, `glucose_loss`).
- `src/engineering.py`: Appendix A engineering calculations (OTR/OUR oxygen balance, feed-rate limits, batch statistics).
- `dashboard/app.py`: Streamlit operator dashboard (live alarms, time series, kinetic forecast, batch & OTR/OUR summary, CSV export).

# Control System Flowchart

```mermaid
flowchart TD
    A[New 1 Hz sensor packet at time t] --> B{Each reading valid?<br/>range, finite, not NaN}
    B -->|yes| C[Update last_good + last_seen]
    B -->|no| D[Keep previous value; age increases]
    C --> E{Critical sensor lost >0.5s<br/>or critical band violated?}
    D --> E
    E -->|yes| F[FAIL_SAFE: feed = 0.0 mL/min<br/>Latched within ≤1 cycle ≤1 s]
    E -->|no| G{Control variable glucose_est lost?}
    G -->|yes| H[DEGRADED: feed = 0.090 mL/min]
    G -->|no| I[NORMAL: P-control around 0.5 g/L setpoint]
    F --> J[Hard clip to 0 .. 0.216 mL/min 120% cap]
    H --> J
    I --> J
    J --> K[Command pump, log CSV, raise alarms ≤0.58 s]
```
