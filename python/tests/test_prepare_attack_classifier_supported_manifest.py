import json
from pathlib import Path
import pickle
import sys

import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.preprocessing import StandardScaler

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_attack_classifier_supported_manifest import (  # noqa: E402
    SUPPORTED_ATTACK_TYPE_MAPPING,
    run_prepare_attack_classifier_supported_manifest,
)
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
    rows = (
        [_row("Benign", 1.0, 80.0)] * 8
        + [_row("FTP-BruteForce", 3.0, 21.0)] * 8
        + [_row("DoS attacks-Slowloris", 2.5, 80.0)] * 4
    )
    frame = pd.DataFrame(rows)
    values = _build_feature_frame(frame, FEATURE_KEYS).to_numpy(dtype=float)
    labels = (frame["Label"] != "Benign").astype(int).to_numpy()
    scaler = StandardScaler().fit(values)
    model = ExtraTreesClassifier(n_estimators=30, random_state=42)
    model.fit(scaler.transform(values), labels)
    bundle = ModelBundle(
        engine1_model=model,
        scaler=scaler,
        feature_list=list(FEATURE_KEYS),
        thresholds={"engine1_high_threshold": 0.6, "engine1_low_threshold": 0.4, "engine2_anomaly_threshold": 0.2},
        label_mapping={"0": "Benign", "1": "Attack"},
        active_feature_keys=list(FEATURE_KEYS),
        metadata={},
    )
    with path.open("wb") as handle:
        pickle.dump(bundle, handle)


def test_prepare_attack_classifier_supported_manifest_writes_expected_outputs(tmp_path: Path):
    bundle_path = tmp_path / "engine1.pkl"
    train_csv = tmp_path / "train.csv"
    validation_csv = tmp_path / "validation.csv"
    test_csv = tmp_path / "test.csv"
    output_dir = tmp_path / "manifest_dir"

    _build_bundle(bundle_path)
    _write(
        train_csv,
        [
            _row("Benign", 1.0, 80.0),
            _row("FTP-BruteForce", 3.0, 21.0),
            _row("DoS attacks-Slowloris", 2.5, 80.0),
        ],
    )
    _write(validation_csv, [_row("FTP-BruteForce", 3.0, 21.0), _row("SSH-Bruteforce", 3.1, 22.0)])
    _write(test_csv, [_row("FTP-BruteForce", 3.0, 21.0), _row("DoS attacks-Hulk", 3.2, 80.0)])

    args = type(
        "Args",
        (),
        {
            "engine1_bundle": str(bundle_path),
            "train_data": [str(train_csv)],
            "validation_data": [str(validation_csv)],
            "test_data": [str(test_csv)],
            "output_dir": str(output_dir),
            "label_column": "Label",
            "chunksize": 8,
        },
    )()

    manifest = run_prepare_attack_classifier_supported_manifest(args)

    supported_train = pd.read_csv(output_dir / "supported_train.csv")
    assert "engine1_score" in supported_train.columns
    assert "attack_type" in supported_train.columns
    assert supported_train.shape[0] == 1
    assert supported_train.iloc[0]["attack_type"] == SUPPORTED_ATTACK_TYPE_MAPPING["FTP-BruteForce"]

    saved = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert saved["outputs"]["supported_train"]["rows"] == 1
    assert saved["outputs"]["supported_validation"]["attack_type_distribution"]["ssh_bruteforce"] == 1
    assert saved["engine1_thresholds"]["engine1_high_threshold"] == 0.6
    assert manifest["supported_attack_type_mapping"]["DoS attacks-Hulk"] == "dos_hulk"
