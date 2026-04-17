from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd

from eval_framework import _load_bundle
from infilteration_routed_linkage_eval import _prepare_pickle_compat
from train_model import _build_feature_frame, _normalize_columns, _predict_positive_scores, _source_columns

SUPPORTED_ATTACK_TYPE_MAPPING = {
    "FTP-BruteForce": "ftp_bruteforce",
    "SSH-Bruteforce": "ssh_bruteforce",
    "DoS attacks-Hulk": "dos_hulk",
    "DDOS attack-HOIC": "ddos_hoic",
    "DDoS attacks-LOIC-HTTP": "ddos_loic_http",
}


def _filter_supported_high_confidence_split(
    bundle: Any,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    output_path: Path,
) -> dict[str, Any]:
    thresholds = getattr(bundle, "thresholds", {})
    high_threshold = float(thresholds["engine1_high_threshold"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    rows_written = 0
    raw_label_counts: Counter[str] = Counter()
    canonical_counts: Counter[str] = Counter()
    source_files: list[dict[str, Any]] = []
    wrote_header = False
    usecols = _source_columns(label_column)

    for path in paths:
        source_rows = 0
        source_raw_counts: Counter[str] = Counter()
        source_canonical_counts: Counter[str] = Counter()
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            labels = normalized[label_column].astype(str).str.strip()
            valid_mask = labels.str.lower() != label_column.strip().lower()
            normalized = normalized.loc[valid_mask].copy()
            if normalized.empty:
                continue

            features = _build_feature_frame(normalized, bundle.active_feature_keys or bundle.feature_list).to_numpy(
                dtype=np.float64
            )
            scores = _predict_positive_scores(bundle.engine1_model, bundle.scaler.transform(features))
            if bundle.engine1_calibrator is not None:
                scores = bundle.engine1_calibrator.transform(scores)

            mapped_types = normalized[label_column].astype(str).map(SUPPORTED_ATTACK_TYPE_MAPPING)
            selected_mask = (scores >= high_threshold) & mapped_types.notna().to_numpy(dtype=bool)
            if not np.any(selected_mask):
                continue

            selected = normalized.loc[selected_mask].copy()
            selected.insert(len(selected.columns), "engine1_score", scores[selected_mask].astype(np.float64))
            selected.insert(
                len(selected.columns),
                "attack_type",
                mapped_types.loc[selected_mask].astype(str).tolist(),
            )
            selected.to_csv(output_path, mode="a", index=False, header=not wrote_header)
            wrote_header = True

            raw_counts = Counter(selected[label_column].astype(str).tolist())
            canonical_selected = Counter(selected["attack_type"].astype(str).tolist())
            source_rows += int(selected.shape[0])
            source_raw_counts.update(raw_counts)
            source_canonical_counts.update(canonical_selected)
            rows_written += int(selected.shape[0])
            raw_label_counts.update(raw_counts)
            canonical_counts.update(canonical_selected)

        source_files.append(
            {
                "path": str(path),
                "rows": source_rows,
                "raw_label_distribution": {label: int(count) for label, count in sorted(source_raw_counts.items())},
                "attack_type_distribution": {
                    attack_type: int(count) for attack_type, count in sorted(source_canonical_counts.items())
                },
            }
        )

    if rows_written == 0:
        raise ValueError(f"no supported high-confidence rows found for output {output_path}")

    return {
        "path": str(output_path),
        "rows": rows_written,
        "raw_label_distribution": {label: int(count) for label, count in sorted(raw_label_counts.items())},
        "attack_type_distribution": {attack_type: int(count) for attack_type, count in sorted(canonical_counts.items())},
        "source_files": source_files,
    }


def run_prepare_attack_classifier_supported_manifest(args: argparse.Namespace) -> dict[str, Any]:
    _prepare_pickle_compat()
    bundle = _load_bundle(Path(args.engine1_bundle))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_paths = [Path(path) for path in args.train_data]
    validation_paths = [Path(path) for path in args.validation_data]
    test_paths = [Path(path) for path in args.test_data]

    train_summary = _filter_supported_high_confidence_split(
        bundle,
        train_paths,
        args.label_column,
        args.chunksize,
        output_dir / "supported_train.csv",
    )
    validation_summary = _filter_supported_high_confidence_split(
        bundle,
        validation_paths,
        args.label_column,
        args.chunksize,
        output_dir / "supported_validation.csv",
    )
    test_summary = _filter_supported_high_confidence_split(
        bundle,
        test_paths,
        args.label_column,
        args.chunksize,
        output_dir / "supported_test.csv",
    )

    manifest = {
        "strategy": "Phase 3.1 supported high-confidence attack classifier manifest",
        "inputs": {
            "engine1_bundle": str(args.engine1_bundle),
            "train_data": [str(path) for path in train_paths],
            "validation_data": [str(path) for path in validation_paths],
            "test_data": [str(path) for path in test_paths],
            "label_column": args.label_column,
            "chunksize": args.chunksize,
        },
        "supported_attack_type_mapping": dict(SUPPORTED_ATTACK_TYPE_MAPPING),
        "engine1_thresholds": {
            "engine1_high_threshold": float(bundle.thresholds["engine1_high_threshold"]),
            "engine1_low_threshold": float(bundle.thresholds["engine1_low_threshold"]),
            "engine2_anomaly_threshold": bundle.thresholds.get("engine2_anomaly_threshold"),
        },
        "roles": {
            "supported_train": "High-confidence supported-family samples used for attack classifier training",
            "supported_validation": "High-confidence supported-family samples used for attack classifier validation",
            "supported_test": "High-confidence supported-family samples used for hold-out evaluation",
        },
        "outputs": {
            "supported_train": train_summary,
            "supported_validation": validation_summary,
            "supported_test": test_summary,
        },
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare high-confidence supported-family datasets for the attack classifier"
    )
    parser.add_argument("--engine1-bundle", required=True)
    parser.add_argument("--train-data", nargs="+", required=True)
    parser.add_argument("--validation-data", nargs="+", required=True)
    parser.add_argument("--test-data", nargs="+", required=True)
    parser.add_argument("--output-dir", default="data/tmp_real_attack_classifier/supported_manifest")
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--chunksize", type=int, default=200_000)
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    manifest = run_prepare_attack_classifier_supported_manifest(args)
    print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
