import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from eval_framework import evaluate_loafo  # noqa: E402
from train_model import FEATURE_KEYS, LABEL_MAPPING, ModelBundle  # noqa: E402


class _IdentityScaler:
    def transform(self, values):
        return np.asarray(values, dtype=float)


class _BundleModel:
    def predict_proba(self, values):
        values = np.asarray(values, dtype=float)
        probs = np.clip(values[:, 0], 0.0, 1.0)
        return np.column_stack([1.0 - probs, probs])


def _base_row(label: str, scale: float) -> dict[str, float | str]:
    return {
        "Flow Duration": 100.0 * scale,
        "Tot Fwd Pkts": 10.0 * scale,
        "Tot Bwd Pkts": 8.0 * scale,
        "TotLen Fwd Pkts": 900.0 * scale,
        "TotLen Bwd Pkts": 800.0 * scale,
        "Pkt Len Min": 20.0 * scale,
        "Pkt Len Max": 120.0 * scale,
        "Pkt Len Mean": 80.0 * scale,
        "Pkt Len Std": 8.0 * scale,
        "Pkt Size Avg": 82.0 * scale,
        "Fwd Pkt Len Mean": 82.0 * scale,
        "Fwd Pkt Len Max": 110.0 * scale,
        "Fwd Pkt Len Min": 30.0 * scale,
        "Fwd Pkt Len Std": 5.0 * scale,
        "Bwd Pkt Len Mean": 78.0 * scale,
        "Bwd Pkt Len Max": 100.0 * scale,
        "Bwd Pkt Len Min": 25.0 * scale,
        "Bwd Pkt Len Std": 4.0 * scale,
        "Flow IAT Min": 1.0 * scale,
        "Flow IAT Max": 10.0 * scale,
        "Flow IAT Mean": 5.0 * scale,
        "Flow IAT Std": 1.5 * scale,
        "Fwd IAT Mean": 4.0 * scale,
        "Fwd IAT Max": 8.0 * scale,
        "Fwd IAT Min": 1.0 * scale,
        "Fwd IAT Std": 1.0 * scale,
        "Bwd IAT Mean": 6.0 * scale,
        "Bwd IAT Max": 9.0 * scale,
        "Bwd IAT Min": 2.0 * scale,
        "Bwd IAT Std": 1.2 * scale,
        "Active Mean": 10.0 * scale,
        "Active Max": 12.0 * scale,
        "Active Min": 8.0 * scale,
        "Active Std": 1.5 * scale,
        "Idle Mean": 20.0 * scale,
        "Idle Max": 24.0 * scale,
        "Idle Min": 16.0 * scale,
        "Idle Std": 2.0 * scale,
        "SYN Flag Cnt": 1.0 * scale,
        "FIN Flag Cnt": 0.0,
        "RST Flag Cnt": 0.0,
        "PSH Flag Cnt": 1.0 * scale,
        "ACK Flag Cnt": 8.0 * scale,
        "URG Flag Cnt": 0.0,
        "ECE Flag Cnt": 0.0,
        "CWE Flag Count": 0.0,
        "Down/Up Ratio": 0.8,
        "Flow Byts/s": 100.0 * scale,
        "Flow Pkts/s": 2.0 * scale,
        "Fwd Pkts/s": 1.0 * scale,
        "Bwd Pkts/s": 1.0 * scale,
        "Subflow Fwd Pkts": 10.0 * scale,
        "Subflow Fwd Byts": 900.0 * scale,
        "Subflow Bwd Pkts": 8.0 * scale,
        "Subflow Bwd Byts": 800.0 * scale,
        "Protocol": 6.0,
        "Dst Port": 443.0,
        "Init Fwd Win Byts": 1024.0,
        "Init Bwd Win Byts": 2048.0,
        "Label": label,
    }


def _write_dataset(path: Path, rows: list[dict[str, float | str]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False)


def test_evaluate_loafo_generates_report_and_updates_bundle(tmp_path: Path):
    train_csv = tmp_path / "train.csv"
    test_csv = tmp_path / "test.csv"
    baseline_csv = tmp_path / "baseline.csv"
    bundle_path = tmp_path / "bundle.pkl"
    report_path = tmp_path / "report.json"
    tuned_bundle_path = tmp_path / "bundle_tuned.pkl"
    config_path = tmp_path / "config.json"

    train_rows: list[dict[str, float | str]] = []
    test_rows: list[dict[str, float | str]] = []
    baseline_rows: list[dict[str, float | str]] = []

    for _ in range(30):
        benign = _base_row("Benign", 1.0)
        train_rows.append(benign)
        test_rows.append(benign)
        baseline_rows.append(benign)
    for _ in range(20):
        train_rows.append(_base_row("DoS attacks-Hulk", 3.5))
        train_rows.append(_base_row("Infilteration", 2.8))
        test_rows.append(_base_row("DoS attacks-Hulk", 3.4))
        test_rows.append(_base_row("Infilteration", 2.7))

    _write_dataset(train_csv, train_rows)
    _write_dataset(test_csv, test_rows)
    _write_dataset(baseline_csv, baseline_rows)
    config_path.write_text(json.dumps({"model_sha256": "old"}), encoding="utf-8")

    bundle = ModelBundle(
        engine1_model=_BundleModel(),
        scaler=_IdentityScaler(),
        feature_list=list(FEATURE_KEYS),
        thresholds={
            "engine1_high_threshold": 0.9,
            "engine1_low_threshold": 0.8,
            "engine2_anomaly_threshold": 0.7,
        },
        label_mapping=LABEL_MAPPING,
        active_feature_keys=list(FEATURE_KEYS),
        metadata={"algorithm": "seed"},
    )
    with bundle_path.open("wb") as handle:
        import pickle

        pickle.dump(bundle, handle)

    args = type(
        "Args",
        (),
        {
            "train_data": [str(train_csv)],
            "validation_data": None,
            "test_data": [str(test_csv)],
            "baseline_data": [str(baseline_csv)],
            "bundle": str(bundle_path),
            "output_report": str(report_path),
            "output_bundle": str(tuned_bundle_path),
            "config": str(config_path),
            "label_column": "Label",
            "algorithm": "extra_trees",
            "holdout_families": None,
            "chunksize": 64,
            "target_fpr": 0.05,
            "target_unknown_detection_rate": 0.80,
            "max_benign_rows": 30,
            "max_attack_family_rows": 20,
            "max_baseline_rows": 30,
            "max_eval_benign_rows": 30,
            "max_eval_attack_rows_per_family": 20,
            "random_state": 42,
        },
    )()

    report = evaluate_loafo(args)

    assert report_path.exists()
    assert tuned_bundle_path.exists()
    assert report["summary"]["split_count"] == 2
    assert len(report["splits"]) == 2
    assert report["summary"]["thresholds"]["engine1_low_threshold"] <= report["summary"]["thresholds"]["engine1_high_threshold"]
    assert "end_to_end_alert_or_suspect_rate_mean" in report["summary"]
    assert "engine1_block_fpr" in report["splits"][0]
    assert "engine1_known_attack_block_fnr" in report["splits"][0]
    assert "end_to_end_known_attack_fnr" in report["splits"][0]
    assert "bundle_sha256" in report
    written = json.loads(report_path.read_text(encoding="utf-8"))
    assert written["summary"]["split_count"] == 2
    assert json.loads(config_path.read_text(encoding="utf-8"))["model_sha256"] == report["bundle_sha256"]
