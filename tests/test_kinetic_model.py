import unittest
from pathlib import Path

from src import kinetic_model as km

DATA = Path(__file__).resolve().parents[1] / "data" / "sample_batch.csv"


class TestKinetic(unittest.TestCase):
    def test_mape_basic(self):
        self.assertAlmostEqual(km.mape([10, 20], [11, 18]), 10.0)

    def test_simulation_mass_balance(self):
        p = km.Params(mu_max=0.4, Ks=0.1, Yxs=0.4, alpha=0.05, beta=0.0)
        s = km.simulate(p, (0.2, 20.0, 0.0, 1.0), [0, 5, 10, 15])
        self.assertTrue((s.glucose_gL >= -1e-6).all())
        self.assertLess(s.glucose_gL.iloc[-1], 0.1)          # glucose consumed
        self.assertAlmostEqual(s.biomass_gL.iloc[-1], 0.2 + 0.4 * 20, delta=0.5)

    def test_fit_recovers_parameters(self):
        r = km.fit(DATA)
        self.assertLess(r.mape["overall"], 10.0)
        self.assertAlmostEqual(r.params.mu_max, 0.45, delta=0.08)
        self.assertAlmostEqual(r.params.Yxs, 0.42, delta=0.06)

    def test_cross_validation(self):
        cv = km.cross_validate(DATA)
        self.assertEqual(cv["mode"], "leave-one-experiment-out")
        self.assertEqual(cv["folds"], 3)
        self.assertLess(cv["mape"]["overall"], 15.0)

    def test_missing_columns_rejected(self):
        import pandas as pd
        with self.assertRaises(ValueError):
            km.load_data(pd.DataFrame({"time_h": [0, 1]}))


if __name__ == "__main__":
    unittest.main()
