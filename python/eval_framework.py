from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import json
import logging
from pathlib import Path
import pickle
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd

from train_model import (
    IdentityScaler,
    ModelBundle,
    SigmoidCalibrator,
    _build_feature_frame,
    _fit_sigmoid_calibrator,
    _fit_tree_model_for_algorithm,
    _iter_dataset_chunks_with_raw_labels,
    _predict_engine2_anomaly_scores,
    _predict_positive_scores,
    _train_engine2_model,
    _write_metadata,
    compute_sha256,
    normalize_label,
    update_config,
)

LOGGER = logging.getLogger("guardflow.eval")


def _normalize_attack_family(label: str) -> str:
    return str(label).strip()


def _load_bundle(path: Path) -> ModelBundle:
    with path.open("rb") as handle:
        bundle = pickle.load(handle)
    if not isinstance(bundle, ModelBundle):
        raise TypeError("bundle must deserialize to train_model.ModelBundle")
    return bundle


def _save_bundle(bundle: ModelBundle, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        pickle.dump(bundle, handle)


def _discover_attack_families(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> list[str]:
    families: set[str] = set()
    for _, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        attack_labels = raw_labels[labels == 1]
        families.update(_normalize_attack_family(label) for label in attack_labels.tolist())
    return sorted(families)


def _sample_supervised_training_data(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    holdout_family: str,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(random_state)
    benign_parts: list[np.ndarray] = []
    benign_count = 0
    attack_parts: dict[str, list[np.ndarray]] = {}
    attack_counts: Counter[str] = Counter()

    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        normalized_raw = np.array([_normalize_attack_family(label) for label in raw_labels], dtype=object)

        benign_mask = labels == 0
        if benign_count < max_benign_rows and benign_mask.any():
            benign_features = features[benign_mask]
            remaining = max_benign_rows - benign_count
            if benign_features.shape[0] > remaining:
                indices = rng.choice(benign_features.shape[0], size=remaining, replace=False)
                benign_features = benign_features[indices]
            benign_parts.append(benign_features)
            benign_count += benign_features.shape[0]

        attack_mask = (labels == 1) & (normalized_raw != holdout_family)
        if attack_mask.any():
            attack_features = features[attack_mask]
            attack_labels = normalized_raw[attack_mask]
            for family in np.unique(attack_labels):
                current = attack_counts[family]
                if current >= max_attack_family_rows:
                    continue
                family_features = attack_features[attack_labels == family]
                remaining = max_attack_family_rows - current
                if family_features.shape[0] > remaining:
                    indices = rng.choice(family_features.shape[0], size=remaining, replace=False)
                    family_features = family_features[indices]
                attack_parts.setdefault(family, []).append(family_features)
                attack_counts[family] += family_features.shape[0]

    if benign_count == 0 or not attack_parts:
        raise ValueError(f"failed to collect LOAFO training data for holdout family {holdout_family}")

    benign = np.vstack(benign_parts)
    attack = np.vstack([np.vstack(parts) for parts in attack_parts.values() if parts])
    attack_labels = np.concatenate(
        [
            np.full(np.vstack(parts).shape[0], family, dtype=object)
            for family, parts in attack_parts.items()
            if parts
        ]
    )
    features = np.vstack([benign, attack])
    labels = np.concatenate(
        [
            np.zeros(benign.shape[0], dtype=np.int8),
            np.ones(attack.shape[0], dtype=np.int8),
        ]
    )
    raw_labels = np.concatenate([np.full(benign.shape[0], "Benign", dtype=object), attack_labels])
    permutation = rng.permutation(labels.shape[0])
    return features[permutation], labels[permutation], raw_labels[permutation]


def _collect_eval_slice(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    included_attack_families: Iterable[str],
    max_benign_rows: int,
    max_attack_rows_per_family: int,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(random_state)
    allowed_families = set(included_attack_families)
    benign_parts: list[np.ndarray] = []
    benign_count = 0
    attack_parts: dict[str, list[np.ndarray]] = {}
    attack_counts: Counter[str] = Counter()

    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        normalized_raw = np.array([_normalize_attack_family(label) for label in raw_labels], dtype=object)

        benign_mask = labels == 0
        if benign_count < max_benign_rows and benign_mask.any():
            benign_features = features[benign_mask]
            remaining = max_benign_rows - benign_count
            if benign_features.shape[0] > remaining:
                indices = rng.choice(benign_features.shape[0], size=remaining, replace=False)
                benign_features = benign_features[indices]
            benign_parts.append(benign_features)
            benign_count += benign_features.shape[0]

        attack_mask = (labels == 1) & np.isin(normalized_raw, list(allowed_families))
        if attack_mask.any():
            attack_features = features[attack_mask]
            attack_labels = normalized_raw[attack_mask]
            for family in np.unique(attack_labels):
                current = attack_counts[family]
                if current >= max_attack_rows_per_family:
                    continue
                family_features = attack_features[attack_labels == family]
                remaining = max_attack_rows_per_family - current
                if family_features.shape[0] > remaining:
                    indices = rng.choice(family_features.shape[0], size=remaining, replace=False)
                    family_features = family_features[indices]
                attack_parts.setdefault(family, []).append(family_features)
                attack_counts[family] += family_features.shape[0]

    if benign_count == 0:
        raise ValueError("evaluation slice missing benign samples")

    benign = np.vstack(benign_parts)
    feature_parts = [benign]
    label_parts = [np.zeros(benign.shape[0], dtype=np.int8)]
    raw_label_parts = [np.full(benign.shape[0], "Benign", dtype=object)]
    for family in sorted(attack_parts):
        family_features = np.vstack(attack_parts[family])
        feature_parts.append(family_features)
        label_parts.append(np.ones(family_features.shape[0], dtype=np.int8))
        raw_label_parts.append(np.full(family_features.shape[0], family, dtype=object))

    features = np.vstack(feature_parts)
    labels = np.concatenate(label_parts)
    raw_labels = np.concatenate(raw_label_parts)
    permutation = rng.permutation(labels.shape[0])
    return features[permutation], labels[permutation], raw_labels[permutation]


def _fit_engine1_for_holdout(
    algorithm: str,
    train_paths: Sequence[Path],
    validation_paths: Sequence[Path] | None,
    label_column: str,
    holdout_family: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
) -> tuple[Any, Any, SigmoidCalibrator | None, list[str]]:
    features, labels, raw_labels = _sample_supervised_training_data(
        train_paths,
        label_column,
        chunksize,
        holdout_family,
        max_benign_rows,
        max_attack_family_rows,
        random_state,
    )
    scaler = IdentityScaler()
    model = _fit_tree_model_for_algorithm(algorithm, features, labels, raw_labels, random_state)
    calibrator: SigmoidCalibrator | None = None

    if validation_paths:
        validation_features, validation_labels, _ = _collect_eval_slice(
            validation_paths,
            label_column,
            chunksize,
            included_attack_families=np.unique(raw_labels[labels == 1]).tolist(),
            max_benign_rows=max_benign_rows,
            max_attack_rows_per_family=max_attack_family_rows,
            random_state=random_state,
        )
        raw_scores = _predict_positive_scores(model, scaler.transform(validation_features))
        if np.unique(validation_labels).size >= 2:
            calibrator = _fit_sigmoid_calibrator(raw_scores, validation_labels, random_state)

    known_families = sorted(np.unique(raw_labels[labels == 1]).tolist())
    return model, scaler, calibrator, known_families


def _engine1_scores(
    model: Any,
    scaler: Any,
    calibrator: SigmoidCalibrator | None,
    features: np.ndarray,
) -> np.ndarray:
    raw_scores = _predict_positive_scores(model, scaler.transform(features))
    if calibrator is not None:
        return calibrator.transform(raw_scores)
    return raw_scores


def _choose_joint_thresholds(
    benign_engine1_scores: np.ndarray,
    unknown_engine1_scores: np.ndarray,
    benign_engine2_scores: np.ndarray,
    unknown_engine2_scores: np.ndarray,
    target_fpr: float,
    engine1_high_threshold: float,
) -> dict[str, float]:
    candidate_thresholds = np.unique(
        np.concatenate(
            [
                benign_engine1_scores,
                unknown_engine1_scores,
                np.array([0.05, 0.1, 0.2, 0.3, 0.5, engine1_high_threshold], dtype=np.float64),
            ]
        )
    )
    candidate_thresholds = candidate_thresholds[np.isfinite(candidate_thresholds)]
    candidate_thresholds = candidate_thresholds[candidate_thresholds <= engine1_high_threshold]
    candidate_thresholds = np.sort(candidate_thresholds)
    if candidate_thresholds.size == 0:
        candidate_thresholds = np.array([engine1_high_threshold], dtype=np.float64)

    best: dict[str, float] | None = None
    for low_threshold in candidate_thresholds:
        benign_engine1_alert = benign_engine1_scores >= low_threshold
        engine1_fpr = float(np.mean(benign_engine1_alert))
        if engine1_fpr > target_fpr:
            continue

        benign_routed_mask = ~benign_engine1_alert
        unknown_engine1_detected = unknown_engine1_scores >= low_threshold
        unknown_routed_mask = ~unknown_engine1_detected

        allowed_extra_fpr = target_fpr - engine1_fpr
        if benign_routed_mask.any():
            routed_benign_scores = benign_engine2_scores[benign_routed_mask]
            if allowed_extra_fpr <= 0:
                engine2_threshold = float(np.max(routed_benign_scores) + 1e-9)
                engine2_fpr = 0.0
            else:
                routed_quota = min(max(allowed_extra_fpr / np.mean(benign_routed_mask), 0.0), 1.0)
                quantile = min(max(1.0 - routed_quota, 0.0), 1.0)
                engine2_threshold = float(np.quantile(routed_benign_scores, quantile))
                engine2_fpr = float(np.mean(routed_benign_scores > engine2_threshold))
        else:
            engine2_threshold = float(np.max(benign_engine2_scores) + 1e-9) if benign_engine2_scores.size else 1.0
            engine2_fpr = 0.0

        routed_unknown_scores = unknown_engine2_scores[unknown_routed_mask]
        unknown_engine2_detected = (
            routed_unknown_scores > engine2_threshold if routed_unknown_scores.size else np.array([], dtype=bool)
        )
        unknown_detection_rate = float(
            (
                np.sum(unknown_engine1_detected) + np.sum(unknown_engine2_detected)
            ) / max(unknown_engine1_scores.shape[0], 1)
        )
        engine2_only_detection_rate = float(np.mean(unknown_engine2_detected)) if routed_unknown_scores.size else 0.0
        system_fpr = engine1_fpr + (float(np.mean(benign_routed_mask)) * engine2_fpr)

        candidate = {
            "engine1_low_threshold": float(low_threshold),
            "engine2_anomaly_threshold": float(engine2_threshold),
            "system_fpr": float(system_fpr),
            "unknown_attack_detection_rate": unknown_detection_rate,
            "engine2_only_detection_rate": engine2_only_detection_rate,
        }
        if best is None:
            best = candidate
            continue
        if candidate["unknown_attack_detection_rate"] > best["unknown_attack_detection_rate"]:
            best = candidate
            continue
        if (
            candidate["unknown_attack_detection_rate"] == best["unknown_attack_detection_rate"]
            and candidate["system_fpr"] < best["system_fpr"]
        ):
            best = candidate

    if best is None:
        fallback_threshold = float(engine1_high_threshold)
        fallback_engine2 = float(np.max(benign_engine2_scores) + 1e-9) if benign_engine2_scores.size else 1.0
        best = {
            "engine1_low_threshold": fallback_threshold,
            "engine2_anomaly_threshold": fallback_engine2,
            "system_fpr": float(np.mean(benign_engine1_scores >= fallback_threshold)),
            "unknown_attack_detection_rate": float(np.mean(unknown_engine1_scores >= fallback_threshold)),
            "engine2_only_detection_rate": 0.0,
        }
    return best


def _evaluate_known_attacks(
    known_engine1_scores: np.ndarray,
    known_engine2_scores: np.ndarray,
    benign_engine1_scores: np.ndarray,
    benign_engine2_scores: np.ndarray,
    thresholds: dict[str, float],
) -> dict[str, float | None]:
    low_threshold = thresholds["engine1_low_threshold"]
    high_threshold = thresholds.get("engine1_high_threshold", low_threshold)
    engine2_threshold = thresholds["engine2_anomaly_threshold"]

    known_engine1_detected = known_engine1_scores >= low_threshold
    known_engine1_blocked = known_engine1_scores >= high_threshold
    known_routed_mask = ~known_engine1_detected
    known_engine2_detected = (
        known_engine2_scores[known_routed_mask] > engine2_threshold if known_routed_mask.any() else np.array([], dtype=bool)
    )
    known_detection_rate = float(
        (np.sum(known_engine1_detected) + np.sum(known_engine2_detected)) / max(known_engine1_scores.shape[0], 1)
    ) if known_engine1_scores.size else None

    benign_engine1_alert = benign_engine1_scores >= low_threshold
    benign_engine1_block = benign_engine1_scores >= high_threshold
    benign_routed_mask = ~benign_engine1_alert
    benign_engine2_alert = (
        benign_engine2_scores[benign_routed_mask] > engine2_threshold if benign_routed_mask.any() else np.array([], dtype=bool)
    )
    system_fpr = float(
        (np.sum(benign_engine1_alert) + np.sum(benign_engine2_alert)) / max(benign_engine1_scores.shape[0], 1)
    ) if benign_engine1_scores.size else 0.0

    return {
        "engine1_block_fpr": float(np.mean(benign_engine1_block)) if benign_engine1_scores.size else 0.0,
        "engine1_alert_fpr": float(np.mean(benign_engine1_alert)) if benign_engine1_scores.size else 0.0,
        "engine1_known_attack_block_fnr": (
            float(np.mean(~known_engine1_blocked)) if known_engine1_scores.size else None
        ),
        "engine1_known_attack_alert_fnr": (
            float(np.mean(~known_engine1_detected)) if known_engine1_scores.size else None
        ),
        "engine2_routed_known_attack_detection_rate": (
            float(np.mean(known_engine2_detected)) if known_routed_mask.any() else None
        ),
        "engine2_routed_benign_alert_rate": (
            float(np.mean(benign_engine2_alert)) if benign_routed_mask.any() else 0.0
        ),
        "end_to_end_known_attack_fnr": (1.0 - known_detection_rate) if known_detection_rate is not None else None,
        "end_to_end_alert_or_suspect_rate": system_fpr,
        "known_attack_fnr": (1.0 - known_detection_rate) if known_detection_rate is not None else None,
        "system_fpr_on_known_slice": system_fpr,
    }


def _aggregate_thresholds(split_reports: Sequence[dict[str, Any]]) -> dict[str, float]:
    high_values = [float(report["engine1_high_threshold"]) for report in split_reports]
    low_values = [float(report["engine1_low_threshold"]) for report in split_reports]
    engine2_values = [float(report["engine2_anomaly_threshold"]) for report in split_reports]
    return {
        "engine1_high_threshold": float(np.median(high_values)),
        "engine1_low_threshold": float(np.median(low_values)),
        "engine2_anomaly_threshold": float(np.median(engine2_values)),
    }


def evaluate_loafo(args: argparse.Namespace) -> dict[str, Any]:
    train_paths = [Path(path) for path in args.train_data]
    test_paths = [Path(path) for path in args.test_data]
    baseline_paths = [Path(path) for path in args.baseline_data]
    validation_paths = [Path(path) for path in args.validation_data] if getattr(args, "validation_data", None) else None

    holdout_families = (
        [_normalize_attack_family(family) for family in args.holdout_families]
        if getattr(args, "holdout_families", None)
        else _discover_attack_families(test_paths, args.label_column, args.chunksize)
    )
    if not holdout_families:
        raise ValueError("no attack families discovered for LOAFO evaluation")

    split_reports: list[dict[str, Any]] = []
    for index, holdout_family in enumerate(holdout_families):
        LOGGER.info("evaluating LOAFO holdout family %s", holdout_family)
        engine1_model, engine1_scaler, calibrator, known_families = _fit_engine1_for_holdout(
            args.algorithm,
            train_paths,
            validation_paths,
            args.label_column,
            holdout_family,
            args.chunksize,
            args.max_benign_rows,
            args.max_attack_family_rows,
            args.random_state + index,
        )
        engine2_model, engine2_scaler, engine2_train_rows = _train_engine2_model(
            baseline_paths,
            args.chunksize,
            args.max_baseline_rows,
            args.random_state + index,
        )

        holdout_features, holdout_labels, _ = _collect_eval_slice(
            test_paths,
            args.label_column,
            args.chunksize,
            included_attack_families=[holdout_family],
            max_benign_rows=args.max_eval_benign_rows,
            max_attack_rows_per_family=args.max_eval_attack_rows_per_family,
            random_state=args.random_state + index,
        )
        holdout_engine1_scores = _engine1_scores(engine1_model, engine1_scaler, calibrator, holdout_features)
        holdout_engine2_scores = _predict_engine2_anomaly_scores(engine2_model, engine2_scaler, holdout_features)
        holdout_benign_mask = holdout_labels == 0
        holdout_attack_mask = holdout_labels == 1
        engine1_high_threshold = float(
            np.quantile(holdout_engine1_scores[holdout_benign_mask], 1.0 - args.target_fpr)
        ) if holdout_benign_mask.any() else 0.5

        joint_thresholds = _choose_joint_thresholds(
            holdout_engine1_scores[holdout_benign_mask],
            holdout_engine1_scores[holdout_attack_mask],
            holdout_engine2_scores[holdout_benign_mask],
            holdout_engine2_scores[holdout_attack_mask],
            args.target_fpr,
            engine1_high_threshold,
        )

        known_metrics = {
            "known_attack_fnr": None,
            "system_fpr_on_known_slice": None,
        }
        if known_families:
            known_features, known_labels, _ = _collect_eval_slice(
                test_paths,
                args.label_column,
                args.chunksize,
                included_attack_families=known_families,
                max_benign_rows=args.max_eval_benign_rows,
                max_attack_rows_per_family=args.max_eval_attack_rows_per_family,
                random_state=args.random_state + index + 1000,
            )
            known_engine1_scores = _engine1_scores(engine1_model, engine1_scaler, calibrator, known_features)
            known_engine2_scores = _predict_engine2_anomaly_scores(engine2_model, engine2_scaler, known_features)
            known_benign_mask = known_labels == 0
            known_attack_mask = known_labels == 1
            if known_attack_mask.any():
                known_metrics = _evaluate_known_attacks(
                    known_engine1_scores[known_attack_mask],
                    known_engine2_scores[known_attack_mask],
                    known_engine1_scores[known_benign_mask],
                    known_engine2_scores[known_benign_mask],
                    joint_thresholds,
                )

        split_reports.append(
            {
                "holdout_family": holdout_family,
                "known_families": known_families,
                "engine1_high_threshold": engine1_high_threshold,
                **joint_thresholds,
                **known_metrics,
                "engine2_train_rows": engine2_train_rows,
                "holdout_rows": int(holdout_labels.shape[0]),
                "holdout_attack_rows": int(np.sum(holdout_attack_mask)),
                "holdout_benign_rows": int(np.sum(holdout_benign_mask)),
            }
        )

    aggregated_thresholds = _aggregate_thresholds(split_reports)
    summary = {
        "split_count": len(split_reports),
        "target_fpr": args.target_fpr,
        "unknown_attack_detection_rate_mean": float(
            np.mean([report["unknown_attack_detection_rate"] for report in split_reports])
        ),
        "unknown_attack_detection_rate_min": float(
            np.min([report["unknown_attack_detection_rate"] for report in split_reports])
        ),
        "system_fpr_mean": float(np.mean([report["system_fpr"] for report in split_reports])),
        "system_fpr_max": float(np.max([report["system_fpr"] for report in split_reports])),
        "known_attack_fnr_mean": float(
            np.mean(
                [
                    report["end_to_end_known_attack_fnr"]
                    for report in split_reports
                    if report["end_to_end_known_attack_fnr"] is not None
                ]
            )
        ) if any(report["end_to_end_known_attack_fnr"] is not None for report in split_reports) else None,
        "end_to_end_alert_or_suspect_rate_mean": float(
            np.mean([report["end_to_end_alert_or_suspect_rate"] for report in split_reports])
        ),
        "thresholds": aggregated_thresholds,
        "meets_system_fpr_target": bool(
            np.max([report["system_fpr"] for report in split_reports]) <= args.target_fpr
        ),
        "meets_unknown_detection_target": bool(
            np.min([report["unknown_attack_detection_rate"] for report in split_reports]) >= args.target_unknown_detection_rate
        ),
    }

    bundle_path = Path(args.bundle)
    bundle = _load_bundle(bundle_path)
    updated_bundle = replace(bundle, thresholds={**bundle.thresholds, **aggregated_thresholds})
    output_bundle_path = Path(args.output_bundle) if args.output_bundle else bundle_path
    _save_bundle(updated_bundle, output_bundle_path)
    bundle_sha256 = compute_sha256(output_bundle_path)

    report = {
        "bundle_path": str(output_bundle_path),
        "bundle_sha256": bundle_sha256,
        "summary": summary,
        "splits": split_reports,
    }
    report_path = Path(args.output_report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    metadata_payload = {
        "model_path": str(output_bundle_path),
        "model_sha256": bundle_sha256,
        "feature_list": updated_bundle.feature_list,
        "label_mapping": updated_bundle.label_mapping,
        "thresholds": updated_bundle.thresholds,
        **updated_bundle.metadata,
        "loafo_summary": summary,
    }
    _write_metadata(output_bundle_path, metadata_payload)
    if args.config:
        update_config(Path(args.config), {"model_sha256": bundle_sha256})
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GuardFlow dual-engine LOAFO evaluation and threshold tuning")
    parser.add_argument("--train-data", nargs="+", required=True, help="CSV dataset paths for supervised training")
    parser.add_argument("--validation-data", nargs="+", help="Optional validation CSV dataset paths")
    parser.add_argument("--test-data", nargs="+", required=True, help="CSV dataset paths for LOAFO evaluation")
    parser.add_argument("--baseline-data", nargs="+", required=True, help="CSV dataset paths for engine2 baseline training")
    parser.add_argument("--bundle", required=True, help="Existing model bundle path to update")
    parser.add_argument("--output-report", required=True, help="JSON report output path")
    parser.add_argument("--output-bundle", help="Optional tuned bundle output path")
    parser.add_argument("--config", help="Optional config.json path for model_sha256 update")
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--algorithm", choices=["extra_trees", "xgboost", "lightgbm"], default="extra_trees")
    parser.add_argument("--holdout-families", nargs="+", help="Optional explicit LOAFO family list")
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--target-fpr", type=float, default=0.05)
    parser.add_argument("--target-unknown-detection-rate", type=float, default=0.80)
    parser.add_argument("--max-benign-rows", type=int, default=250_000)
    parser.add_argument("--max-attack-family-rows", type=int, default=80_000)
    parser.add_argument("--max-baseline-rows", type=int, default=250_000)
    parser.add_argument("--max-eval-benign-rows", type=int, default=250_000)
    parser.add_argument("--max-eval-attack-rows-per-family", type=int, default=80_000)
    parser.add_argument("--random-state", type=int, default=42)
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    args = _build_arg_parser().parse_args()
    report = evaluate_loafo(args)
    LOGGER.info("LOAFO evaluation complete: %s", json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
