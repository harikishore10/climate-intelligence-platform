from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.generate_synthetic import generate_synthetic_climate_dataset
from src.data.preprocessing import preprocess
from src.features.baseline import calculate_baseline, lookup_baseline
from src.ml.anomaly import (
    DEFAULT_STAT_VARIABLES,
    classify_severity,
    detect_anomalies,
    evaluate_anomaly_detection,
    load_anomaly_model,
    predict_isolation_forest,
    run_anomaly_evaluation,
    save_anomaly_model,
    train_isolation_forest,
)


class AnomalyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.synthetic = generate_synthetic_climate_dataset(seed=42)
        cls.clean_df = preprocess([record.to_dict() for record in cls.synthetic.records])
        cls.baseline = calculate_baseline(cls.clean_df)
        cls.model_bundle = train_isolation_forest(cls.clean_df, contamination=0.02, random_state=42)

    def test_normal_observation_has_no_statistical_flag(self) -> None:
        baseline_stats = lookup_baseline(self.baseline, "temperature", month=1)
        z_score = 0.0
        severity = classify_severity(
            z_score=z_score,
            percentile_flag=False,
            ml_anomaly_flag=False,
            observed_value=float(baseline_stats["mean"]),
            baseline_stats=baseline_stats,
        )
        self.assertEqual(severity, "LOW")

    def test_known_synthetic_anomaly_periods_are_detected(self) -> None:
        detections = detect_anomalies(
            self.clean_df,
            self.baseline,
            model_bundle=self.model_bundle,
            variables=DEFAULT_STAT_VARIABLES,
            zscore_threshold=2.3,
        )
        event_timestamps = set()
        for event in self.synthetic.anomaly_events:
            current = pd.Timestamp(event.start)
            end = pd.Timestamp(event.end)
            while current <= end:
                event_timestamps.add(current)
                current += pd.Timedelta(hours=1)

        detected_timestamps = set(pd.to_datetime(detections["timestamp"]).tolist())
        self.assertGreater(len(detected_timestamps.intersection(event_timestamps)), 0)

    def test_severity_classification_levels(self) -> None:
        stats = {"p5": 10.0, "p99": 40.0}
        self.assertEqual(classify_severity(0.2, False, False, 20.0, stats), "LOW")
        self.assertEqual(classify_severity(2.2, False, False, 20.0, stats), "MODERATE")
        self.assertEqual(classify_severity(3.3, False, False, 20.0, stats), "HIGH")
        self.assertEqual(classify_severity(4.2, True, True, 45.0, stats), "CRITICAL")

    def test_missing_and_invalid_input_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            train_isolation_forest(self.clean_df.drop(columns=["temperature"]))

        broken_timestamps = self.clean_df.copy()
        broken_timestamps["timestamp"] = broken_timestamps["timestamp"].astype(object)
        broken_timestamps.loc[0, "timestamp"] = "invalid"
        with self.assertRaises(ValueError):
            detect_anomalies(broken_timestamps, self.baseline, self.model_bundle)

        with self.assertRaises(ValueError):
            train_isolation_forest(self.clean_df, contamination=0.0)

    def test_model_persistence_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            model_path = Path(temp_dir) / "iforest.pkl"
            save_anomaly_model(self.model_bundle, model_path)
            loaded_model = load_anomaly_model(model_path)

            original_flags = predict_isolation_forest(self.model_bundle, self.clean_df.iloc[:200])
            loaded_flags = predict_isolation_forest(loaded_model, self.clean_df.iloc[:200])
            self.assertTrue(np.array_equal(original_flags, loaded_flags))

    def test_output_schema(self) -> None:
        detections = detect_anomalies(self.clean_df.iloc[:400], self.baseline, self.model_bundle)
        expected_columns = {
            "timestamp",
            "variable",
            "observed_value",
            "baseline_statistics",
            "deviation",
            "z_score",
            "percentile_anomaly",
            "ml_anomaly",
            "ml_score",
            "severity",
            "reason",
        }
        self.assertEqual(set(detections.columns), expected_columns)

    def test_anomaly_evaluation_artifacts_and_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            outputs = run_anomaly_evaluation(Path(temp_dir) / "anomaly")

            self.assertTrue(outputs["metrics"].exists())
            self.assertTrue(outputs["detections"].exists())
            self.assertTrue(outputs["events"].exists())
            self.assertTrue(outputs["model"].exists())

            metrics = json.loads(outputs["metrics"].read_text(encoding="utf-8"))
            for key in ["precision", "recall", "f1"]:
                self.assertIn(key, metrics)
                self.assertGreaterEqual(metrics[key], 0.0)
                self.assertLessEqual(metrics[key], 1.0)

    def test_evaluate_anomaly_detection_returns_valid_scores(self) -> None:
        detections = detect_anomalies(self.clean_df, self.baseline, self.model_bundle)
        metrics = evaluate_anomaly_detection(detections, self.synthetic.anomaly_events, self.clean_df["timestamp"])
        self.assertGreaterEqual(metrics["precision"], 0.0)
        self.assertLessEqual(metrics["precision"], 1.0)
        self.assertGreaterEqual(metrics["recall"], 0.0)
        self.assertLessEqual(metrics["recall"], 1.0)

    def test_dry_hours_are_not_rainfall_anomalies(self) -> None:
        # Regression: rainfall p5 == p95 == 0 in dry months used to flag every dry hour.
        for model_bundle in (None, self.model_bundle):
            detections = detect_anomalies(self.clean_df, self.baseline, model_bundle)
            dry = (detections["variable"] == "rainfall") & (detections["observed_value"] == 0.0)
            self.assertEqual(int(dry.sum()), 0)

    def test_detector_meets_precision_and_recall_floor(self) -> None:
        detections = detect_anomalies(self.clean_df, self.baseline, self.model_bundle)
        metrics = evaluate_anomaly_detection(detections, self.synthetic.anomaly_events, self.clean_df["timestamp"])
        self.assertGreaterEqual(metrics["precision"], 0.35)
        self.assertGreaterEqual(metrics["recall"], 0.65)


if __name__ == "__main__":
    unittest.main()
