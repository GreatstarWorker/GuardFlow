from pathlib import Path
import json
import sys

import pandas as pd


PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from prepare_strong_features_dataset import (  # noqa: E402
    OUTPUT_COLUMNS,
    append_benign_rows,
    append_strong_attack_rows,
    build_benign_only_dataset,
    build_strong_attacks_dataset,
    discover_raw_files,
)


def test_discover_raw_files_only_csv(tmp_path: Path):
    (tmp_path / "b.csv").write_text("Label\nBenign\n", encoding="utf-8")
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")

    files = discover_raw_files(tmp_path)

    assert [path.name for path in files] == ["b.csv"]


def test_append_benign_rows_filters_non_benign(tmp_path: Path):
    source = tmp_path / "source.csv"
    output = tmp_path / "benign_only.csv"
    pd.DataFrame(
        [
            {"Flow": 1, "Label": "Benign"},
            {"Flow": 2, "Label": "DDoS"},
            {"Flow": 3, "Label": "Label"},
            {"Flow": 4, "Label": "Benign"},
        ]
    ).to_csv(source, index=False)

    summary = append_benign_rows(source, output, chunksize=2)
    result = pd.read_csv(output)

    assert result["Label"].tolist() == ["Benign", "Benign"]
    assert summary["rows_scanned"] == 3
    assert summary["rows_written"] == 2


def test_build_benign_only_dataset_combines_multiple_sources(tmp_path: Path):
    source_a = tmp_path / "a.csv"
    source_b = tmp_path / "b.csv"
    output = tmp_path / "benign_only.csv"

    pd.DataFrame(
        [
            {"Dst Port": 1, "Label": "Benign"},
            {"Dst Port": 2, "Label": "Bot"},
        ]
    ).to_csv(source_a, index=False)
    pd.DataFrame(
        [
            {"Dst Port": 3, "Label": "Benign"},
            {"Dst Port": 4, "Label": "Benign"},
        ]
    ).to_csv(source_b, index=False)

    manifest = build_benign_only_dataset([source_a, source_b], output, chunksize=10)
    result = pd.read_csv(output)

    assert result["Dst Port"].tolist() == [1, 3, 4]
    assert result.columns.tolist() == OUTPUT_COLUMNS
    assert manifest["output_file"] == "benign_only.csv"
    assert manifest["total_rows"] == 3
    assert manifest["label_distribution"] == {"Benign": 3}
    assert [item["source_file"] for item in manifest["files"]] == ["a.csv", "b.csv"]


def test_manifest_payload_is_json_serializable(tmp_path: Path):
    source = tmp_path / "source.csv"
    output = tmp_path / "benign_only.csv"
    pd.DataFrame([{"Flow": 1, "Label": "Benign"}]).to_csv(source, index=False)

    manifest = build_benign_only_dataset([source], output, chunksize=10)

    saved = json.loads(json.dumps(manifest, ensure_ascii=False))
    assert saved["total_rows"] == 1


def test_append_benign_rows_aligns_output_schema(tmp_path: Path):
    source = tmp_path / "source.csv"
    output = tmp_path / "benign_only.csv"
    pd.DataFrame(
        [
            {"Label": "Benign", "Dst Port": 80, "Protocol": 6, "Unexpected": "x"},
        ]
    ).to_csv(source, index=False)

    append_benign_rows(source, output, chunksize=10)
    result = pd.read_csv(output)

    assert result.columns.tolist() == OUTPUT_COLUMNS
    assert result.loc[0, "Label"] == "Benign"
    assert result.loc[0, "Dst Port"] == 80


def test_append_strong_attack_rows_keeps_only_supported_attack_families(tmp_path: Path):
    source = tmp_path / "source.csv"
    output = tmp_path / "strong_attacks.csv"
    pd.DataFrame(
        [
            {"Flow": 1, "Label": "Benign"},
            {"Flow": 2, "Label": "DDoS attacks-LOIC-HTTP"},
            {"Flow": 3, "Label": "FTP-BruteForce"},
            {"Flow": 4, "Label": "Infilteration"},
            {"Flow": 5, "Label": "Bot"},
        ]
    ).to_csv(source, index=False)

    summary = append_strong_attack_rows(source, output, chunksize=10)
    result = pd.read_csv(output)

    assert result["Label"].tolist() == ["DDoS attacks-LOIC-HTTP", "FTP-BruteForce"]
    assert summary["rows_scanned"] == 5
    assert summary["rows_written"] == 2
    assert summary["matched_label_distribution"] == {
        "DDoS attacks-LOIC-HTTP": 1,
        "FTP-BruteForce": 1,
    }
    assert summary["excluded_label_distribution"] == {"Infilteration": 1}


def test_build_strong_attacks_dataset_combines_matching_rows(tmp_path: Path):
    source_a = tmp_path / "a.csv"
    source_b = tmp_path / "b.csv"
    output = tmp_path / "strong_attacks.csv"

    pd.DataFrame(
        [
            {"Dst Port": 1, "Label": "DoS attacks-Hulk"},
            {"Dst Port": 2, "Label": "Brute Force -Web"},
        ]
    ).to_csv(source_a, index=False)
    pd.DataFrame(
        [
            {"Dst Port": 3, "Label": "SSH-Bruteforce"},
            {"Dst Port": 4, "Label": "Infilteration"},
        ]
    ).to_csv(source_b, index=False)

    manifest = build_strong_attacks_dataset([source_a, source_b], output, chunksize=10)
    result = pd.read_csv(output)

    assert result["Dst Port"].tolist() == [1, 3]
    assert result.columns.tolist() == OUTPUT_COLUMNS
    assert manifest["output_file"] == "strong_attacks.csv"
    assert manifest["total_rows"] == 2
    assert manifest["label_distribution"] == {
        "DoS attacks-Hulk": 1,
        "SSH-Bruteforce": 1,
    }
    assert manifest["excluded_label_distribution"] == {"Infilteration": 1}
