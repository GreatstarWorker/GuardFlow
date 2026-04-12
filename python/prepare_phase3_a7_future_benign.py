from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd


def _discover_source_files(paths: list[str]) -> list[Path]:
    files = [Path(path) for path in paths]
    if not files:
        raise ValueError("at least one source CSV is required")
    return files


def _prepare_output_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)


def _filter_benign_file(source: Path, destination: Path, chunksize: int) -> dict[str, Any]:
    rows_in = 0
    rows_out = 0
    wrote_header = False
    label_counts: dict[str, int] = {}

    for chunk in pd.read_csv(source, chunksize=chunksize, low_memory=False):
        frame = chunk.copy()
        frame.columns = [str(column).strip() for column in frame.columns]
        if "Label" not in frame.columns:
            raise ValueError(f"Label column not found in source file: {source}")

        labels = frame["Label"].astype(str).str.strip()
        frame = frame.assign(Label=labels)
        frame = frame[frame["Label"].str.lower() != "label"].copy()
        rows_in += len(frame)

        benign = frame[frame["Label"].str.lower() == "benign"].copy()
        if benign.empty:
            continue

        benign.to_csv(destination, mode="a", header=not wrote_header, index=False)
        wrote_header = True
        rows_out += len(benign)
        label_counts["Benign"] = label_counts.get("Benign", 0) + len(benign)

    if not wrote_header:
        raise ValueError(f"no benign rows extracted from source: {source}")

    return {
        "source_file": str(source),
        "future_benign_file": str(destination),
        "rows_scanned": rows_in,
        "rows_written": rows_out,
        "label_distribution": label_counts,
    }


def run_prepare_phase3_a7_future_benign(args: argparse.Namespace) -> dict[str, Any]:
    source_files = _discover_source_files(args.source_data)
    output_dir = Path(args.output_dir)
    _prepare_output_dir(output_dir)

    files: list[dict[str, Any]] = []
    total_rows = 0
    for source in source_files:
        destination = output_dir / source.name.replace(".csv", "_benign.csv")
        if destination.exists():
            destination.unlink()
        summary = _filter_benign_file(source, destination, args.chunksize)
        files.append(summary)
        total_rows += int(summary["rows_written"])

    manifest = {
        "dataset": "CSE-CIC-IDS2018",
        "strategy": "A7 future benign extracted from OOT test-day raw files where Label == Benign",
        "files": files,
        "total_rows": total_rows,
        "label_distribution": {"Benign": total_rows},
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare A7 future benign files from OOT raw CSV datasets")
    parser.add_argument("--source-data", nargs="+", required=True, help="OOT raw CSV files containing mixed labels")
    parser.add_argument("--output-dir", default="data/tmp_phase3/a7_future_benign", help="Output directory")
    parser.add_argument("--chunksize", type=int, default=200_000, help="Chunk size for CSV streaming")
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    manifest = run_prepare_phase3_a7_future_benign(args)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
