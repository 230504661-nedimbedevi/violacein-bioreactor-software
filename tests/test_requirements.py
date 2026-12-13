"""Requirement verification tests for R5, R9, R11 and engineering calculations."""
import time
import unittest
from pathlib import Path

from src import engineering as eng
from src import kinetic_model as km
from src.control import (CRITICAL, DEFAULT_CONFIG, FAIL_SAFE, FeedController,
                         check_limits, lph_to_mlmin)

DATA = Path(__file__).resolve().parents[1] / "data" / "sample_batch.csv"


class TestRequirements(unittest.TestCase):
    def test_R5_lobo_mape_below_20_pct(self):
        """R5/T5: Leave-one-batch-out cross-validation MAPE <= 20%."""
        cv = km.cross_validate(DATA)
        self.assertEqual(cv["mode"], "leave-one-experiment-out")
        self.assertLessEqual(cv["mape"]["overall"], 20.0)

    def test_R9_alarm_evaluation_latency_below_5s(self):
        """R9/T9: Alarm detection & controller evaluation latency <= 5 s."""
        c = FeedController()
        t0 = time.perf_counter()
        for t in range(20):
            act = c.update(float(t), {"temperature": 35.0, "pH": 7.0, "DO": 40.0, "glucose_est": 0.5})
            self.assertTrue(any(lvl == CRITICAL for lvl, _ in act.alarms))
            self.assertEqual(check_limits(35.0, DEFAULT_CONFIG.sensors["temperature"]), CRITICAL)
        elapsed_per_call = (time.perf_counter() - t0) / 20.0
        self.assertLess(elapsed_per_call, 5.0)

    def test_R11_sensor_loss_stop_within_1_cycle_and_feed_cap(self):
        """R11/T11: Sensor loss pump stop <= 1 cycle (<= 1 s at 1 Hz); flow <= 120% cap (0.216 mL/min)."""
        for _ in range(15):
            c = FeedController()
            a0 = c.update(0.0, {"temperature": 30.0, "pH": 7.0, "DO": 40.0, "glucose_est": 0.2})
            self.assertLessEqual(lph_to_mlmin(a0.feed_Lph), 0.216 + 1e-9)
            a1 = c.update(1.0, {"temperature": 30.0, "pH": None, "DO": 40.0, "glucose_est": 0.2})
            self.assertEqual(a1.state, FAIL_SAFE)
            self.assertEqual(a1.feed_Lph, 0.0)

    def test_engineering_calculations_match_consolidated_data(self):
        otr = eng.oxygen_balance()
        self.assertAlmostEqual(otr["OTR_mmol_L_h"], 85.904, places=3)
        self.assertAlmostEqual(otr["OUR_mmol_L_h"], 108.8, places=1)
        self.assertAlmostEqual(otr["required_min_kLa_1_h"], 658.6, places=1)

        feed = eng.feed_rate_limits()
        self.assertAlmostEqual(feed["F_max_mL_min"], 0.180, places=3)
        self.assertAlmostEqual(feed["cap_120_mL_min"], 0.216, places=3)
        self.assertAlmostEqual(feed["locked_115_mL_min"], 0.207, places=3)

        stats = eng.batch_statistics()
        self.assertAlmostEqual(stats["summary_all_4"]["crude_titer_gL"]["mean"], 1.54, places=2)
        self.assertAlmostEqual(stats["summary_all_4"]["crude_titer_gL"]["sd"], 0.29, places=2)
        self.assertAlmostEqual(stats["bioreactor_only_mean_titer_gL"], 1.5067, places=4)


if __name__ == "__main__":
    unittest.main()
