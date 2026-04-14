from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from typing import Iterable

import pandas as pd

BENIGN_LABELS = {"benign"}


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized.columns = [str(column).strip() for column in normalized.columns]
    return normalized


def normalize_label(label: object) -> str:
    if label is None:
        raise ValueError("label is required")
    value = str(label).strip()
    if not value:
        raise ValueError("label is required")
    return value


def to_binary_label(label: str) -> str:
    return "Benign" if label.strip().lower() in BENIGN_LABELS else "Attack"


def is_valid_label(label: str) -> bool:
    return label.strip().lower() != "label"


def discover_source_files(raw_root: Path) -> list[Path]:
    files = sorted(raw_root.rglob("*TrafficForML_CICFlowMeter.csv"), key=extract_file_date)
    if not files:
        raise FileNotFoundError(f"no CSE-CIC-IDS2018 CSV files found under: {raw_root}")
    return files


def extract_file_date(path: Path) -> tuple[int, int, int]:
    match = re.search(r"(\d{2})-(\d{2})-(\d{4})", path.name)
    if not match:
        raise ValueError(f"unable to parse date from filename: {path.name}")
    day, month, year = match.groups()
    return int(year), int(month), int(day)


def select_split_days(files: list[Path], test_days: int) -> tuple[list[Path], list[Path]]:
    if test_days <= 0 or test_days >= len(files):
        raise ValueError("test_days must be greater than 0 and smaller than the number of source files")
    train_files = files[:-test_days]
    test_files = files[-test_days:]
    return train_files, test_files


def load_split_frame(paths: Iterable[Path]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in paths:
        frame = normalize_columns(pd.read_csv(path, usecols=["Label"], low_memory=False))
        if "Label" not in frame.columns:
            raise ValueError(f"Label column not found in source file: {path}")
        prepared = frame.copy()
        prepared["Label"] = prepared["Label"].apply(normalize_label)
        prepared = prepared[prepared["Label"].apply(is_valid_label)].copy()
        prepared["binary_label"] = prepared["Label"].apply(to_binary_label)
        prepared["dataset_day"] = path.stem.replace("_TrafficForML_CICFlowMeter", "")
        prepared["source_file"] = path.name
        frames.append(prepared)
    return pd.concat(frames, ignore_index=True)


def build_manifest(train_frame: pd.DataFrame, test_frame: pd.DataFrame, train_files: list[Path], test_files: list[Path]) -> dict:
    def summarize(frame: pd.DataFrame, files: list[Path]) -> dict:
        return {
            "rows": int(len(frame)),
            "source_files": [path.name for path in files],
            "days": sorted(frame["dataset_day"].dropna().astype(str).unique().tolist()),
            "label_distribution": {str(key): int(value) for key, value in frame["Label"].value_counts().sort_index().items()},
            "binary_distribution": {
                str(key): int(value) for key, value in frame["binary_label"].value_counts().sort_index().items()
            },
        }

    return {
        "dataset": "CSE-CIC-IDS2018",
        "split_strategy": "out_of_time_by_day_file",
        "train": summarize(train_frame, train_files),
        "test": summarize(test_frame, test_files),
    }


def prepare_split_dir(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for entry in target_dir.iterdir():
        if entry.is_symlink() or entry.is_file():
            entry.unlink()


def write_symlinks(target_dir: Path, files: list[Path]) -> None:
    prepare_split_dir(target_dir)
    for path in files:
        link_path = target_dir / path.name
        link_path.symlink_to(path.resolve())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare supervised train/test splits from official CSE-CIC-IDS2018 CSV files")
    parser.add_argument(
        "--raw-root",
        default="data/cic-ids2018/raw",
        help="Directory containing official *TrafficForML_CICFlowMeter.csv files",
    )
    parser.add_argument("--output-root", default="data", help="Output root directory")
    parser.add_argument("--test-days", type=int, default=2, help="Number of latest day files reserved for the OOT test split")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    raw_root = Path(args.raw_root)
    output_root = Path(args.output_root)

    files = discover_source_files(raw_root)
    train_files, test_files = select_split_days(files, args.test_days)
    train_frame = load_split_frame(train_files)
    test_frame = load_split_frame(test_files)

    train_dir = output_root / "train"
    test_dir = output_root / "test"
    write_symlinks(train_dir, train_files)
    write_symlinks(test_dir, test_files)

    train_manifest_path = train_dir / "manifest.json"
    test_manifest_path = test_dir / "manifest.json"
    manifest_path = output_root / "cic-ids2018_manifest.json"
    manifest = build_manifest(train_frame, test_frame, train_files, test_files)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    train_manifest_path.write_text(json.dumps(manifest["train"], ensure_ascii=False, indent=2), encoding="utf-8")
    test_manifest_path.write_text(json.dumps(manifest["test"], ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
