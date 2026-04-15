import json
from pathlib import Path
import pickle
import sys

import numpy as np
import pandas as pd
import pytest

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

import train_model as train_model_module

from train_model import (  # noqa: E402
    FEATURE_KEYS,
    ATTACK_CLASSIFIER_LABEL_MAPPING,
    ATTACK_CLASSIFIER_THRESHOLDS,
    LABEL_MAPPING,
    MockAttackClassifier,
    ModelBundle,
    _build_attack_sample_weight_multipliers,
    _build_feature_frame,
    _describe_validation_inputs,
    _evaluate,
    _evaluate_family_split,
    _evaluate_operating_metrics,
    _resolve_validation_inputs,
    _select_high_threshold,
    _select_low_threshold,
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
            "Fwd Pkt Len Max": [55.0],
            "Fwd Pkt Len Min": [15.0],
            "Fwd Pkt Len Std": [15.0],
            "Bwd Pkt Len Mean": [30.0],
            "Bwd Pkt Len Max": [45.0],
            "Bwd Pkt Len Min": [12.0],
            "Bwd Pkt Len Std": [8.0],
            "Flow IAT Min": [1.0],
            "Flow IAT Max": [8.0],
            "Flow IAT Mean": [4.0],
            "Flow IAT Std": [2.0],
            "Fwd IAT Mean": [3.0],
            "Fwd IAT Max": [6.0],
            "Fwd IAT Min": [1.0],
            "Fwd IAT Std": [1.5],
            "Bwd IAT Mean": [5.0],
            "Bwd IAT Max": [7.0],
            "Bwd IAT Min": [2.0],
            "Bwd IAT Std": [1.0],
            "Active Mean": [9.0],
            "Active Max": [12.0],
            "Active Min": [6.0],
            "Active Std": [2.0],
            "Idle Mean": [20.0],
            "Idle Max": [30.0],
            "Idle Min": [10.0],
            "Idle Std": [5.0],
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
            "Subflow Fwd Byts": [120.0],
            "Subflow Bwd Pkts": [2.0],
            "Subflow Bwd Byts": [60.0],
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
    assert row["fwd_pkt_len_max"] == 55.0
    assert row["bwd_iat_min"] == 2.0
    assert row["active_mean"] == 9.0
    assert row["idle_std"] == 5.0
    assert row["fwd_pkt_len_std"] == 15.0
    assert row["subflow_fwd_bytes"] == 120.0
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


def test_split_threshold_selection_prefers_dual_validation_objectives():
    high_scores = np.array([0.10, 0.20, 0.30, 0.80, 0.90], dtype=float)
    high_labels = np.array([0, 0, 0, 1, 1], dtype=int)
    high_raw_labels = np.array(["Benign", "Benign", "Benign", "Infilteration", "Infilteration"], dtype=object)
    high_threshold = _select_high_threshold(
        high_scores,
        high_labels,
        high_raw_labels,
        {"Infilteration"},
        target_fpr=0.05,
    )
    assert high_threshold == 0.8

    low_scores = np.array([0.10, 0.25, 0.35, 0.62, 0.78, 0.86], dtype=float)
    low_labels = np.array([0, 0, 0, 1, 1, 1], dtype=int)
    low_raw_labels = np.array(["Benign", "Benign", "Benign", "Infilteration", "Infilteration", "Infilteration"], dtype=object)
    low_threshold = _select_low_threshold(
        low_scores,
        low_labels,
        low_raw_labels,
        {"Infilteration"},
        high_threshold=high_threshold,
        target_known_alert_fnr=0.34,
        max_low_threshold_benign_fpr=0.40,
    )
    assert low_threshold == 0.62


def test_split_threshold_selection_allows_low_threshold_below_0_05_when_high_is_lower():
    scores = np.array([0.0002, 0.0008, 0.0030, 0.0041, 0.0044, 0.0048], dtype=float)
    labels = np.array([0, 0, 0, 1, 1, 1], dtype=int)
    raw_labels = np.array(["Benign", "Benign", "Benign", "DoS attacks-Hulk", "DoS attacks-Hulk", "DoS attacks-Hulk"], dtype=object)

    low_threshold = _select_low_threshold(
        scores,
        labels,
        raw_labels,
        {"DoS attacks-Hulk"},
        high_threshold=0.0045,
        target_known_alert_fnr=0.10,
        max_low_threshold_benign_fpr=0.10,
    )

    assert 0.0 <= low_threshold <= 0.0045


def test_evaluate_returns_fpr_and_fnr():
    scores = np.array([0.1, 0.2, 0.9, 0.95], dtype=float)
    labels = np.array([0, 0, 1, 1], dtype=int)
    result = _evaluate(scores, labels, high_threshold=0.8)
    assert result["system_fpr"] == 0.0
    assert result["known_attack_fnr"] == 0.0
    assert result["roc_auc"] is not None


def test_evaluate_operating_metrics_matches_dual_threshold_semantics():
    scores = np.array([0.85, 0.55, 0.20, 0.95, 0.60, 0.10], dtype=float)
    labels = np.array([0, 0, 0, 1, 1, 1], dtype=int)
    engine2_scores = np.array([-np.inf, -np.inf, 0.90, -np.inf, -np.inf, 0.30], dtype=float)

    result = _evaluate_operating_metrics(
        scores,
        labels,
        high_threshold=0.80,
        low_threshold=0.50,
        engine2_scores=engine2_scores,
        engine2_threshold=0.70,
    )

    assert result["engine1_block_fpr"] == 1 / 3
    assert result["engine1_alert_fpr"] == 2 / 3
    assert result["engine1_suspect_rate"] == 1 / 3
    assert result["end_to_end_alert_fpr"] == 1.0
    assert result["engine1_known_attack_block_fnr"] == 2 / 3
    assert result["engine1_known_attack_alert_fnr"] == 1 / 3
    assert result["end_to_end_known_attack_fnr"] == 1 / 3
    assert result["engine2_routed_known_attack_detection_rate"] == 0.0
    assert result["end_to_end_alert_or_suspect_rate"] == 1.0


def test_evaluate_family_split_uses_high_for_block_and_low_for_alert():
    scores = np.array([0.85, 0.55, 0.20, 0.95, 0.60, 0.10], dtype=float)
    labels = np.array([0, 0, 0, 1, 1, 1], dtype=int)
    raw_labels = np.array(["Benign", "Benign", "Benign", "Infilteration", "Infilteration", "Bot"], dtype=object)
    engine2_scores = np.array([-np.inf, -np.inf, 0.90, -np.inf, -np.inf, 0.80], dtype=float)

    result = _evaluate_family_split(
        scores,
        labels,
        raw_labels,
        {"Infilteration"},
        high_threshold=0.80,
        low_threshold=0.50,
        engine2_scores=engine2_scores,
        engine2_threshold=0.70,
    )

    assert result["engine1_block_fpr"] == 1 / 3
    assert result["engine1_alert_fpr"] == 2 / 3
    assert result["end_to_end_alert_fpr"] == 1.0
    assert result["engine1_known_attack_block_fnr"] == 0.5
    assert result["engine1_known_attack_alert_fnr"] == 0.0
    assert result["end_to_end_known_attack_fnr"] == 0.0
    assert result["known_attack_high_confidence_fnr"] == 0.5
    assert result["known_attack_alert_fnr"] == 0.0
    assert result["known_attack_fnr"] == 0.0
    assert result["unknown_attack_detection_rate_at_high_threshold"] == 0.0
    assert result["unknown_attack_alert_detection_rate"] == 1.0
    assert result["end_to_end_alert_or_suspect_rate"] == 1.0


def test_describe_validation_inputs_preserves_split_roles():
    validation = [Path("validation_all.csv")]
    validation_high = [Path("validation_high.csv")]
    validation_low = [Path("validation_low.csv")]

    result = _describe_validation_inputs(validation, validation_high, validation_low)

    assert result["validation_mode"] == "split"
    assert result["calibration_paths"] == ["validation_all.csv"]
    assert result["validation_high_paths"] == ["validation_high.csv"]
    assert result["validation_low_paths"] == ["validation_low.csv"]


def test_build_attack_sample_weight_multipliers_supports_target_family_boost():
    labels = np.array([0, 1, 1, 1], dtype=np.int8)
    raw_labels = np.array(["Benign", "Infilteration", "Bot", "Infilteration"], dtype=object)

    result = _build_attack_sample_weight_multipliers(
        labels,
        raw_labels,
        train_model_module.Counter({"Infilteration": 2, "Bot": 1}),
        balance_attack_families=False,
        attack_weighting_strategy="target_family_boost",
        target_attack_family="Infilteration",
        target_attack_family_weight=3.0,
    )

    assert result.tolist() == [1.0, 3.0, 1.0, 3.0]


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
            "Fwd Pkt Len Max": 140,
            "Fwd Pkt Len Min": 70,
            "Fwd Pkt Len Std": 20,
            "Bwd Pkt Len Mean": 99,
            "Bwd Pkt Len Max": 130,
            "Bwd Pkt Len Min": 60,
            "Bwd Pkt Len Std": 18,
            "Flow IAT Min": 1,
            "Flow IAT Max": 10,
            "Flow IAT Mean": 5,
            "Flow IAT Std": 3,
            "Fwd IAT Mean": 4,
            "Fwd IAT Max": 9,
            "Fwd IAT Min": 1,
            "Fwd IAT Std": 2,
            "Bwd IAT Mean": 6,
            "Bwd IAT Max": 8,
            "Bwd IAT Min": 2,
            "Bwd IAT Std": 1.5,
            "Active Mean": 12,
            "Active Max": 16,
            "Active Min": 8,
            "Active Std": 2,
            "Idle Mean": 20,
            "Idle Max": 28,
            "Idle Min": 12,
            "Idle Std": 4,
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
            "Subflow Fwd Byts": 1000,
            "Subflow Bwd Pkts": 8,
            "Subflow Bwd Byts": 900,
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
            "Fwd Pkt Len Max": 55,
            "Fwd Pkt Len Min": 20,
            "Fwd Pkt Len Std": 7,
            "Bwd Pkt Len Mean": 20,
            "Bwd Pkt Len Max": 25,
            "Bwd Pkt Len Min": 15,
            "Bwd Pkt Len Std": 5,
            "Flow IAT Min": 0,
            "Flow IAT Max": 1,
            "Flow IAT Mean": 0.2,
            "Flow IAT Std": 0.4,
            "Fwd IAT Mean": 0.1,
            "Fwd IAT Max": 0.8,
            "Fwd IAT Min": 0.0,
            "Fwd IAT Std": 0.2,
            "Bwd IAT Mean": 1.5,
            "Bwd IAT Max": 2.0,
            "Bwd IAT Min": 1.0,
            "Bwd IAT Std": 0.4,
            "Active Mean": 2,
            "Active Max": 3,
            "Active Min": 1,
            "Active Std": 0.5,
            "Idle Mean": 0.5,
            "Idle Max": 1,
            "Idle Min": 0,
            "Idle Std": 0.2,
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
            "Subflow Fwd Byts": 8000,
            "Subflow Bwd Pkts": 2,
            "Subflow Bwd Byts": 40,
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
    assert result["training_config"]["baseline_enabled"] is True
    assert result["training_config"]["balance_attack_families"] is False
    assert result["training_config"]["attack_weighting_strategy"] == "none"
    with output.open("rb") as handle:
        bundle = pickle.load(handle)
    assert bundle.engine1_model is not None
    assert bundle.engine2_model is not None
    assert isinstance(bundle.attack_classifier_model, MockAttackClassifier)
    assert bundle.attack_classifier_feature_keys == []
    assert bundle.attack_classifier_label_mapping == ATTACK_CLASSIFIER_LABEL_MAPPING
    assert bundle.attack_classifier_thresholds == ATTACK_CLASSIFIER_THRESHOLDS
    assert result["attack_classifier_enabled"] is True
    assert result["attack_classifier_label_mapping"] == ATTACK_CLASSIFIER_LABEL_MAPPING


def test_tree_training_requires_explicit_validation_data(tmp_path: Path):
    csv_path = tmp_path / "train.csv"
    config = tmp_path / "config.json"
    output = tmp_path / "model.pkl"
    pd.DataFrame(
        [
            {
                "Flow Duration": 1,
                "Tot Fwd Pkts": 1,
                "Tot Bwd Pkts": 1,
                "TotLen Fwd Pkts": 1,
                "TotLen Bwd Pkts": 1,
                "Pkt Len Min": 1,
                "Pkt Len Max": 1,
                "Pkt Len Mean": 1,
                "Pkt Len Std": 1,
                "Pkt Size Avg": 1,
                "Fwd Pkt Len Mean": 1,
                "Fwd Pkt Len Max": 1,
                "Fwd Pkt Len Min": 1,
                "Fwd Pkt Len Std": 1,
                "Bwd Pkt Len Mean": 1,
                "Bwd Pkt Len Max": 1,
                "Bwd Pkt Len Min": 1,
                "Bwd Pkt Len Std": 1,
                "Flow IAT Min": 1,
                "Flow IAT Max": 1,
                "Flow IAT Mean": 1,
                "Flow IAT Std": 1,
                "Fwd IAT Mean": 1,
                "Fwd IAT Max": 1,
                "Fwd IAT Min": 1,
                "Fwd IAT Std": 1,
                "Bwd IAT Mean": 1,
                "Bwd IAT Max": 1,
                "Bwd IAT Min": 1,
                "Bwd IAT Std": 1,
                "Active Mean": 1,
                "Active Max": 1,
                "Active Min": 1,
                "Active Std": 1,
                "Idle Mean": 1,
                "Idle Max": 1,
                "Idle Min": 1,
                "Idle Std": 1,
                "SYN Flag Cnt": 0,
                "FIN Flag Cnt": 0,
                "RST Flag Cnt": 0,
                "PSH Flag Cnt": 0,
                "ACK Flag Cnt": 0,
                "URG Flag Cnt": 0,
                "ECE Flag Cnt": 0,
                "CWE Flag Count": 0,
                "Down/Up Ratio": 1,
                "Flow Byts/s": 1,
                "Flow Pkts/s": 1,
                "Fwd Pkts/s": 1,
                "Bwd Pkts/s": 1,
                "Subflow Fwd Pkts": 1,
                "Subflow Fwd Byts": 1,
                "Subflow Bwd Pkts": 1,
                "Subflow Bwd Byts": 1,
                "Protocol": 6,
                "Dst Port": 443,
                "Init Fwd Win Byts": 1,
                "Init Bwd Win Byts": 1,
                "Label": "Benign",
            }
        ]
    ).to_csv(csv_path, index=False)
    config.write_text(json.dumps({"model_sha256": "old"}), encoding="utf-8")

    args = type(
        "Args",
        (),
        {
            "train_data": [str(csv_path)],
            "validation_data": None,
            "test_data": [str(csv_path)],
            "baseline_data": None,
            "label_column": "Label",
            "output": str(output),
            "config": str(config),
            "algorithm": "extra_trees",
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

    with pytest.raises(ValueError, match="requires validation data"):
        train(args)


def test_resolve_validation_inputs_prefers_split_datasets():
    args = type(
        "Args",
        (),
        {
            "validation_data": None,
            "validation_high_data": ["high.csv"],
            "validation_low_data": ["low.csv"],
        },
    )()

    calibration_paths, validation_high_paths, validation_low_paths = _resolve_validation_inputs(args)
    assert [path.name for path in calibration_paths] == ["high.csv", "low.csv"]
    assert [path.name for path in validation_high_paths] == ["high.csv"]
    assert [path.name for path in validation_low_paths] == ["low.csv"]


def test_train_preserves_distinct_low_threshold(monkeypatch, tmp_path: Path):
    config = tmp_path / "config.json"
    output = tmp_path / "model.pkl"
    config.write_text(json.dumps({"model_sha256": "old"}), encoding="utf-8")

    class FakeModel:
        def predict_proba(self, values):
            values = np.asarray(values, dtype=float)
            positive = np.clip(values[:, 0], 0.0, 1.0)
            return np.column_stack([1.0 - positive, positive])

    monkeypatch.setattr(
        train_model_module,
        "_train_extra_trees_model",
        lambda *args, **kwargs: (
            FakeModel(),
            train_model_module.IdentityScaler(),
            None,
            np.array([2, 2], dtype=np.int64),
            train_model_module.Counter({"Infilteration": 2}),
            np.array([0.92, 0.91, 0.40, 0.30], dtype=np.float64),
            np.array([1, 1, 0, 0], dtype=np.int8),
            np.array(["Infilteration", "Infilteration", "Benign", "Benign"], dtype=object),
        ),
    )
    monkeypatch.setattr(
        train_model_module,
        "_collect_features_scores_labels_and_families",
        lambda *args, **kwargs: (
            np.array([[0.95], [0.60], [0.20], [0.10]], dtype=np.float64),
            np.array([0.95, 0.60, 0.20, 0.10], dtype=np.float64),
            np.array([1, 1, 0, 0], dtype=np.int8),
            np.array(["Infilteration", "Infilteration", "Benign", "Benign"], dtype=object),
        ),
    )
    monkeypatch.setattr(train_model_module, "_select_high_threshold", lambda *args, **kwargs: 0.8)
    monkeypatch.setattr(train_model_module, "_select_low_threshold", lambda *args, **kwargs: 0.35)
    monkeypatch.setattr(
        train_model_module,
        "_collect_calibrated_scores_labels_and_families",
        lambda *args, **kwargs: (
            np.array([0.92, 0.91, 0.40, 0.30], dtype=np.float64),
            np.array([1, 1, 0, 0], dtype=np.int8),
            np.array(["Infilteration", "Infilteration", "Benign", "Benign"], dtype=object),
        ),
    )
    monkeypatch.setattr(train_model_module, "_save_bundle", lambda bundle, output_path: output_path.write_bytes(b"bundle"))
    monkeypatch.setattr(train_model_module, "compute_sha256", lambda path: "sha")
    monkeypatch.setattr(train_model_module, "_write_metadata", lambda output_path, metadata: output_path.with_suffix(".json"))

    args = type(
        "Args",
        (),
        {
            "train_data": ["train.csv"],
            "validation_data": ["validation.csv"],
            "test_data": ["test.csv"],
            "baseline_data": None,
            "label_column": "Label",
            "output": str(output),
            "config": str(config),
            "algorithm": "extra_trees",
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
    assert result["thresholds"]["engine1_high_threshold"] == 0.8
    assert result["thresholds"]["engine1_low_threshold"] == 0.35


def test_train_uses_split_validation_threshold_search(monkeypatch, tmp_path: Path):
    config = tmp_path / "config.json"
    output = tmp_path / "model.pkl"
    config.write_text(json.dumps({"model_sha256": "old"}), encoding="utf-8")

    class FakeModel:
        def predict_proba(self, values):
            values = np.asarray(values, dtype=float)
            positive = np.clip(values[:, 0], 0.0, 1.0)
            return np.column_stack([1.0 - positive, positive])

    def fake_collect(model, scaler, calibrator, paths, label_column, chunksize):
        names = {path.name for path in paths}
        if "high.csv" in names:
            return (
                np.array([0.10, 0.20, 0.30, 0.80, 0.90], dtype=np.float64),
                np.array([0, 0, 0, 1, 1], dtype=np.int8),
                np.array(["Benign", "Benign", "Benign", "Infilteration", "Infilteration"], dtype=object),
            )
        return (
            np.array([0.10, 0.25, 0.35, 0.62, 0.78, 0.86], dtype=np.float64),
            np.array([0, 0, 0, 1, 1, 1], dtype=np.int8),
            np.array(["Benign", "Benign", "Benign", "Infilteration", "Infilteration", "Infilteration"], dtype=object),
        )

    monkeypatch.setattr(
        train_model_module,
        "_train_extra_trees_model",
        lambda *args, **kwargs: (
            FakeModel(),
            train_model_module.IdentityScaler(),
            None,
            np.array([2, 2], dtype=np.int64),
            train_model_module.Counter({"Infilteration": 2}),
            np.array([0.92, 0.91, 0.40, 0.30], dtype=np.float64),
            np.array([1, 1, 0, 0], dtype=np.int8),
            np.array(["Infilteration", "Infilteration", "Benign", "Benign"], dtype=object),
        ),
    )
    monkeypatch.setattr(
        train_model_module,
        "_collect_features_scores_labels_and_families",
        lambda *args, **kwargs: (
            np.array([[0.95], [0.60], [0.20], [0.10]], dtype=np.float64),
            np.array([0.95, 0.60, 0.20, 0.10], dtype=np.float64),
            np.array([1, 1, 0, 0], dtype=np.int8),
            np.array(["Infilteration", "Infilteration", "Benign", "Benign"], dtype=object),
        ),
    )
    monkeypatch.setattr(train_model_module, "_collect_calibrated_scores_labels_and_families", fake_collect)
    monkeypatch.setattr(train_model_module, "_save_bundle", lambda bundle, output_path: output_path.write_bytes(b"bundle"))
    monkeypatch.setattr(train_model_module, "compute_sha256", lambda path: "sha")
    monkeypatch.setattr(train_model_module, "_write_metadata", lambda output_path, metadata: output_path.with_suffix(".json"))

    args = type(
        "Args",
        (),
        {
            "train_data": ["train.csv"],
            "validation_data": None,
            "validation_high_data": ["high.csv"],
            "validation_low_data": ["low.csv"],
            "test_data": ["test.csv"],
            "baseline_data": None,
            "label_column": "Label",
            "output": str(output),
            "config": str(config),
            "algorithm": "extra_trees",
            "chunksize": 2,
            "max_class_rows": 4,
            "max_benign_rows": 4,
            "max_attack_family_rows": 4,
            "alpha": 1e-4,
            "epochs": 2,
            "random_state": 42,
            "target_fpr": 0.05,
            "target_known_alert_fnr": 0.34,
            "max_low_threshold_benign_fpr": 0.40,
            "balance_attack_families": False,
            "max_baseline_rows": 4,
        },
    )()

    result = train(args)
    assert result["thresholds"]["engine1_high_threshold"] == 0.8
    assert result["thresholds"]["engine1_low_threshold"] == 0.62
