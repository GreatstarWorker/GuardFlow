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

SUPPORTED_ATTACK_LABELS = {
    "FTP-BruteForce",
    "SSH-Bruteforce",
    "DoS attacks-Hulk",
    "DDOS attack-HOIC",
    "DDoS attacks-LOIC-HTTP",
}


def _is_attack_label(label: str, label_column: str) -> bool:
    normalized = str(label).strip()
    lowered = normalized.lower()
    return lowered not in {"benign", label_column.strip().lower()}


def _filter_ood_attack_split(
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
    source_files: list[dict[str, Any]] = []
    wrote_header = False
    usecols = _source_columns(label_column)

    for path in paths:
        source_rows = 0
        source_raw_counts: Counter[str] = Counter()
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

            label_series = normalized[label_column].astype(str).str.strip()
            attack_mask = label_series.map(lambda value: _is_attack_label(value, label_column)).to_numpy(dtype=bool)
            ood_mask = ~label_series.isin(SUPPORTED_ATTACK_LABELS).to_numpy(dtype=bool)
            selected_mask = attack_mask & ood_mask
            if not np.any(selected_mask):
                continue

            selected = normalized.loc[selected_mask].copy()
            selected.insert(len(selected.columns), "engine1_score", scores[selected_mask].astype(np.float64))
            selected.insert(
                len(selected.columns),
                "engine1_known_attack_candidate",
                (scores[selected_mask] >= high_threshold).astype(bool),
            )
            selected.to_csv(output_path, mode="a", index=False, header=not wrote_header)
            wrote_header = True

            raw_counts = Counter(selected[label_column].astype(str).tolist())
            source_rows += int(selected.shape[0])
            source_raw_counts.update(raw_counts)
            rows_written += int(selected.shape[0])
            raw_label_counts.update(raw_counts)

        source_files.append(
            {
                "path": str(path),
                "rows": source_rows,
                "raw_label_distribution": {label: int(count) for label, count in sorted(source_raw_counts.items())},
            }
        )

    if rows_written == 0:
        raise ValueError(f"no OOD attack rows found for output {output_path}")

    return {
        "path": str(output_path),
        "rows": rows_written,
        "raw_label_distribution": {label: int(count) for label, count in sorted(raw_label_counts.items())},
        "source_files": source_files,
    }


def run_prepare_attack_classifier_ood_manifest(args: argparse.Namespace) -> dict[str, Any]:
    _prepare_pickle_compat()
    bundle = _load_bundle(Path(args.engine1_bundle))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    validation_paths = [Path(path) for path in args.validation_data]
    test_paths = [Path(path) for path in args.test_data]

    validation_summary = _filter_ood_attack_split(
        bundle,
        validation_paths,
        args.label_column,
        args.chunksize,
        output_dir / "ood_validation.csv",
    )
    test_summary = _filter_ood_attack_split(
        bundle,
        test_paths,
        args.label_column,
        args.chunksize,
        output_dir / "ood_test.csv",
    )

    manifest = {
        "strategy": "Phase 3.2 OOD attack validation manifest",
        "inputs": {
            "engine1_bundle": str(args.engine1_bundle),
            "validation_data": [str(path) for path in validation_paths],
            "test_data": [str(path) for path in test_paths],
            "label_column": args.label_column,
            "chunksize": args.chunksize,
        },
        "supported_attack_labels": sorted(SUPPORTED_ATTACK_LABELS),
        "engine1_thresholds": {
            "engine1_high_threshold": float(bundle.thresholds["engine1_high_threshold"]),
            "engine1_low_threshold": float(bundle.thresholds["engine1_low_threshold"]),
            "engine2_anomaly_threshold": bundle.thresholds.get("engine2_anomaly_threshold"),
        },
        "roles": {
            "ood_validation": "OOD attack validation samples outside SUPPORTED_ATTACK_TYPES",
            "ood_test": "Hold-out OOD attack samples outside SUPPORTED_ATTACK_TYPES",
        },
        "outputs": {
            "ood_validation": validation_summary,
            "ood_test": test_summary,
        },
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare OOD attack datasets for attack classifier rejection evaluation")
    parser.add_argument("--engine1-bundle", required=True)
    parser.add_argument("--validation-data", nargs="+", required=True)
    parser.add_argument("--test-data", nargs="+", required=True)
    parser.add_argument("--output-dir", default="data/tmp_real_attack_classifier/ood_manifest")
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--chunksize", type=int, default=200_000)
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    manifest = run_prepare_attack_classifier_ood_manifest(args)
    print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
