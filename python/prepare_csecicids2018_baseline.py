from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare benign-only baseline data from CSE-CIC-IDS2018 train split")
    parser.add_argument("--train-dir", default="data/train", help="Directory containing train split CSV symlinks/files")
    parser.add_argument("--output-dir", default="data/baseline", help="Directory for benign-only baseline files")
    parser.add_argument("--chunksize", type=int, default=200_000, help="Chunk size for CSV streaming")
    return parser


def discover_train_files(train_dir: Path) -> list[Path]:
    files = sorted(path for path in train_dir.iterdir() if path.is_file() and path.name.endswith(".csv"))
    if not files:
        raise FileNotFoundError(f"no train CSV files found under: {train_dir}")
    return files


def prepare_output_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for path in output_dir.iterdir():
        if path.is_file() or path.is_symlink():
            path.unlink()


def filter_benign_file(source: Path, destination: Path, chunksize: int) -> dict:
    rows_in = 0
    rows_out = 0
    wrote_header = False
    label_counts: dict[str, int] = {}

    for chunk in pd.read_csv(source, chunksize=chunksize, low_memory=False):
        frame = chunk.copy()
        frame.columns = [str(column).strip() for column in frame.columns]
        if "Label" not in frame.columns:
            raise ValueError(f"Label column not found in train source: {source}")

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
        "source_file": source.name,
        "baseline_file": destination.name,
        "rows_scanned": rows_in,
        "rows_written": rows_out,
        "label_distribution": label_counts,
    }


def main() -> None:
    args = build_parser().parse_args()
    train_dir = Path(args.train_dir)
    output_dir = Path(args.output_dir)

    files = discover_train_files(train_dir)
    prepare_output_dir(output_dir)

    summaries = []
    total_rows = 0
    for source in files:
        destination = output_dir / source.name.replace(".csv", "_benign.csv")
        summary = filter_benign_file(source, destination, args.chunksize)
        summaries.append(summary)
        total_rows += summary["rows_written"]

    manifest = {
        "dataset": "CSE-CIC-IDS2018",
        "baseline_strategy": "train_split_label_eq_benign",
        "files": summaries,
        "total_rows": total_rows,
        "label_distribution": {"Benign": total_rows},
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
