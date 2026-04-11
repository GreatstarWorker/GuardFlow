from pathlib import Path
import json
import sys

import pandas as pd


PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_csecicids2018_baseline import (  # noqa: E402
    discover_train_files,
    filter_benign_file,
)


def test_discover_train_files_only_csv(tmp_path: Path):
    (tmp_path / "a.csv").write_text("Label\nBenign\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("x", encoding="utf-8")
    files = discover_train_files(tmp_path)
    assert [path.name for path in files] == ["a.csv"]


def test_filter_benign_file_keeps_only_benign(tmp_path: Path):
    source = tmp_path / "source.csv"
    output = tmp_path / "baseline.csv"
    pd.DataFrame(
        [
            {"Feature": 1, "Label": "Benign"},
            {"Feature": 2, "Label": "Attack"},
            {"Feature": 3, "Label": "Label"},
            {"Feature": 4, "Label": "Benign"},
        ]
    ).to_csv(source, index=False)

    summary = filter_benign_file(source, output, chunksize=2)
    result = pd.read_csv(output)

    assert result["Label"].tolist() == ["Benign", "Benign"]
    assert summary["rows_scanned"] == 3
    assert summary["rows_written"] == 2
    assert summary["label_distribution"] == {"Benign": 2}
