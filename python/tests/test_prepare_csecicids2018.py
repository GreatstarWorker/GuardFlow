from pathlib import Path
import sys

import pandas as pd


PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_csecicids2018 import (  # noqa: E402
    build_manifest,
    discover_source_files,
    extract_file_date,
    load_split_frame,
    normalize_columns,
    prepare_split_dir,
    select_split_days,
    to_binary_label,
    write_symlinks,
)


def test_normalize_columns_trims_spaces():
    frame = pd.DataFrame({" Label ": ["Benign"], " Flow Duration ": [1]})
    normalized = normalize_columns(frame)
    assert list(normalized.columns) == ["Label", "Flow Duration"]


def test_to_binary_label_maps_benign_and_attack():
    assert to_binary_label("Benign") == "Benign"
    assert to_binary_label("DDoS attack-HOIC") == "Attack"


def test_discover_source_files_only_returns_official_pattern(tmp_path: Path):
    nested = tmp_path / "Processed Traffic Data for ML Algorithms"
    nested.mkdir()
    (nested / "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv").write_text("Label\nBenign\n", encoding="utf-8")
    (nested / "Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv").write_text("Label\nBenign\n", encoding="utf-8")
    (tmp_path / "ignored.csv").write_text("Label\nBenign\n", encoding="utf-8")
    files = discover_source_files(tmp_path)
    assert [path.name for path in files] == [
        "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv",
        "Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv",
    ]


def test_extract_file_date_uses_day_month_year():
    value = extract_file_date(Path("Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv"))
    assert value == (2018, 3, 1)


def test_select_split_days_uses_latest_days_for_test(tmp_path: Path):
    files = [
        tmp_path / "Wednesday-14-02-2018_TrafficForML_CICFlowMeter.csv",
        tmp_path / "Thursday-15-02-2018_TrafficForML_CICFlowMeter.csv",
        tmp_path / "Friday-16-02-2018_TrafficForML_CICFlowMeter.csv",
    ]
    train_files, test_files = select_split_days(files, test_days=1)
    assert [path.name for path in train_files] == [
        "Wednesday-14-02-2018_TrafficForML_CICFlowMeter.csv",
        "Thursday-15-02-2018_TrafficForML_CICFlowMeter.csv",
    ]
    assert [path.name for path in test_files] == ["Friday-16-02-2018_TrafficForML_CICFlowMeter.csv"]


def test_load_split_frame_adds_dataset_day_and_binary_label(tmp_path: Path):
    source = tmp_path / "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv"
    pd.DataFrame(
        [
            {"Label": "Benign", "Dst Port": 80},
            {"Label": "DDoS attack-HOIC", "Dst Port": 443},
        ]
    ).to_csv(source, index=False)

    frame = load_split_frame([source])
    assert frame["dataset_day"].tolist() == ["Wednesday-21-02-2018", "Wednesday-21-02-2018"]
    assert frame["binary_label"].tolist() == ["Benign", "Attack"]
    assert frame["source_file"].tolist() == [source.name, source.name]


def test_build_manifest_summarizes_labels(tmp_path: Path):
    first = tmp_path / "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv"
    second = tmp_path / "Thursday-22-02-2018_TrafficForML_CICFlowMeter.csv"
    train = pd.DataFrame(
        [
            {"Label": "Benign", "binary_label": "Benign", "dataset_day": "Wednesday-21-02-2018"},
            {"Label": "DDoS attack-HOIC", "binary_label": "Attack", "dataset_day": "Wednesday-21-02-2018"},
        ]
    )
    test = pd.DataFrame(
        [{"Label": "Benign", "binary_label": "Benign", "dataset_day": "Thursday-22-02-2018"}]
    )

    manifest = build_manifest(train, test, [first], [second])
    assert manifest["dataset"] == "CSE-CIC-IDS2018"
    assert manifest["train"]["rows"] == 2
    assert manifest["train"]["binary_distribution"] == {"Attack": 1, "Benign": 1}
    assert manifest["test"]["source_files"] == ["Thursday-22-02-2018_TrafficForML_CICFlowMeter.csv"]


def test_write_symlinks_replaces_previous_files(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    target = tmp_path / "target"
    target.mkdir()
    first = source / "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv"
    second = source / "Thursday-22-02-2018_TrafficForML_CICFlowMeter.csv"
    first.write_text("Label\nBenign\n", encoding="utf-8")
    second.write_text("Label\nBenign\n", encoding="utf-8")
    stale = target / "stale.txt"
    stale.write_text("old", encoding="utf-8")

    prepare_split_dir(target)
    write_symlinks(target, [first, second])

    links = sorted(target.iterdir())
    assert [path.name for path in links] == [
        "Thursday-22-02-2018_TrafficForML_CICFlowMeter.csv",
        "Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv",
    ]
    assert all(path.is_symlink() for path in links)
