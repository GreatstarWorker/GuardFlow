import json
from pathlib import Path
import sys

import pandas as pd

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_phase3_a7_future_benign import run_prepare_phase3_a7_future_benign  # noqa: E402


def test_prepare_phase3_a7_future_benign_extracts_only_benign_rows(tmp_path: Path):
    source_a = tmp_path / "Thursday-01-03-2018.csv"
    source_b = tmp_path / "Friday-02-03-2018.csv"
    output_dir = tmp_path / "a7_future_benign"

    pd.DataFrame(
        [
            {"Label": "Benign", "value": 1},
            {"Label": "Bot", "value": 2},
            {"Label": "Benign", "value": 3},
        ]
    ).to_csv(source_a, index=False)
    pd.DataFrame(
        [
            {"Label": "Infilteration", "value": 4},
            {"Label": "Benign", "value": 5},
        ]
    ).to_csv(source_b, index=False)

    args = type(
        "Args",
        (),
        {
            "source_data": [str(source_a), str(source_b)],
            "output_dir": str(output_dir),
            "chunksize": 2,
        },
    )()

    manifest = run_prepare_phase3_a7_future_benign(args)

    manifest_path = output_dir / "manifest.json"
    first_benign = output_dir / "Thursday-01-03-2018_benign.csv"
    second_benign = output_dir / "Friday-02-03-2018_benign.csv"
    assert manifest_path.exists()
    assert first_benign.exists()
    assert second_benign.exists()

    first = pd.read_csv(first_benign)
    second = pd.read_csv(second_benign)
    assert first["Label"].tolist() == ["Benign", "Benign"]
    assert second["Label"].tolist() == ["Benign"]

    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["total_rows"] == 3
    assert saved["label_distribution"] == {"Benign": 3}
    assert manifest["files"][0]["rows_written"] == 2
