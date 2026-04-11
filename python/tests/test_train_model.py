import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from train_model import (  # noqa: E402
    FEATURE_KEYS,
    LABEL_MAPPING,
    ModelBundle,
    _build_feature_frame,
    _evaluate,
    _select_thresholds,
    compute_sha256,
    extract_features,
    normalize_label,
    train,
    update_config,
)


class _IdentityScaler:
    def transform(self, values):
        return np.array(values, dtype=float)


class _PredictProbaModel:
    def predict_proba(self, values):
        values = np.array(values, dtype=float)
        probs = np.clip(values[:, 0], 0.0, 1.0)
        return np.column_stack([1.0 - probs, probs])


def test_extract_features_happy_path():
    row = {"f1": "1.5", "f2": "2"}
    assert extract_features(row, ["f1", "f2"]) == [1.5, 2.0]


def test_extract_features_missing_key():
    row = {"f1": "1"}
    with pytest.raises(ValueError):
        extract_features(row, ["f1", "f2"])


def test_extract_features_invalid_value():
    row = {"f1": "abc", "f2": "2"}
    with pytest.raises(ValueError):
        extract_features(row, ["f1", "f2"])


def test_normalize_label_benign():
    assert normalize_label("BENIGN") == 0


def test_normalize_label_attack():
    assert normalize_label("DoS attacks-Hulk") == 1


def test_normalize_label_invalid():
    with pytest.raises(ValueError):
        normalize_label("unknown")


def test_model_bundle_predict_proba_uses_engine1_model():
    bundle = ModelBundle(
        engine1_model=_PredictProbaModel(),
        scaler=_IdentityScaler(),
        feature_list=["f1"],
        thresholds={"engine1_high_threshold": 0.8, "engine1_low_threshold": 0.5, "engine2_anomaly_threshold": 0.0},
        label_mapping=LABEL_MAPPING,
        active_feature_keys=["f1"],
    )
    proba = bundle.predict_proba([[0.0], [0.25], [1.0]])
    assert proba == [[1.0, 0.0], [0.75, 0.25], [0.0, 1.0]]


def test_build_feature_frame_maps_cic_columns():
    frame = pd.DataFrame(
        {
            "Flow Duration": [10.0],
            "Tot Fwd Pkts": [3.0],
            "Tot Bwd Pkts": [2.0],
            "TotLen Fwd Pkts": [120.0],
            "TotLen Bwd Pkts": [60.0],
            "Pkt Len Min": [10.0],
            "Pkt Len Max": [70.0],
            "Pkt Len Mean": [36.0],
            "Pkt Len Std": [12.0],
            "Pkt Size Avg": [40.0],
            "Fwd Pkt Len Mean": [40.0],
            "Fwd Pkt Len Std": [15.0],
            "Bwd Pkt Len Mean": [30.0],
            "Bwd Pkt Len Std": [8.0],
            "Flow IAT Min": [1.0],
            "Flow IAT Max": [8.0],
            "Flow IAT Mean": [4.0],
            "Flow IAT Std": [2.0],
            "Fwd IAT Mean": [3.0],
            "Bwd IAT Mean": [5.0],
            "SYN Flag Cnt": [1.0],
            "FIN Flag Cnt": [0.0],
            "RST Flag Cnt": [0.0],
            "PSH Flag Cnt": [1.0],
            "ACK Flag Cnt": [2.0],
            "URG Flag Cnt": [0.0],
            "ECE Flag Cnt": [0.0],
            "CWE Flag Count": [0.0],
            "Down/Up Ratio": [0.67],
            "Flow Byts/s": [18.0],
            "Flow Pkts/s": [0.5],
            "Fwd Pkts/s": [0.3],
            "Bwd Pkts/s": [0.2],
            "Subflow Fwd Pkts": [3.0],
            "Subflow Bwd Pkts": [2.0],
            "Protocol": [6.0],
            "Dst Port": [443.0],
            "Init Fwd Win Byts": [1024.0],
            "Init Bwd Win Byts": [2048.0],
        }
    )

    features = _build_feature_frame(frame, FEATURE_KEYS)
    row = features.iloc[0].to_dict()
    assert row["flow_pkts"] == 5.0
    assert row["flow_bytes"] == 180.0
    assert row["flow_iat_std"] == 2.0
    assert row["fwd_pkt_len_std"] == 15.0
    assert row["dst_port"] == 443.0


def test_select_thresholds_prefers_target_fpr():
    scores = np.array([0.01, 0.05, 0.2, 0.8, 0.9, 0.99], dtype=float)
    labels = np.array([0, 0, 0, 1, 1, 1], dtype=int)
    raw_labels = np.array(["Benign", "Benign", "Benign", "DoS attacks-Hulk", "DoS attacks-Hulk", "DoS attacks-Hulk"])
    thresholds = _select_thresholds(
        scores,
        labels,
        raw_labels,
        {"DoS attacks-Hulk"},
        target_fpr=0.05,
    )
    assert 0.0 <= thresholds["engine1_low_threshold"] <= thresholds["engine1_high_threshold"] <= 1.0


def test_evaluate_returns_fpr_and_fnr():
    scores = np.array([0.1, 0.2, 0.9, 0.95], dtype=float)
    labels = np.array([0, 0, 1, 1], dtype=int)
    result = _evaluate(scores, labels, high_threshold=0.8)
    assert result["system_fpr"] == 0.0
    assert result["known_attack_fnr"] == 0.0
    assert result["roc_auc"] is not None


def test_compute_sha256(tmp_path: Path):
    target = tmp_path / "sample.txt"
    target.write_text("abc", encoding="utf-8")
    assert (
        compute_sha256(target)
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_update_config_updates_only_target(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"raw_topic": "a", "model_sha256": "old"}))
    updated = update_config(config_path, {"model_sha256": "new"})
    assert updated == {"raw_topic": "a", "model_sha256": "new"}
    assert json.loads(config_path.read_text()) == updated


def test_train_exports_supervised_bundle(tmp_path: Path):
    train_csv = tmp_path / "train.csv"
    test_csv = tmp_path / "test.csv"
    baseline_csv = tmp_path / "baseline.csv"
    config = tmp_path / "config.json"
    output = tmp_path / "model.pkl"

    rows = [
        {
            "Flow Duration": 100,
            "Tot Fwd Pkts": 10,
            "Tot Bwd Pkts": 8,
            "TotLen Fwd Pkts": 1000,
            "TotLen Bwd Pkts": 900,
            "Pkt Len Min": 40,
            "Pkt Len Max": 300,
            "Pkt Len Mean": 105,
            "Pkt Len Std": 25,
            "Pkt Size Avg": 108,
            "Fwd Pkt Len Mean": 110,
            "Fwd Pkt Len Std": 20,
            "Bwd Pkt Len Mean": 99,
            "Bwd Pkt Len Std": 18,
            "Flow IAT Min": 1,
            "Flow IAT Max": 10,
            "Flow IAT Mean": 5,
            "Flow IAT Std": 3,
            "Fwd IAT Mean": 4,
            "Bwd IAT Mean": 6,
            "SYN Flag Cnt": 0,
            "FIN Flag Cnt": 1,
            "RST Flag Cnt": 0,
            "PSH Flag Cnt": 1,
            "ACK Flag Cnt": 8,
            "URG Flag Cnt": 0,
            "ECE Flag Cnt": 0,
            "CWE Flag Count": 0,
            "Down/Up Ratio": 0.8,
            "Flow Byts/s": 190,
            "Flow Pkts/s": 1.8,
            "Fwd Pkts/s": 1.0,
            "Bwd Pkts/s": 0.8,
            "Subflow Fwd Pkts": 10,
            "Subflow Bwd Pkts": 8,
            "Protocol": 6,
            "Dst Port": 443,
            "Init Fwd Win Byts": 1024,
            "Init Bwd Win Byts": 2048,
            "Label": "Benign",
        },
        {
            "Flow Duration": 30,
            "Tot Fwd Pkts": 200,
            "Tot Bwd Pkts": 2,
            "TotLen Fwd Pkts": 8000,
            "TotLen Bwd Pkts": 40,
            "Pkt Len Min": 20,
            "Pkt Len Max": 80,
            "Pkt Len Mean": 39,
            "Pkt Len Std": 9,
            "Pkt Size Avg": 39.8,
            "Fwd Pkt Len Mean": 40,
            "Fwd Pkt Len Std": 7,
            "Bwd Pkt Len Mean": 20,
            "Bwd Pkt Len Std": 5,
            "Flow IAT Min": 0,
            "Flow IAT Max": 1,
            "Flow IAT Mean": 0.2,
            "Flow IAT Std": 0.4,
            "Fwd IAT Mean": 0.1,
            "Bwd IAT Mean": 1.5,
            "SYN Flag Cnt": 50,
            "FIN Flag Cnt": 0,
            "RST Flag Cnt": 10,
            "PSH Flag Cnt": 0,
            "ACK Flag Cnt": 1,
            "URG Flag Cnt": 0,
            "ECE Flag Cnt": 0,
            "CWE Flag Count": 0,
            "Down/Up Ratio": 0.01,
            "Flow Byts/s": 10000,
            "Flow Pkts/s": 500,
            "Fwd Pkts/s": 495,
            "Bwd Pkts/s": 5,
            "Subflow Fwd Pkts": 200,
            "Subflow Bwd Pkts": 2,
            "Protocol": 6,
            "Dst Port": 80,
            "Init Fwd Win Byts": 4096,
            "Init Bwd Win Byts": 0,
            "Label": "DoS attacks-Hulk",
        },
    ]

    frame = pd.DataFrame(rows * 4)
    frame.to_csv(train_csv, index=False)
    frame.to_csv(test_csv, index=False)
    frame[frame["Label"] == "Benign"].to_csv(baseline_csv, index=False)
    config.write_text(json.dumps({"model_sha256": "old"}), encoding="utf-8")

    args = type(
        "Args",
        (),
        {
            "train_data": [str(train_csv)],
            "validation_data": None,
            "test_data": [str(test_csv)],
            "baseline_data": [str(baseline_csv)],
            "label_column": "Label",
            "output": str(output),
            "config": str(config),
            "algorithm": "histgb",
            "chunksize": 2,
            "max_class_rows": 4,
            "max_benign_rows": 4,
            "max_attack_family_rows": 4,
            "alpha": 1e-4,
            "epochs": 2,
            "random_state": 42,
            "target_fpr": 0.05,
            "balance_attack_families": False,
            "max_baseline_rows": 4,
        },
    )()

    result = train(args)
    assert output.exists()
    assert Path(result["metadata_path"]).exists()
    assert result["feature_list"] == FEATURE_KEYS
    assert "engine1_high_threshold" in result["thresholds"]
    assert "engine2_anomaly_threshold" in result["thresholds"]
    assert result["engine2_available"] is True
    assert result["engine2_train_rows"] == 4
