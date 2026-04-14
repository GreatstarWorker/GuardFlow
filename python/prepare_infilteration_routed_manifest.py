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
from infilteration_submodel_experiment import _normalize_family
from train_model import _build_feature_frame, _normalize_columns, _predict_positive_scores, _source_columns


def _label_counts(frame: pd.DataFrame, label_column: str) -> dict[str, int]:
    families = frame[label_column].astype(str).map(_normalize_family)
    return {str(label): int(count) for label, count in families.value_counts().sort_index().items()}


def _filter_routed_split(
    bundle: Any,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    output_path: Path,
) -> dict[str, Any]:
    thresholds = getattr(bundle, "thresholds", {})
    low_threshold = float(thresholds["engine1_low_threshold"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    rows_written = 0
    family_counts: Counter[str] = Counter()
    source_files: list[dict[str, Any]] = []
    wrote_header = False
    usecols = _source_columns(label_column)

    for path in paths:
        source_rows = 0
        source_counts: Counter[str] = Counter()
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

            routed_mask = scores < low_threshold
            if not np.any(routed_mask):
                continue

            routed = normalized.loc[routed_mask].copy()
            routed.insert(len(routed.columns), "engine1_score", scores[routed_mask].astype(np.float64))
            routed.insert(len(routed.columns), "normalized_family", routed[label_column].astype(str).map(_normalize_family))
            routed.to_csv(output_path, mode="a", index=False, header=not wrote_header)
            wrote_header = True

            counts = Counter(routed["normalized_family"].astype(str).tolist())
            source_rows += int(routed.shape[0])
            source_counts.update(counts)
            rows_written += int(routed.shape[0])
            family_counts.update(counts)

        source_files.append(
            {
                "path": str(path),
                "rows": source_rows,
                "label_distribution": {family: int(count) for family, count in sorted(source_counts.items())},
            }
        )

    if rows_written == 0:
        raise ValueError(f"no routed rows found for output {output_path}")

    return {
        "path": str(output_path),
        "rows": rows_written,
        "label_distribution": {family: int(count) for family, count in sorted(family_counts.items())},
        "source_files": source_files,
    }


def run_prepare_infilteration_routed_manifest(args: argparse.Namespace) -> dict[str, Any]:
    _prepare_pickle_compat()
    bundle = _load_bundle(Path(args.engine1_bundle))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_paths = [Path(path) for path in args.train_data]
    validation_low_paths = [Path(path) for path in args.validation_low_data]
    test_paths = [Path(path) for path in args.test_data]

    train_summary = _filter_routed_split(
        bundle,
        train_paths,
        args.label_column,
        args.chunksize,
        output_dir / "train_routed.csv",
    )
    validation_summary = _filter_routed_split(
        bundle,
        validation_low_paths,
        args.label_column,
        args.chunksize,
        output_dir / "validation_low_routed.csv",
    )
    test_summary = _filter_routed_split(
        bundle,
        test_paths,
        args.label_column,
        args.chunksize,
        output_dir / "test_routed.csv",
    )

    manifest = {
        "strategy": "A6 Engine1 routed specialist manifest",
        "inputs": {
            "engine1_bundle": str(args.engine1_bundle),
            "train_data": [str(path) for path in train_paths],
            "validation_low_data": [str(path) for path in validation_low_paths],
            "test_data": [str(path) for path in test_paths],
            "label_column": args.label_column,
            "chunksize": args.chunksize,
        },
        "roles": {
            "train_routed": "Engine1 routed samples used for specialist baseline training",
            "validation_low_routed": "Engine1 routed samples used for specialist calibration and threshold search",
            "test_routed": "Engine1 routed samples used for specialist routed-subspace diagnostics",
        },
        "engine1_thresholds": {
            "engine1_high_threshold": float(bundle.thresholds["engine1_high_threshold"]),
            "engine1_low_threshold": float(bundle.thresholds["engine1_low_threshold"]),
            "engine2_anomaly_threshold": bundle.thresholds.get("engine2_anomaly_threshold"),
        },
        "outputs": {
            "train_routed": train_summary,
            "validation_low_routed": validation_summary,
            "test_routed": test_summary,
        },
    }
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare A6-routed specialist training manifest for the Infilteration specialist")
    parser.add_argument("--engine1-bundle", required=True)
    parser.add_argument("--train-data", nargs="+", required=True)
    parser.add_argument("--validation-low-data", nargs="+", required=True)
    parser.add_argument("--test-data", nargs="+", required=True)
    parser.add_argument("--output-dir", default="data/tmp_phase3/infilteration_routed_manifest")
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--chunksize", type=int, default=200_000)
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    manifest = run_prepare_infilteration_routed_manifest(args)
    print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
