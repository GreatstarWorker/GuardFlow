import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from phase3_score_diagnostic import run_phase3_score_diagnostic  # noqa: E402
from train_model import FEATURE_KEYS, LABEL_MAPPING, ModelBundle, SigmoidCalibrator  # noqa: E402


class _IdentityScaler:
    def transform(self, values):
        return np.asarray(values, dtype=float)


class _ScoreModel:
    def predict_proba(self, values):
        values = np.asarray(values, dtype=float)
        probs = np.clip(values[:, 0] / 100.0, 0.0, 1.0)
        return np.column_stack([1.0 - probs, probs])


class _ShiftedCalibratorModel:
    def predict_proba(self, values):
        values = np.asarray(values, dtype=float).reshape(-1, 1)
        probs = np.clip(values[:, 0] * 0.8 + 0.1, 0.0, 1.0)
        return np.column_stack([1.0 - probs, probs])


def _row(label: str, scale: float) -> dict[str, float | str]:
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
        "Fwd Pkt Len Max": 100.0 * scale,
        "Fwd Pkt Len Min": 30.0 * scale,
        "Fwd Pkt Len Std": 5.0 * scale,
        "Bwd Pkt Len Mean": 78.0 * scale,
        "Bwd Pkt Len Max": 96.0 * scale,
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


def test_run_phase3_score_diagnostic_reports_raw_and_calibrated_auc(tmp_path: Path):
    train_csv = tmp_path / "train.csv"
    test_csv = tmp_path / "test.csv"
    bundle_path = tmp_path / "bundle.pkl"
    report_path = tmp_path / "report.json"

    pd.DataFrame(
        [
            _row("Benign", 0.10),
            _row("Benign", 0.15),
            _row("Infilteration", 0.80),
            _row("Infilteration", 0.90),
        ]
    ).to_csv(train_csv, index=False)
    pd.DataFrame(
        [
            _row("Benign", 0.20),
            _row("Bot", 0.70),
            _row("Infilteration", 0.85),
        ]
    ).to_csv(test_csv, index=False)

    bundle = ModelBundle(
        engine1_model=_ScoreModel(),
        scaler=_IdentityScaler(),
        feature_list=list(FEATURE_KEYS),
        thresholds={"engine1_high_threshold": 0.75, "engine1_low_threshold": 0.50, "engine2_anomaly_threshold": 0.0},
        label_mapping=LABEL_MAPPING,
        engine1_calibrator=SigmoidCalibrator(model=_ShiftedCalibratorModel()),
        active_feature_keys=list(FEATURE_KEYS),
    )
    with bundle_path.open("wb") as handle:
        import pickle

        pickle.dump(bundle, handle)

    args = type(
        "Args",
        (),
        {
            "bundle": str(bundle_path),
            "train_data": [str(train_csv)],
            "validation_data": None,
            "test_data": [str(test_csv)],
            "label_column": "Label",
            "chunksize": 8,
            "output_json": str(report_path),
        },
    )()

    report = run_phase3_score_diagnostic(args)

    assert report["summary"]["overall_rows"] == 7
    assert report["summary"]["overall_raw_roc_auc"] is not None
    assert report["summary"]["overall_calibrated_roc_auc"] is not None
    train_group = next(group for group in report["groups"] if group["group"] == "train")
    test_group = next(group for group in report["groups"] if group["group"] == "test")
    assert train_group["raw_roc_auc"] == 1.0
    assert test_group["engine1_alert_detection_rate"] == 1.0
    assert any(item["family"] == "Bot" for item in test_group["families"])
    assert any(item["source_file"] == "test.csv" for item in test_group["source_files"])
    saved = json.loads(report_path.read_text(encoding="utf-8"))
    assert saved["summary"]["overall_rows"] == 7
