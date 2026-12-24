"""Regression and scientific-evaluation tests for backend/ml_engine.py."""

import math
import unittest

from backend import ml_engine


def _demo_month_value():
    return {
        "values": [
            {"month": i, "value": 1000 + i * 150 + (i ** 2) * 10}
            for i in range(1, 13)
        ]
    }


class TestMlEngine(unittest.TestCase):
    def test_builtin_month_value_targets_value_not_month(self):
        result = ml_engine.train_and_predict("Linear Regression", _demo_month_value())
        self.assertNotIn("error", result)
        self.assertEqual(result["target_column"], "value")
        self.assertEqual(len(result["forecast"]), 5)
        self.assertGreater(result["forecast"][0]["value"], 2000)

    def test_explicit_target_overrides_default(self):
        payload = {"values": [{"a": i, "b": 10 * i, "value": 100 + i} for i in range(1, 11)]}
        result = ml_engine.train_and_predict("Linear Regression", payload, target_col="b")
        self.assertNotIn("error", result)
        self.assertEqual(result["target_column"], "b")

    def test_rejects_idx_and_missing_target(self):
        res_idx = ml_engine.train_and_predict("Linear Regression", _demo_month_value(), target_col="_idx")
        self.assertIn("error", res_idx)

        res_missing = ml_engine.train_and_predict(
            "Linear Regression", _demo_month_value(), target_col="does_not_exist"
        )
        self.assertIn("error", res_missing)

    def test_ambiguous_numeric_columns_require_explicit_target(self):
        payload = {"values": [{"col_a": i, "col_b": i * 2} for i in range(1, 10)]}
        result = ml_engine.train_and_predict("Linear Regression", payload)
        self.assertIn("error", result)
        self.assertIn("target_column", result["error"])

    def test_rejects_empty_small_and_invalid_inputs(self):
        self.assertIn("error", ml_engine.train_and_predict("Linear Regression", {}))
        self.assertIn("error", ml_engine.train_and_predict("Linear Regression", {"values": []}))

        for n in (1, 2, 3, 4):
            payload = {"values": [{"value": float(i)} for i in range(n)]}
            self.assertIn("error", ml_engine.train_and_predict("Linear Regression", payload))

        no_num = {"values": [{"label": f"item_{i}"} for i in range(6)]}
        self.assertIn("error", ml_engine.train_and_predict("Linear Regression", no_num))

        with_null = {"values": [{"value": 1.0}, {"value": None}, {"value": 3.0}, {"value": 4.0}, {"value": 5.0}]}
        self.assertIn("error", ml_engine.train_and_predict("Linear Regression", with_null))

        with_inf = {
            "values": [
                {"value": 1.0},
                {"value": 2.0},
                {"value": float("inf")},
                {"value": 4.0},
                {"value": 5.0},
            ]
        }
        self.assertIn("error", ml_engine.train_and_predict("Linear Regression", with_inf))

    def test_rejects_unknown_model_type(self):
        res = ml_engine.train_and_predict("MysteryModel", _demo_month_value())
        self.assertIn("error", res)

    def test_all_four_models_run_with_honest_metadata(self):
        payload = _demo_month_value()
        for model_name in ml_engine.SUPPORTED_MODELS:
            res = ml_engine.train_and_predict(model_name, payload, target_col="value")
            self.assertNotIn("error", res, f"{model_name} failed: {res}")
            self.assertEqual(res["split_method"], "chronological_holdout")
            self.assertEqual(res["training_samples"] + res["test_samples"], 12)
            self.assertIsNone(res["confidence"])
            self.assertIn("not_calibrated", res["uncertainty_method"])
            self.assertEqual(res["metrics"]["baseline_name"], "naive_last_observed_value")
            self.assertIsNotNone(res["metrics"]["baseline_mae"])
            self.assertGreaterEqual(res["inference_latency_ms"], 0.0)
            for step in res["forecast"]:
                self.assertTrue(math.isfinite(step["value"]))
                self.assertLessEqual(step["lower"], step["value"])
                self.assertGreaterEqual(step["upper"], step["value"])

    def test_constant_target_is_handled_safely(self):
        payload = {"values": [{"value": 42.0} for _ in range(8)]}
        res = ml_engine.train_and_predict("Linear Regression", payload, target_col="value")
        self.assertNotIn("error", res)
        self.assertEqual(res["metrics"]["mae"], 0.0)
        self.assertEqual(res["metrics"]["rmse"], 0.0)

    def test_oversized_payload_rejected(self):
        payload = {"values": [{"value": 1.0}] * (ml_engine.MAX_INPUT_ROWS + 1)}
        res = ml_engine.train_and_predict("Linear Regression", payload, target_col="value")
        self.assertIn("error", res)

    def test_chronological_split_preserves_negative_r2_on_regime_reversal(self):
        # Strictly rising train followed by sharply dropping test causes negative R² for linear extrapolation
        values = [10, 20, 30, 40, 50, 60, 70, 80, 10, 5]
        payload = {"values": [{"value": v} for v in values]}
        res = ml_engine.train_and_predict("Linear Regression", payload, target_col="value")
        self.assertNotIn("error", res)
        self.assertIsNotNone(res["metrics"]["r2_score"])
        self.assertLess(res["metrics"]["r2_score"], 0.0)

    def test_deterministic_reproducibility(self):
        payload = _demo_month_value()
        run1 = ml_engine.train_and_predict("Random Forest", payload, target_col="value")
        run2 = ml_engine.train_and_predict("Random Forest", payload, target_col="value")
        self.assertEqual(run1["metrics"]["mae"], run2["metrics"]["mae"])
        self.assertEqual(run1["forecast"], run2["forecast"])


if __name__ == "__main__":
    unittest.main()
