import json
from pathlib import Path
import sys

import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from feature_diagnostic import (  # noqa: E402
    DIAGNOSTIC_FEATURE_KEYS,
    _load_diagnostic_frame,
    run_diagnostic,
)


def _row(label: str, scale: float, burst: float, idle: float) -> dict[str, float | str]:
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
        "Fwd IAT Mean": 4.0 * burst,
        "Fwd IAT Max": 8.0 * burst,
        "Fwd IAT Min": 1.0 * burst,
        "Fwd IAT Std": 1.0 * burst,
        "Bwd IAT Mean": 6.0 * burst,
        "Bwd IAT Max": 9.0 * burst,
        "Bwd IAT Min": 2.0 * burst,
        "Bwd IAT Std": 1.2 * burst,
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
        "Subflow Fwd Byts": 900.0 * burst,
        "Subflow Bwd Pkts": 8.0 * scale,
        "Subflow Bwd Byts": 800.0 * burst,
        "Protocol": 6.0,
        "Dst Port": 443.0,
        "Init Fwd Win Byts": 1024.0,
        "Init Bwd Win Byts": 2048.0,
        "Active Mean": 10.0 * burst,
        "Active Std": 1.5 * burst,
        "Active Max": 12.0 * burst,
        "Active Min": 8.0 * burst,
        "Idle Mean": 20.0 * idle,
        "Idle Std": 2.0 * idle,
        "Idle Max": 24.0 * idle,
        "Idle Min": 16.0 * idle,
        "Label": label,
    }


def test_load_diagnostic_frame_filters_benign_and_infilteration(tmp_path: Path):
    csv_path = tmp_path / "diagnostic.csv"
    pd.DataFrame(
        [
            _row("Benign", 1.0, 1.0, 1.0),
            _row("Infilteration", 1.2, 2.5, 2.0),
            _row("DoS attacks-Hulk", 3.0, 3.0, 3.0),
        ]
    ).to_csv(csv_path, index=False)

    frame = _load_diagnostic_frame([csv_path], "Label", chunksize=2)

    assert sorted(frame["diagnostic_label"].unique().tolist()) == ["Benign", "Infilteration"]
    assert set(DIAGNOSTIC_FEATURE_KEYS).issubset(frame.columns)


def test_run_diagnostic_reports_gate_result(tmp_path: Path):
    csv_path = tmp_path / "diagnostic.csv"
    output_path = tmp_path / "report.json"
    rows = []
    for _ in range(30):
        rows.append(_row("Benign", 1.0, 1.0, 1.0))
        rows.append(_row("Infilteration", 1.2, 3.0, 2.5))
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    args = type(
        "Args",
        (),
        {
            "input_data": [str(csv_path)],
            "label_column": "Label",
            "chunksize": 32,
            "random_state": 42,
            "auc_threshold": 0.55,
            "fnr_threshold": 0.80,
            "output_json": str(output_path),
        },
    )()

    report = run_diagnostic(args)

    assert report["summary"]["rows"] == 60
    assert report["summary"]["gate_passed"] is True
    assert report["summary"]["best_feature_auc"] > 0.55
    assert report["diagnostic_model"]["fnr"] < 0.80
    assert output_path.exists()
    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["summary"]["gate_passed"] is True
    assert saved["single_feature_auc"][0]["feature"] in DIAGNOSTIC_FEATURE_KEYS
