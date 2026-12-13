"""Feed controller with sensor validation, feed cap and fail-safe.

Time unit for `t` is seconds (1 Hz control cycle).
Parameters in DEFAULT_CONFIG match the Violacein Production Project
Consolidated Data (v1.0):
- Temperature: 30.0 C, pH: 7.0, DO target: >= 30% air saturation
- Calculated F_max: 0.180 mL/min (0.0108 L/h)
- Software/hardware upper cap (120%): 0.216 mL/min (0.01296 L/h)
- Locked operating limit (115%): 0.207 mL/min (0.01242 L/h)
- Sensor-loss response (R11): <= 1 cycle (<= 1 s at 1 Hz)

Behaviour
- Every sensor reading is validated (None / NaN / outside physical range = invalid).
- A sensor with no valid reading for > max_age_s (0.5 s, i.e., 1 missed 1 Hz cycle) is LOST.
- Critical sensor lost, or critical alarm band violated on a critical sensor
  -> FAIL_SAFE: feed = 0, latched until reset() (operator acknowledgement).
- Control-variable sensor lost (non-critical) -> DEGRADED: feed = feed_safe.
- Otherwise P-control around the setpoint. Feed is ALWAYS clipped to [0, feed_cap].
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

OK, WARNING, CRITICAL = "OK", "WARNING", "CRITICAL"
NORMAL, DEGRADED, FAIL_SAFE = "NORMAL", "DEGRADED", "FAIL_SAFE"


@dataclass
class SensorSpec:
    unit: str
    min_valid: float          # physically plausible range (outside = invalid reading)
    max_valid: float
    warn_low: float
    warn_high: float
    crit_low: float
    crit_high: float
    critical: bool = False    # loss / critical violation -> FAIL_SAFE
    max_age_s: float = 0.5    # >0.5 s => 1 missed 1 Hz cycle triggers LOST (R11 <= 1 s)


@dataclass
class ControlConfig:
    sensors: dict
    pv_name: str = "glucose_est"
    setpoint: float = 0.5            # g/L residual glucose target
    kp: float = 0.005                # L/h per (g/L)
    feed_nominal: float = 0.0108     # L/h (0.180 mL/min calculated F_max)
    feed_locked_limit: float = 0.01242  # L/h (0.207 mL/min, 115% locked operating limit)
    feed_cap: float = 0.01296        # L/h (0.216 mL/min, 120% software/hardware upper cap)
    feed_safe: float = 0.0054        # L/h (0.090 mL/min, 50% safe feed while DEGRADED)


DEFAULT_CONFIG = ControlConfig(sensors={
    "temperature": SensorSpec("C", 0.0, 60.0, 28.5, 31.5, 26.0, 34.0, critical=True),
    "pH": SensorSpec("-", 0.0, 14.0, 6.8, 7.2, 6.5, 7.5, critical=True),
    "DO": SensorSpec("%", 0.0, 120.0, 30.0, 110.0, 15.0, 115.0),
    "glucose_est": SensorSpec("g/L", 0.0, 100.0, 0.05, 5.0, 0.0, 20.0),
})


def lph_to_mlmin(feed_lph: float) -> float:
    """Convert feed rate from L/h to mL/min."""
    return feed_lph * 1000.0 / 60.0


def mlmin_to_lph(feed_mlmin: float) -> float:
    """Convert feed rate from mL/min to L/h."""
    return feed_mlmin * 60.0 / 1000.0


@dataclass
class ControlAction:
    t: float
    feed_Lph: float
    state: str
    alarms: list = field(default_factory=list)   # [(level, message)]
    pv: float | None = None


def is_valid(value, spec: SensorSpec) -> bool:
    return (value is not None and isinstance(value, (int, float))
            and math.isfinite(value) and spec.min_valid <= value <= spec.max_valid)


def check_limits(value, spec: SensorSpec) -> str:
    """Stateless alarm level for one value (used by the dashboard too)."""
    if not is_valid(value, spec):
        return CRITICAL if spec.critical else WARNING
    if value < spec.crit_low or value > spec.crit_high:
        return CRITICAL
    if value < spec.warn_low or value > spec.warn_high:
        return WARNING
    return OK


class FeedController:
    def __init__(self, cfg: ControlConfig = DEFAULT_CONFIG):
        self.cfg = cfg
        self.reset()

    def reset(self):
        """Operator acknowledgement: clears the fail-safe latch."""
        self.latched = False
        self.last_good: dict = {}
        self.last_seen: dict = {}
        self._t0 = None

    def update(self, t: float, readings: dict) -> ControlAction:
        cfg = self.cfg
        if self._t0 is None:
            self._t0 = t
        alarms, lost, crit_violation = [], [], False

        for name, spec in cfg.sensors.items():
            v = readings.get(name)
            if is_valid(v, spec):
                self.last_good[name] = v
                self.last_seen[name] = t
                lvl = check_limits(v, spec)
                if lvl != OK:
                    alarms.append((lvl, f"{name}={v:g} {spec.unit} out of band"))
                    if lvl == CRITICAL and spec.critical:
                        crit_violation = True
            age = t - self.last_seen.get(name, self._t0)
            if age > spec.max_age_s:
                lost.append(name)
                alarms.append((CRITICAL if spec.critical else WARNING,
                               f"{name} sensor lost ({age:.0f}s without valid data)"))

        crit_lost = any(cfg.sensors[n].critical for n in lost)
        if crit_lost or crit_violation:
            self.latched = True

        pv = self.last_good.get(cfg.pv_name)
        if self.latched:
            state, feed = FAIL_SAFE, 0.0
            alarms.append((CRITICAL, "FAIL-SAFE latched: feed stopped, operator reset required"))
        elif cfg.pv_name in lost or pv is None:
            state, feed = DEGRADED, cfg.feed_safe
        else:
            state = NORMAL
            feed = cfg.feed_nominal + cfg.kp * (cfg.setpoint - pv)

        feed = min(max(feed, 0.0), cfg.feed_cap)   # hard feed cap, always last
        return ControlAction(t, feed, state, alarms, pv)
