import unittest

from src.control import (CRITICAL, DEFAULT_CONFIG, DEGRADED, FAIL_SAFE, NORMAL, OK,
                         WARNING, FeedController, check_limits)
from src.simulation import run_scenario

GOOD = {"temperature": 30.0, "pH": 7.0, "DO": 40.0, "glucose_est": 0.2}
CAP = DEFAULT_CONFIG.feed_cap


def good(**kw):
    return {**GOOD, **kw}


class TestFeedCap(unittest.TestCase):
    def test_feed_never_exceeds_cap(self):
        c = FeedController()
        for i, pv in enumerate([0.0, 0.2, -5.0, 1e-9]):     # strong demand -> must clip
            a = c.update(i * 10, good(glucose_est=max(pv, 0)))
            self.assertLessEqual(a.feed_Lph, CAP)
            self.assertGreaterEqual(a.feed_Lph, 0.0)

    def test_feed_zero_when_glucose_high(self):
        a = FeedController().update(0, good(glucose_est=50.0))
        self.assertEqual(a.feed_Lph, 0.0)

    def test_cap_holds_in_full_simulation(self):
        self.assertLessEqual(run_scenario(None).feed_Lph.max(), CAP + 1e-12)


class TestFailSafe(unittest.TestCase):
    def test_critical_sensor_loss_stops_feed_and_latches(self):
        c = FeedController()
        c.update(0, good())
        a = c.update(1, good(pH=None))                       # > max_age_s (1 cycle @ 1 Hz)
        self.assertEqual((a.state, a.feed_Lph), (FAIL_SAFE, 0.0))
        a = c.update(10, good())                             # sensor back, still latched
        self.assertEqual((a.state, a.feed_Lph), (FAIL_SAFE, 0.0))
        c.reset()
        self.assertEqual(c.update(11, good()).state, NORMAL)

    def test_critical_violation_triggers_fail_safe(self):
        a = FeedController().update(0, good(temperature=36.0))
        self.assertEqual((a.state, a.feed_Lph), (FAIL_SAFE, 0.0))

    def test_invalid_reading_treated_as_missing(self):
        c = FeedController()
        c.update(0, good())
        a = c.update(1, good(pH=float("nan")))
        self.assertEqual(a.state, FAIL_SAFE)

    def test_noncritical_pv_loss_is_degraded_with_safe_feed(self):
        c = FeedController()
        c.update(0, good())
        a = c.update(1, good(glucose_est=None))
        self.assertEqual(a.state, DEGRADED)
        self.assertEqual(a.feed_Lph, DEFAULT_CONFIG.feed_safe)

    def test_scenarios_end_in_expected_states(self):
        self.assertEqual(run_scenario("ph_loss").state.iloc[-1], FAIL_SAFE)
        self.assertEqual(run_scenario("glucose_loss").state.iloc[-1], DEGRADED)
        self.assertEqual(run_scenario(None).state.iloc[-1], NORMAL)
        self.assertEqual(run_scenario("ph_loss").feed_Lph.iloc[-1], 0.0)


class TestAlarms(unittest.TestCase):
    def test_levels(self):
        s = DEFAULT_CONFIG.sensors["pH"]
        self.assertEqual(check_limits(7.0, s), OK)
        self.assertEqual(check_limits(7.3, s), WARNING)
        self.assertEqual(check_limits(7.8, s), CRITICAL)
        self.assertEqual(check_limits(None, s), CRITICAL)


if __name__ == "__main__":
    unittest.main()
