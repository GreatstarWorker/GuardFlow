from __future__ import annotations

import argparse
from collections import Counter
import json
import logging
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from train_model import (
    IdentityScaler,
    _collect_scores_labels_and_families,
    _fit_sigmoid_calibrator,
    _fit_tree_model_for_algorithm,
    _iter_dataset_chunks_with_raw_labels,
    _predict_positive_scores,
    _select_high_threshold,
    _select_low_threshold,
    _source_columns,
    compute_sha256,
)

LOGGER = logging.getLogger("guardflow.infilteration_submodel")


def _normalize_family(label: str) -> str:
    normalized = str(label).strip()
    lowered = normalized.lower().replace(" ", "").replace("-", "")
    if lowered == "benign":
        return "Benign"
    if lowered in {"infilteration", "infiltration"} or lowered.startswith("infil"):
        return "Infilteration"
    return normalized


def _sample_benign_infilteration_training_data(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_infilteration_rows: int,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, Counter[str]]:
    rng = np.random.default_rng(random_state)
    benign_parts: list[np.ndarray] = []
    infil_parts: list[np.ndarray] = []
    benign_count = 0
    infil_count = 0

    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        normalized_raw = np.array([_normalize_family(label) for label in raw_labels], dtype=object)

        benign_mask = normalized_raw == "Benign"
        if benign_count < max_benign_rows and np.any(benign_mask):
            benign_features = features[benign_mask]
            remaining = max_benign_rows - benign_count
            if benign_features.shape[0] > remaining:
                indices = rng.choice(benign_features.shape[0], size=remaining, replace=False)
                benign_features = benign_features[indices]
            benign_parts.append(benign_features)
            benign_count += benign_features.shape[0]

        infil_mask = normalized_raw == "Infilteration"
        if infil_count < max_infilteration_rows and np.any(infil_mask):
            infil_features = features[infil_mask]
            remaining = max_infilteration_rows - infil_count
            if infil_features.shape[0] > remaining:
                indices = rng.choice(infil_features.shape[0], size=remaining, replace=False)
                infil_features = infil_features[indices]
            infil_parts.append(infil_features)
            infil_count += infil_features.shape[0]

        if benign_count >= max_benign_rows and infil_count >= max_infilteration_rows:
            break

    if benign_count == 0 or infil_count == 0:
        raise ValueError("failed to collect benign and infilteration training samples")

    benign = np.vstack(benign_parts)
    infiltration = np.vstack(infil_parts)
    features = np.vstack([benign, infiltration])
    labels = np.concatenate(
        [
            np.zeros(benign.shape[0], dtype=np.int8),
            np.ones(infiltration.shape[0], dtype=np.int8),
        ]
    )
    raw_labels = np.concatenate(
        [
            np.full(benign.shape[0], "Benign", dtype=object),
            np.full(infiltration.shape[0], "Infilteration", dtype=object),
        ]
    )
    permutation = rng.permutation(labels.shape[0])
    family_counts = Counter({"Infilteration": int(infiltration.shape[0])})
    return features[permutation], labels[permutation], raw_labels[permutation], family_counts


def _load_scores_for_paths(
    model: Any,
    scaler: IdentityScaler,
    calibrator: Any | None,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    scores, labels, raw_labels = _collect_scores_labels_and_families(model, scaler, paths, label_column, chunksize)
    normalized_raw = np.array([_normalize_family(label) for label in raw_labels], dtype=object)
    if calibrator is not None:
        scores = calibrator.transform(scores)
    return scores, labels, normalized_raw


def _family_rate(mask: np.ndarray, predicate: np.ndarray) -> float | None:
    if not np.any(mask):
        return None
    return float(np.mean(predicate[mask]))


def _evaluate_family_metrics(
    scores: np.ndarray,
    raw_labels: np.ndarray,
    high_threshold: float,
    low_threshold: float,
) -> dict[str, Any]:
    benign_mask = raw_labels == "Benign"
    infil_mask = raw_labels == "Infilteration"
    bot_mask = raw_labels == "Bot"

    block_mask = scores >= high_threshold
    alert_mask = scores >= low_threshold

    return {
        "engine1_block_fpr": _family_rate(benign_mask, block_mask),
        "engine1_alert_fpr": _family_rate(benign_mask, alert_mask),
        "infilteration_block_detection_rate": _family_rate(infil_mask, block_mask),
        "infilteration_alert_detection_rate": _family_rate(infil_mask, alert_mask),
        "infilteration_block_fnr": _family_rate(infil_mask, ~block_mask),
        "infilteration_alert_fnr": _family_rate(infil_mask, ~alert_mask),
        "bot_block_rate": _family_rate(bot_mask, block_mask),
        "bot_alert_rate": _family_rate(bot_mask, alert_mask),
    }


def run_experiment(args: argparse.Namespace) -> dict[str, Any]:
    train_paths = [Path(path) for path in args.train_data]
    validation_high_paths = [Path(path) for path in args.validation_high_data]
    validation_low_paths = [Path(path) for path in args.validation_low_data]
    test_paths = [Path(path) for path in args.test_data]

    features, labels, raw_labels, family_counts = _sample_benign_infilteration_training_data(
        train_paths,
        args.label_column,
        args.chunksize,
        args.max_benign_rows,
        args.max_infilteration_rows,
        args.random_state,
    )
    scaler = IdentityScaler()
    model = _fit_tree_model_for_algorithm(
        args.algorithm,
        features,
        labels,
        raw_labels,
        args.random_state,
    )
    validation_scores, validation_labels, validation_raw_labels = _collect_scores_labels_and_families(
        model,
        scaler,
        validation_high_paths + validation_low_paths,
        args.label_column,
        args.chunksize,
    )
    calibrator = _fit_sigmoid_calibrator(validation_scores, validation_labels, args.random_state)

    high_scores, high_labels, high_raw_labels = _load_scores_for_paths(
        model,
        scaler,
        calibrator,
        validation_high_paths,
        args.label_column,
        args.chunksize,
    )
    low_scores, low_labels, low_raw_labels = _load_scores_for_paths(
        model,
        scaler,
        calibrator,
        validation_low_paths,
        args.label_column,
        args.chunksize,
    )
    high_threshold = _select_high_threshold(
        high_scores,
        high_labels,
        high_raw_labels,
        {"Infilteration"},
        args.target_fpr,
    )
    low_threshold = _select_low_threshold(
        low_scores,
        low_labels,
        low_raw_labels,
        {"Infilteration"},
        high_threshold,
        args.target_known_alert_fnr,
        args.max_low_threshold_benign_fpr,
    )

    test_scores, _, test_raw_labels = _load_scores_for_paths(
        model,
        scaler,
        calibrator,
        test_paths,
        args.label_column,
        args.chunksize,
    )

    report = {
        "summary": {
            "algorithm": args.algorithm,
            "train_benign_rows": int(np.sum(labels == 0)),
            "train_infilteration_rows": int(np.sum(labels == 1)),
            "thresholds": {
                "engine1_high_threshold": float(high_threshold),
                "engine1_low_threshold": float(low_threshold),
            },
            "family_counts": {family: int(count) for family, count in family_counts.items()},
        },
        "validation_high": _evaluate_family_metrics(high_scores, high_raw_labels, high_threshold, low_threshold),
        "validation_low": _evaluate_family_metrics(low_scores, low_raw_labels, high_threshold, low_threshold),
        "test_full": _evaluate_family_metrics(test_scores, test_raw_labels, high_threshold, low_threshold),
    }
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate whether an Infilteration-only submodel is more suitable than the unified Engine1")
    parser.add_argument("--train-data", nargs="+", required=True)
    parser.add_argument("--validation-high-data", nargs="+", required=True)
    parser.add_argument("--validation-low-data", nargs="+", required=True)
    parser.add_argument("--test-data", nargs="+", required=True)
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--algorithm", choices=["xgboost", "lightgbm", "extra_trees"], default="xgboost")
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--max-benign-rows", type=int, default=250_000)
    parser.add_argument("--max-infilteration-rows", type=int, default=80_000)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--target-fpr", type=float, default=0.05)
    parser.add_argument("--target-known-alert-fnr", type=float, default=0.05)
    parser.add_argument("--max-low-threshold-benign-fpr", type=float, default=0.40)
    parser.add_argument("--output-json")
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    report = run_experiment(args)
    LOGGER.info("infilteration submodel experiment complete: %s", json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
