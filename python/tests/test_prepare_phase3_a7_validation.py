import json
from pathlib import Path
import sys

import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_phase3_a7_validation import run_prepare_phase3_a7_validation  # noqa: E402


def test_prepare_phase3_a7_validation_builds_manifest_with_held_out_infilteration(tmp_path: Path):
    primary_path = tmp_path / "Wednesday-28-02-2018_validation_split.csv"
    future_benign_path = tmp_path / "Friday-23-02-2018_TrafficForML_CICFlowMeter_benign.csv"
    output_dir = tmp_path / "a7_validation"

    pd.DataFrame(
        [
            {"Label": "Benign", "value": 1},
            {"Label": "Benign", "value": 2},
            {"Label": "Infilteration", "value": 3},
            {"Label": "Infilteration", "value": 4},
        ]
    ).to_csv(primary_path, index=False)
    pd.DataFrame(
        [
            {"Label": "Benign", "value": 10},
            {"Label": "Benign", "value": 11},
            {"Label": "Benign", "value": 12},
        ]
    ).to_csv(future_benign_path, index=False)

    args = type(
        "Args",
        (),
        {
            "primary_validation_split": str(primary_path),
            "future_benign_data": [str(future_benign_path)],
            "output_dir": str(output_dir),
            "label_column": "Label",
            "max_primary_high_benign_rows": 1,
            "max_primary_high_infilteration_rows": 1,
            "max_future_benign_rows_per_file": 2,
            "random_state": 42,
        },
    )()

    manifest = run_prepare_phase3_a7_validation(args)

    high_path = output_dir / "validation_high.csv"
    low_path = output_dir / "validation_low.csv"
    manifest_path = output_dir / "manifest.json"
    assert high_path.exists()
    assert low_path.exists()
    assert manifest_path.exists()

    high = pd.read_csv(high_path)
    low = pd.read_csv(low_path)
    assert high.shape[0] == 4
    assert high["Label"].astype(str).str.strip().tolist().count("Benign") == 3
    assert high["Label"].astype(str).str.strip().tolist().count("Infilteration") == 1
    assert low.shape[0] == 4
    assert low["Label"].astype(str).str.strip().tolist().count("Infilteration") == 2

    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["roles"]["validation_high"].startswith("Engine1 high-threshold")
    assert saved["outputs"]["validation_high"]["label_distribution"]["Infilteration"] == 1
    assert saved["outputs"]["validation_low"]["label_distribution"]["Infilteration"] == 2
    assert manifest["outputs"]["validation_high"]["rows"] == 4
