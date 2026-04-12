import json
from pathlib import Path
import pickle
import sys

import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, IsolationForest
from sklearn.preprocessing import StandardScaler

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from infilteration_routed_specialist_baseline import run_routed_specialist_baseline  # noqa: E402
from train_model import FEATURE_KEYS, ModelBundle, _build_feature_frame  # noqa: E402


def _row(label: str, scale: float, dst_port: float) -> dict[str, float | str]:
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
        "Dst Port": dst_port,
        "Init Fwd Win Byts": 1024.0,
        "Init Bwd Win Byts": 2048.0,
        "Label": label,
    }


def _write(path: Path, rows: list[dict[str, float | str]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False)


def _build_bundle(path: Path) -> None:
    train_rows = (
        [_row("Benign", 1.0, 80.0)] * 6
        + [_row("Bot", 1.6, 23.0)] * 4
        + [_row("Infilteration", 2.2, 8080.0)] * 6
    )
    frame = pd.DataFrame(train_rows)
    values = _build_feature_frame(frame, FEATURE_KEYS).to_numpy(dtype=float)
    labels = (frame["Label"] != "Benign").astype(int).to_numpy()
    scaler = StandardScaler().fit(values)
    model = ExtraTreesClassifier(n_estimators=50, random_state=42)
    model.fit(scaler.transform(values), labels)

    baseline = _build_feature_frame(pd.DataFrame([_row("Benign", 1.0, 80.0)] * 8), FEATURE_KEYS).to_numpy(dtype=float)
    engine2_scaler = StandardScaler().fit(baseline)
    engine2 = IsolationForest(n_estimators=25, random_state=42)
    engine2.fit(engine2_scaler.transform(baseline))

    bundle = ModelBundle(
        engine1_model=model,
        scaler=scaler,
        feature_list=list(FEATURE_KEYS),
        thresholds={
            "engine1_high_threshold": 1.1,
            "engine1_low_threshold": 1.05,
            "engine2_anomaly_threshold": 0.4,
        },
        label_mapping={"0": "Benign", "1": "Attack"},
        engine2_model=engine2,
        engine2_scaler=engine2_scaler,
        engine1_calibrator=None,
        active_feature_keys=list(FEATURE_KEYS),
        metadata={},
    )
    with path.open("wb") as handle:
        pickle.dump(bundle, handle)


def test_run_routed_specialist_baseline_reports_linked_metrics(tmp_path: Path):
    bundle_path = tmp_path / "a6_bundle.pkl"
    manifest_path = tmp_path / "manifest.json"
    train_routed = tmp_path / "train_routed.csv"
    validation_low_routed = tmp_path / "validation_low_routed.csv"
    test_routed = tmp_path / "test_routed.csv"
    validation_low_full = tmp_path / "validation_low_full.csv"
    test_full = tmp_path / "test_full.csv"
    output_json = tmp_path / "baseline.json"

    _build_bundle(bundle_path)
    _write(train_routed, [_row("Benign", 1.0, 80.0)] * 12 + [_row("Infilteration", 2.2, 8080.0)] * 12 + [_row("Bot", 1.6, 23.0)] * 4)
    _write(validation_low_routed, [_row("Benign", 1.0, 80.0)] * 6 + [_row("Infilteration", 2.2, 8080.0)] * 6 + [_row("Bot", 1.6, 23.0)] * 4)
    _write(test_routed, [_row("Benign", 1.0, 80.0)] * 8 + [_row("Infilteration", 2.2, 8080.0)] * 8 + [_row("Bot", 1.6, 23.0)] * 8)
    _write(validation_low_full, [_row("Benign", 1.0, 80.0)] * 6 + [_row("Infilteration", 2.2, 8080.0)] * 6 + [_row("Bot", 1.6, 23.0)] * 6)
    _write(test_full, [_row("Benign", 1.0, 80.0)] * 8 + [_row("Infilteration", 2.2, 8080.0)] * 8 + [_row("Bot", 1.6, 23.0)] * 8)

    manifest = {
        "inputs": {
            "engine1_bundle": str(bundle_path),
            "validation_low_data": [str(validation_low_full)],
            "test_data": [str(test_full)],
        },
        "outputs": {
            "train_routed": {"path": str(train_routed)},
            "validation_low_routed": {"path": str(validation_low_routed)},
            "test_routed": {"path": str(test_routed)},
        },
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    args = type(
        "Args",
        (),
        {
            "manifest": str(manifest_path),
            "engine1_bundle": None,
            "label_column": "Label",
            "algorithm": "extra_trees",
            "chunksize": 8,
            "max_benign_rows": 12,
            "max_infilteration_rows": 12,
            "random_state": 42,
            "target_routed_benign_fpr": 0.5,
            "benign_sampling_strategy": "engine1_topk",
            "hard_negative_ratio": 0.8,
            "include_spillover_attack_negatives": True,
            "max_spillover_negative_rows": 4,
            "infilteration_oversample_factor": 1.5,
            "attack_weighting_strategy": "target_family_boost",
            "target_attack_family_weight": 1.5,
            "output_json": str(output_json),
        },
    )()

    report = run_routed_specialist_baseline(args)

    assert "validation_routed" in report
    assert "test_routed" in report
    assert "test_full_linked" in report
    assert "known_attack_fnr_improvement" in report["test_full_linked"]
    assert output_json.exists()

    saved = json.loads(output_json.read_text(encoding="utf-8"))
    assert saved["summary"]["engine1_thresholds"]["engine1_low_threshold"] == 1.05
    assert saved["summary"]["train_infilteration_rows"] == 18
    assert saved["summary"]["benign_sampling_strategy"] == "engine1_topk"
    assert saved["summary"]["include_spillover_attack_negatives"] is True
    assert saved["summary"]["max_spillover_negative_rows"] == 4
    assert saved["summary"]["family_counts"]["Bot"] == 4
    assert saved["summary"]["infilteration_oversample_factor"] == 1.5
    assert saved["summary"]["attack_weighting_strategy"] == "target_family_boost"
    assert saved["summary"]["target_attack_family_weight"] == 1.5
    assert saved["summary"]["train_infilteration_rows"] == 18
