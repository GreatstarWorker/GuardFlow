from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

OUTPUT_COLUMNS = [
    "Dst Port",
    "Protocol",
    "Flow Duration",
    "Tot Fwd Pkts",
    "Tot Bwd Pkts",
    "TotLen Fwd Pkts",
    "TotLen Bwd Pkts",
    "Pkt Len Min",
    "Pkt Len Max",
    "Pkt Len Mean",
    "Pkt Len Std",
    "Pkt Size Avg",
    "Fwd Pkt Len Mean",
    "Fwd Pkt Len Max",
    "Fwd Pkt Len Min",
    "Fwd Pkt Len Std",
    "Bwd Pkt Len Mean",
    "Bwd Pkt Len Max",
    "Bwd Pkt Len Min",
    "Bwd Pkt Len Std",
    "Flow IAT Min",
    "Flow IAT Max",
    "Flow IAT Mean",
    "Flow IAT Std",
    "Fwd IAT Mean",
    "Fwd IAT Max",
    "Fwd IAT Min",
    "Fwd IAT Std",
    "Bwd IAT Mean",
    "Bwd IAT Max",
    "Bwd IAT Min",
    "Bwd IAT Std",
    "Active Mean",
    "Active Max",
    "Active Min",
    "Active Std",
    "Idle Mean",
    "Idle Max",
    "Idle Min",
    "Idle Std",
    "SYN Flag Cnt",
    "FIN Flag Cnt",
    "RST Flag Cnt",
    "PSH Flag Cnt",
    "ACK Flag Cnt",
    "URG Flag Cnt",
    "ECE Flag Cnt",
    "CWE Flag Count",
    "Down/Up Ratio",
    "Flow Byts/s",
    "Flow Pkts/s",
    "Fwd Pkts/s",
    "Bwd Pkts/s",
    "Subflow Fwd Pkts",
    "Subflow Fwd Byts",
    "Subflow Bwd Pkts",
    "Subflow Bwd Byts",
    "Init Fwd Win Byts",
    "Init Bwd Win Byts",
    "Label",
]

STRONG_ATTACK_LABELS = {
    "DDOS attack-HOIC",
    "DDOS attack-LOIC-UDP",
    "DDoS attacks-LOIC-HTTP",
    "DoS attacks-GoldenEye",
    "DoS attacks-Hulk",
    "DoS attacks-SlowHTTPTest",
    "DoS attacks-Slowloris",
    "FTP-BruteForce",
    "SSH-Bruteforce",
}

EXCLUDED_ATTACK_LABELS = {
    "Infilteration",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare strong-feature task datasets from raw CSE-CIC-IDS2018 CSV files"
    )
    parser.add_argument(
        "--raw-dir",
        default="data/cic-ids2018/raw/Processed Traffic Data for ML Algorithms",
        help="Directory containing raw CIC-IDS2018 CSV files",
    )
    parser.add_argument(
        "--output-dir",
        default="data/baseline",
        help="Directory for prepared dataset outputs",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=200_000,
        help="Chunk size for CSV streaming",
    )
    return parser


def discover_raw_files(raw_dir: Path) -> list[Path]:
    files = sorted(path for path in raw_dir.iterdir() if path.is_file() and path.suffix.lower() == ".csv")
    if not files:
        raise FileNotFoundError(f"no raw CSV files found under: {raw_dir}")
    return files


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized.columns = [str(column).strip() for column in normalized.columns]
    return normalized


def _prepare_output_path(output_dir: Path, filename: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename
    if output_path.exists():
        output_path.unlink()
    return output_path


def _align_output_columns(frame: pd.DataFrame) -> pd.DataFrame:
    aligned = frame.reindex(columns=OUTPUT_COLUMNS, fill_value=0.0).copy()
    aligned["Label"] = frame["Label"].astype(str).str.strip()
    return aligned


def append_benign_rows(source: Path, destination: Path, chunksize: int) -> dict:
    rows_scanned = 0
    rows_written = 0
    wrote_header = destination.exists()

    for chunk in pd.read_csv(source, chunksize=chunksize, low_memory=False):
        frame = _normalize_columns(chunk)
        if "Label" not in frame.columns:
            raise ValueError(f"Label column not found in raw source: {source}")

        labels = frame["Label"].astype(str).str.strip()
        frame = frame.assign(Label=labels)
        frame = frame[frame["Label"].str.lower() != "label"].copy()
        rows_scanned += len(frame)

        benign = frame[frame["Label"].str.lower() == "benign"].copy()
        if benign.empty:
            continue

        benign = _align_output_columns(benign)
        benign.to_csv(destination, mode="a", header=not wrote_header, index=False)
        wrote_header = True
        rows_written += len(benign)

    if rows_written == 0:
        raise ValueError(f"no benign rows extracted from source: {source}")

    return {
        "source_file": source.name,
        "rows_scanned": rows_scanned,
        "rows_written": rows_written,
    }


def build_benign_only_dataset(raw_files: list[Path], output_path: Path, chunksize: int) -> dict:
    file_summaries: list[dict] = []
    total_rows = 0

    for source in raw_files:
        summary = append_benign_rows(source, output_path, chunksize)
        file_summaries.append(summary)
        total_rows += summary["rows_written"]

    return {
        "dataset": "CSE-CIC-IDS2018",
        "strategy": "raw_label_eq_benign",
        "output_file": output_path.name,
        "files": file_summaries,
        "total_rows": total_rows,
        "label_distribution": {"Benign": total_rows},
    }


def _normalized_label_series(frame: pd.DataFrame) -> pd.Series:
    if "Label" not in frame.columns:
        raise ValueError("Label column not found")
    return frame["Label"].astype(str).str.strip()


def append_strong_attack_rows(source: Path, destination: Path, chunksize: int) -> dict:
    rows_scanned = 0
    rows_written = 0
    wrote_header = destination.exists()
    matched_label_counts: dict[str, int] = {}
    excluded_label_counts: dict[str, int] = {}

    for chunk in pd.read_csv(source, chunksize=chunksize, low_memory=False):
        frame = _normalize_columns(chunk)
        labels = _normalized_label_series(frame)
        frame = frame.assign(Label=labels)
        frame = frame[frame["Label"].str.lower() != "label"].copy()
        rows_scanned += len(frame)

        if frame.empty:
            continue

        excluded_mask = frame["Label"].isin(EXCLUDED_ATTACK_LABELS)
        if excluded_mask.any():
            excluded = frame.loc[excluded_mask, "Label"].value_counts().to_dict()
            for label, count in excluded.items():
                excluded_label_counts[label] = excluded_label_counts.get(label, 0) + int(count)

        strong = frame[frame["Label"].isin(STRONG_ATTACK_LABELS)].copy()
        if strong.empty:
            continue

        matched = strong["Label"].value_counts().to_dict()
        for label, count in matched.items():
            matched_label_counts[label] = matched_label_counts.get(label, 0) + int(count)

        strong = _align_output_columns(strong)
        strong.to_csv(destination, mode="a", header=not wrote_header, index=False)
        wrote_header = True
        rows_written += len(strong)

    return {
        "source_file": source.name,
        "rows_scanned": rows_scanned,
        "rows_written": rows_written,
        "matched_label_distribution": matched_label_counts,
        "excluded_label_distribution": excluded_label_counts,
    }


def build_strong_attacks_dataset(raw_files: list[Path], output_path: Path, chunksize: int) -> dict:
    file_summaries: list[dict] = []
    total_rows = 0
    label_distribution: dict[str, int] = {}
    excluded_distribution: dict[str, int] = {}

    for source in raw_files:
        summary = append_strong_attack_rows(source, output_path, chunksize)
        file_summaries.append(summary)
        total_rows += summary["rows_written"]
        for label, count in summary["matched_label_distribution"].items():
            label_distribution[label] = label_distribution.get(label, 0) + count
        for label, count in summary["excluded_label_distribution"].items():
            excluded_distribution[label] = excluded_distribution.get(label, 0) + count

    if total_rows == 0:
        raise ValueError("no strong-feature attack rows extracted from raw sources")

    return {
        "dataset": "CSE-CIC-IDS2018",
        "strategy": "raw_label_in_strong_feature_attack_families",
        "output_file": output_path.name,
        "included_labels": sorted(STRONG_ATTACK_LABELS),
        "excluded_labels": sorted(EXCLUDED_ATTACK_LABELS),
        "files": file_summaries,
        "total_rows": total_rows,
        "label_distribution": label_distribution,
        "excluded_label_distribution": excluded_distribution,
    }


def main() -> None:
    args = build_parser().parse_args()
    raw_dir = Path(args.raw_dir)
    output_dir = Path(args.output_dir)

    raw_files = discover_raw_files(raw_dir)
    output_path = _prepare_output_path(output_dir, "benign_only.csv")
    manifest_path = _prepare_output_path(output_dir, "benign_only_manifest.json")
    strong_output_path = _prepare_output_path(output_dir, "strong_attacks.csv")
    strong_manifest_path = _prepare_output_path(output_dir, "strong_attacks_manifest.json")

    manifest = build_benign_only_dataset(raw_files, output_path, args.chunksize)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    strong_manifest = build_strong_attacks_dataset(raw_files, strong_output_path, args.chunksize)
    strong_manifest_path.write_text(json.dumps(strong_manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
