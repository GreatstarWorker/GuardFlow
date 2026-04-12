import json
from pathlib import Path
import sys

import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from infilteration_submodel_experiment import run_experiment  # noqa: E402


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


def _write(path: Path, rows: list[dict[str, float | str]]) -> None:
    pd.DataFrame(rows).to_csv(path, index=False)


def test_run_experiment_reports_infilteration_and_bot_rates(tmp_path: Path):
    train_csv = tmp_path / "train.csv"
    validation_high_csv = tmp_path / "validation_high.csv"
    validation_low_csv = tmp_path / "validation_low.csv"
    test_csv = tmp_path / "test.csv"
    output_json = tmp_path / "report.json"

    _write(train_csv, [_row("Benign", 1.0)] * 12 + [_row("Infilteration", 2.2)] * 12 + [_row("Bot", 1.8)] * 3)
    _write(validation_high_csv, [_row("Benign", 1.0)] * 6 + [_row("Infilteration", 2.2)] * 4)
    _write(validation_low_csv, [_row("Benign", 1.0)] * 6 + [_row("Infilteration", 2.2)] * 6)
    _write(test_csv, [_row("Benign", 1.0)] * 6 + [_row("Infilteration", 2.2)] * 6 + [_row("Bot", 1.8)] * 6)

    args = type(
        "Args",
        (),
        {
            "train_data": [str(train_csv)],
            "validation_high_data": [str(validation_high_csv)],
            "validation_low_data": [str(validation_low_csv)],
            "test_data": [str(test_csv)],
            "label_column": "Label",
            "algorithm": "extra_trees",
            "chunksize": 8,
            "max_benign_rows": 12,
            "max_infilteration_rows": 12,
            "random_state": 42,
            "target_fpr": 0.05,
            "target_known_alert_fnr": 0.4,
            "max_low_threshold_benign_fpr": 0.5,
            "output_json": str(output_json),
        },
    )()

    report = run_experiment(args)

    assert report["summary"]["train_benign_rows"] == 12
    assert report["summary"]["train_infilteration_rows"] == 12
    assert "bot_alert_rate" in report["test_full"]
    assert report["test_full"]["infilteration_alert_fnr"] is not None
    assert output_json.exists()
    saved = json.loads(output_json.read_text(encoding="utf-8"))
    assert "validation_high" in saved
