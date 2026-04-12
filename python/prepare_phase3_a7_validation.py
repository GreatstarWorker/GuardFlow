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


def run_prepare_phase3_a7_validation(args: argparse.Namespace) -> dict[str, Any]:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    primary_path = Path(args.primary_validation_split)
    primary_frame = pd.read_csv(primary_path, low_memory=False)
    label_column = args.label_column
    labels = primary_frame[label_column].astype(str).str.strip()
    benign_frame = primary_frame.loc[labels == "Benign"].copy()
    infilteration_frame = primary_frame.loc[labels.str.lower().str.startswith("infil")].copy()
    if benign_frame.empty or infilteration_frame.empty:
        raise ValueError("primary validation split must contain both Benign and Infilteration samples")

    validation_high_parts = [
        _sample_frame(benign_frame, args.max_primary_high_benign_rows, args.random_state),
        _sample_frame(infilteration_frame, args.max_primary_high_infilteration_rows, args.random_state),
    ]

    future_benign_files: list[dict[str, Any]] = []
    for path_str in args.future_benign_data:
        benign_path = Path(path_str)
        benign_only_frame = pd.read_csv(benign_path, low_memory=False)
        sampled = _sample_frame(benign_only_frame, args.max_future_benign_rows_per_file, args.random_state)
        validation_high_parts.append(sampled)
        future_benign_files.append(
            {
                "path": str(benign_path),
                "rows": int(sampled.shape[0]),
                "label_distribution": _label_counts(sampled, label_column),
            }
        )

    validation_high = pd.concat(validation_high_parts, ignore_index=True)
    validation_low = primary_frame.copy()

    high_path = output_dir / "validation_high.csv"
    low_path = output_dir / "validation_low.csv"
    manifest_path = output_dir / "manifest.json"
    validation_high.to_csv(high_path, index=False)
    validation_low.to_csv(low_path, index=False)

    manifest = {
        "strategy": "A7 dual validation split with held-out Infilteration in validation_high",
        "inputs": {
            "primary_validation_split": str(primary_path),
            "future_benign_data": [str(Path(path)) for path in args.future_benign_data],
            "max_primary_high_benign_rows": args.max_primary_high_benign_rows,
            "max_primary_high_infilteration_rows": args.max_primary_high_infilteration_rows,
            "max_future_benign_rows_per_file": args.max_future_benign_rows_per_file,
            "random_state": args.random_state,
        },
        "roles": {
            "validation_high": "Engine1 high-threshold search using future benign plus held-out Infilteration",
            "validation_low": "Engine1 low-threshold and Engine2 routing search using mixed Benign/Infilteration",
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
    parser = argparse.ArgumentParser(description="Prepare A7 validation_high/validation_low datasets for Phase 3.1")
    parser.add_argument(
        "--primary-validation-split",
        required=True,
        help="CSV containing Benign and Infilteration samples for A7 validation construction",
    )
    parser.add_argument(
        "--future-benign-data",
        nargs="+",
        required=True,
        help="Benign-only CSV files used to stabilize Engine1 high-threshold selection",
    )
    parser.add_argument("--output-dir", default="data/tmp_phase3/a7_validation", help="Output directory")
    parser.add_argument("--label-column", default="Label", help="Label column name")
    parser.add_argument("--max-primary-high-benign-rows", type=int, default=100_000)
    parser.add_argument("--max-primary-high-infilteration-rows", type=int, default=30_000)
    parser.add_argument("--max-future-benign-rows-per-file", type=int, default=150_000)
    parser.add_argument("--random-state", type=int, default=42)
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    manifest = run_prepare_phase3_a7_validation(args)
    print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
