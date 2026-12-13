# Project Status & Remaining Team Items
- [x] Update `src/control.py` with confirmed project setpoints (`30.0 °C`, `pH 7.0`, `DO >= 30%`), `F_max = 0.180 mL/min`, `115%` locked limit (`0.207 mL/min`), `120%` cap (`0.216 mL/min`), and `<= 1 s` sensor-loss stop (`R11`)
- [x] Add `data/violacein_batches.csv` and `src/engineering.py` (OTR/OUR balance, feed-rate limits, 4-batch statistics)
- [x] Add requirement verification tests (`tests/test_requirements.py`) for **R5**, **R9**, **R11** (`18/18` tests passing)
- [x] Update `dashboard/app.py`, `docs/architecture.md`, `docs/USER_MANUAL_SOFTWARE.md`, `docs/FINAL_REPORT_SECTIONS.md`, and `README.md`
- [ ] Run `src/metabolic_model.py` in a Python 3.10–3.12 environment with `cobra` installed (or `data/iML1515.json`)
- [ ] Hook live ESP32-S3 USB-UART (`115200 bps`, 1 Hz JSON) to `FeedController.update()` for water-filled system tests
- [ ] Capture dashboard screenshots during live run and merge `docs/FINAL_REPORT_SECTIONS.md` with teammates' sections
