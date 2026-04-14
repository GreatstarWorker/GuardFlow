from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd


def _sample_frame(frame: pd.DataFrame, max_rows: int | None, random_state: int) -> pd.DataFrame:
    if max_rows is None or frame.shape[0] <= max_rows:
        return frame
    return frame.sample(n=max_rows, random_state=random_state)


def _label_counts(frame: pd.DataFrame, label_column: str) -> dict[str, int]:
    return {
        str(label): int(count)
        for label, count in frame[label_column].astype(str).str.strip().value_counts().sort_index().items()
    }


def run_prepare_phase3_a6_validation(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    wednesday_path = Path(args.wednesday_validation_split)
    wednesday_frame = pd.read_csv(wednesday_path, low_memory=False)
    label_column = args.label_column
    labels = wednesday_frame[label_column].astype(str).str.strip()
    wednesday_benign = wednesday_frame.loc[labels == "Benign"].copy()
    wednesday_infilteration = wednesday_frame.loc[labels.str.lower().str.startswith("infil")].copy()
    if wednesday_benign.empty or wednesday_infilteration.empty:
        raise ValueError("Wednesday validation split must contain both Benign and Infilteration samples")

    high_parts = [
        _sample_frame(wednesday_benign, args.max_wednesday_high_benign_rows, args.random_state),
    ]
    future_benign_files: list[dict[str, Any]] = []
    for path_str in args.future_benign_data:
        benign_path = Path(path_str)
        benign_frame = pd.read_csv(benign_path, low_memory=False)
        sampled = _sample_frame(benign_frame, args.max_future_benign_rows_per_file, args.random_state)
        high_parts.append(sampled)
        future_benign_files.append(
            {
                "path": str(benign_path),
                "rows": int(sampled.shape[0]),
                "label_distribution": _label_counts(sampled, label_column),
            }
        )

    validation_high = pd.concat(high_parts, ignore_index=True)
    validation_low = wednesday_frame.copy()

    high_path = output_dir / "validation_high.csv"
    low_path = output_dir / "validation_low.csv"
    manifest_path = output_dir / "manifest.json"
    validation_high.to_csv(high_path, index=False)
    validation_low.to_csv(low_path, index=False)

    manifest = {
        "strategy": "A6 dual validation split",
        "inputs": {
            "wednesday_validation_split": str(wednesday_path),
            "future_benign_data": [str(Path(path)) for path in args.future_benign_data],
            "max_wednesday_high_benign_rows": args.max_wednesday_high_benign_rows,
            "max_future_benign_rows_per_file": args.max_future_benign_rows_per_file,
            "random_state": args.random_state,
        },
        "outputs": {
            "validation_high": {
                "path": str(high_path),
                "rows": int(validation_high.shape[0]),
                "label_distribution": _label_counts(validation_high, label_column),
            },
            "validation_low": {
                "path": str(low_path),
                "rows": int(validation_low.shape[0]),
                "label_distribution": _label_counts(validation_low, label_column),
            },
        },
        "future_benign_files": future_benign_files,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare A6 validation_high/validation_low datasets for Phase 3.1")
    parser.add_argument(
        "--wednesday-validation-split",
        required=True,
        help="Existing Wednesday-28-02-2018 validation split CSV containing Benign and Infilteration",
    )
    parser.add_argument(
        "--future-benign-data",
        nargs="+",
        required=True,
        help="Benign-only CSV files used to stabilize engine1 high-threshold selection",
    )
    parser.add_argument("--output-dir", default="data/tmp_phase3/a6_validation", help="Output directory")
    parser.add_argument("--label-column", default="Label", help="Label column name")
    parser.add_argument("--max-wednesday-high-benign-rows", type=int, default=100_000)
    parser.add_argument("--max-future-benign-rows-per-file", type=int, default=150_000)
    parser.add_argument("--random-state", type=int, default=42)
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    manifest = run_prepare_phase3_a6_validation(args)
    print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
