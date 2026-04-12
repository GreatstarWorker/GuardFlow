from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Sequence

import numpy as np

from eval_framework import _load_bundle
from infilteration_submodel_experiment import (
    _normalize_family,
    _sample_benign_infilteration_training_data,
)
from train_model import (
    IdentityScaler,
    ModelBundle,
    SigmoidCalibrator,
    _collect_scores_labels_and_families,
    _fit_sigmoid_calibrator,
    _fit_tree_model_for_algorithm,
    _iter_dataset_chunks_with_raw_labels,
    _predict_engine2_anomaly_scores,
    _predict_positive_scores,
)


def _prepare_pickle_compat() -> None:
    main_module = sys.modules.get("__main__")
    if main_module is None:
        return
    if not hasattr(main_module, "ModelBundle"):
        setattr(main_module, "ModelBundle", ModelBundle)
    if not hasattr(main_module, "SigmoidCalibrator"):
        setattr(main_module, "SigmoidCalibrator", SigmoidCalibrator)
    if not hasattr(main_module, "IdentityScaler"):
        setattr(main_module, "IdentityScaler", IdentityScaler)


def _load_engine1_scores_with_features(
    bundle: Any,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    feature_parts: list[np.ndarray] = []
    label_parts: list[np.ndarray] = []
    raw_label_parts: list[np.ndarray] = []

    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        feature_parts.append(features)
        label_parts.append(labels)
        raw_label_parts.append(np.array([_normalize_family(label) for label in raw_labels], dtype=object))

    if not feature_parts:
        raise ValueError("no samples found for linkage evaluation")

    features = np.vstack(feature_parts)
    labels = np.concatenate(label_parts)
    raw_labels = np.concatenate(raw_label_parts)
    raw_scores = _predict_positive_scores(bundle.engine1_model, bundle.scaler.transform(features))
    if bundle.engine1_calibrator is not None:
        scores = bundle.engine1_calibrator.transform(raw_scores)
    else:
        scores = raw_scores
    return features, scores, labels, raw_labels


def _load_specialist_scores(
    model: Any,
    scaler: IdentityScaler,
    calibrator: Any | None,
    features: np.ndarray,
) -> np.ndarray:
    scores = _predict_positive_scores(model, scaler.transform(features))
    if calibrator is not None:
        scores = calibrator.transform(scores)
    return scores


def _select_routed_specialist_threshold(
    scores: np.ndarray,
    raw_labels: np.ndarray,
    target_routed_benign_fpr: float,
) -> float:
    benign_mask = raw_labels == "Benign"
    infil_mask = raw_labels == "Infilteration"
    if not benign_mask.any() or not infil_mask.any():
        raise ValueError("routed threshold selection requires both benign and infilteration samples")

    candidates = np.unique(scores[np.isfinite(scores)])
    candidates = np.sort(candidates)
    if candidates.size == 0:
        return 0.5

    best: tuple[float, float, float] | None = None
    fallback: tuple[float, float, float] | None = None
    for threshold in candidates[::-1]:
        benign_fpr = float(np.mean(scores[benign_mask] >= threshold))
        infil_fnr = float(np.mean(scores[infil_mask] < threshold))
        if benign_fpr <= target_routed_benign_fpr:
            candidate = (infil_fnr, benign_fpr, float(threshold))
            if best is None or candidate < best:
                best = candidate
        candidate = (benign_fpr, infil_fnr, float(threshold))
        if fallback is None or candidate < fallback:
            fallback = candidate

    if best is not None:
        return best[2]
    assert fallback is not None
    return fallback[2]


def _select_candidate_mask(
    engine1_scores: np.ndarray,
    low_threshold: float,
    engine2_scores: np.ndarray | None,
    engine2_threshold: float | None,
    specialist_scope: str,
) -> np.ndarray:
    routed_mask = engine1_scores < low_threshold
    if specialist_scope == "all_routed":
        return routed_mask
    if specialist_scope == "engine2_missed_only":
        if engine2_scores is None or engine2_threshold is None:
            return routed_mask
        engine2_alert_mask = routed_mask & (engine2_scores > engine2_threshold)
        return routed_mask & ~engine2_alert_mask
    raise ValueError(f"unknown specialist_scope: {specialist_scope}")


def _family_rate(mask: np.ndarray, predicate: np.ndarray) -> float | None:
    if not np.any(mask):
        return None
    return float(np.mean(predicate[mask]))


def _build_linkage_metrics(
    raw_labels: np.ndarray,
    engine1_scores: np.ndarray,
    high_threshold: float,
    low_threshold: float,
    engine2_scores: np.ndarray | None,
    engine2_threshold: float | None,
    specialist_scores: np.ndarray,
    specialist_threshold: float,
    specialist_scope: str,
) -> dict[str, Any]:
    benign_mask = raw_labels == "Benign"
    infil_mask = raw_labels == "Infilteration"
    bot_mask = raw_labels == "Bot"

    engine1_block_mask = engine1_scores >= high_threshold
    engine1_alert_mask = engine1_scores >= low_threshold
    routed_mask = engine1_scores < low_threshold

    if engine2_scores is not None and engine2_threshold is not None:
        engine2_alert_mask = routed_mask & (engine2_scores > engine2_threshold)
    else:
        engine2_alert_mask = np.zeros_like(engine1_scores, dtype=bool)

    specialist_candidate_mask = _select_candidate_mask(
        engine1_scores,
        low_threshold,
        engine2_scores,
        engine2_threshold,
        specialist_scope,
    )
    specialist_alert_mask = specialist_candidate_mask & (specialist_scores >= specialist_threshold)
    baseline_final_mask = engine1_alert_mask | engine2_alert_mask
    linked_final_mask = baseline_final_mask | specialist_alert_mask

    baseline_known_fnr = _family_rate(infil_mask, ~baseline_final_mask)
    linked_known_fnr = _family_rate(infil_mask, ~linked_final_mask)
    baseline_alert_fpr = _family_rate(benign_mask, baseline_final_mask)
    linked_alert_fpr = _family_rate(benign_mask, linked_final_mask)

    improvement = None if baseline_known_fnr is None or linked_known_fnr is None else baseline_known_fnr - linked_known_fnr
    alert_delta = None if baseline_alert_fpr is None or linked_alert_fpr is None else linked_alert_fpr - baseline_alert_fpr

    routed_benign_mask = routed_mask & benign_mask
    routed_infil_mask = routed_mask & infil_mask
    routed_bot_mask = routed_mask & bot_mask

    return {
        "engine1_block_fpr": _family_rate(benign_mask, engine1_block_mask),
        "baseline_end_to_end_known_attack_fnr": baseline_known_fnr,
        "linked_end_to_end_known_attack_fnr": linked_known_fnr,
        "known_attack_fnr_improvement": improvement,
        "baseline_end_to_end_alert_fpr": baseline_alert_fpr,
        "linked_end_to_end_alert_fpr": linked_alert_fpr,
        "alert_fpr_delta": alert_delta,
        "routed_total_rate": _family_rate(np.ones_like(routed_mask, dtype=bool), routed_mask),
        "routed_benign_rate": _family_rate(benign_mask, routed_mask),
        "routed_infilteration_rate": _family_rate(infil_mask, routed_mask),
        "routed_bot_rate": _family_rate(bot_mask, routed_mask),
        "specialist_scope": specialist_scope,
        "specialist_candidate_rate": _family_rate(np.ones_like(routed_mask, dtype=bool), specialist_candidate_mask),
        "specialist_candidate_benign_rate": _family_rate(benign_mask, specialist_candidate_mask),
        "specialist_candidate_infilteration_rate": _family_rate(infil_mask, specialist_candidate_mask),
        "specialist_candidate_bot_rate": _family_rate(bot_mask, specialist_candidate_mask),
        "routed_specialist_benign_alert_rate": _family_rate(routed_benign_mask, specialist_alert_mask),
        "routed_specialist_infilteration_detection_rate": _family_rate(routed_infil_mask, specialist_alert_mask),
        "routed_specialist_bot_alert_rate": _family_rate(routed_bot_mask, specialist_alert_mask),
        "engine2_routed_benign_alert_rate": _family_rate(routed_benign_mask, engine2_alert_mask),
        "engine2_routed_infilteration_detection_rate": _family_rate(routed_infil_mask, engine2_alert_mask),
        "engine2_routed_bot_alert_rate": _family_rate(routed_bot_mask, engine2_alert_mask),
        "baseline_bot_alert_rate": _family_rate(bot_mask, baseline_final_mask),
        "linked_bot_alert_rate": _family_rate(bot_mask, linked_final_mask),
    }


def run_linkage_experiment(args: argparse.Namespace) -> dict[str, Any]:
    _prepare_pickle_compat()
    engine1_bundle = _load_bundle(Path(args.engine1_bundle))
    thresholds = getattr(engine1_bundle, "thresholds", {})
    high_threshold = float(thresholds["engine1_high_threshold"])
    low_threshold = float(thresholds["engine1_low_threshold"])
    engine2_threshold = thresholds.get("engine2_anomaly_threshold")

    train_paths = [Path(path) for path in args.train_data]
    validation_high_paths = [Path(path) for path in args.validation_high_data]
    validation_low_paths = [Path(path) for path in args.validation_low_data]
    test_paths = [Path(path) for path in args.test_data]

    specialist_features, specialist_labels, specialist_raw_labels, family_counts = _sample_benign_infilteration_training_data(
        train_paths,
        args.label_column,
        args.chunksize,
        args.max_benign_rows,
        args.max_infilteration_rows,
        args.random_state,
    )
    specialist_scaler = IdentityScaler()
    specialist_model = _fit_tree_model_for_algorithm(
        args.algorithm,
        specialist_features,
        specialist_labels,
        specialist_raw_labels,
        args.random_state,
    )

    validation_scores, validation_labels, _ = _collect_scores_labels_and_families(
        specialist_model,
        specialist_scaler,
        validation_high_paths + validation_low_paths,
        args.label_column,
        args.chunksize,
    )
    specialist_calibrator = _fit_sigmoid_calibrator(validation_scores, validation_labels, args.random_state)

    validation_low_features, validation_low_engine1_scores, _, validation_low_raw_labels = _load_engine1_scores_with_features(
        engine1_bundle,
        validation_low_paths,
        args.label_column,
        args.chunksize,
    )
    validation_low_specialist_scores_all = _load_specialist_scores(
        specialist_model,
        specialist_scaler,
        specialist_calibrator,
        validation_low_features,
    )

    test_features, test_engine1_scores, _, test_raw_labels = _load_engine1_scores_with_features(
        engine1_bundle,
        test_paths,
        args.label_column,
        args.chunksize,
    )
    test_specialist_scores = _load_specialist_scores(
        specialist_model,
        specialist_scaler,
        specialist_calibrator,
        test_features,
    )

    test_engine2_scores = None
    if getattr(engine1_bundle, "engine2_model", None) is not None and getattr(engine1_bundle, "engine2_scaler", None) is not None:
        test_engine2_scores = _predict_engine2_anomaly_scores(
            engine1_bundle.engine2_model,
            engine1_bundle.engine2_scaler,
            test_features,
        )

    validation_engine2_scores = None
    if test_engine2_scores is not None:
        validation_engine2_scores = _predict_engine2_anomaly_scores(
            engine1_bundle.engine2_model,
            engine1_bundle.engine2_scaler,
            validation_low_features,
        )

    threshold_by_scope: dict[str, float] = {}
    for scope in ("all_routed", "engine2_missed_only"):
        candidate_mask = _select_candidate_mask(
            validation_low_engine1_scores,
            low_threshold,
            validation_engine2_scores,
            engine2_threshold,
            scope,
        )
        if not np.any(candidate_mask):
            if scope == "engine2_missed_only" and "all_routed" in threshold_by_scope:
                threshold_by_scope[scope] = threshold_by_scope["all_routed"]
                continue
            raise ValueError(f"validation_low does not contain any specialist candidates for scope {scope}")
        threshold_by_scope[scope] = _select_routed_specialist_threshold(
            validation_low_specialist_scores_all[candidate_mask],
            validation_low_raw_labels[candidate_mask],
            args.target_routed_benign_fpr,
        )

    validation_metrics_all = _build_linkage_metrics(
        validation_low_raw_labels,
        validation_low_engine1_scores,
        high_threshold,
        low_threshold,
        validation_engine2_scores,
        engine2_threshold,
        validation_low_specialist_scores_all,
        threshold_by_scope["all_routed"],
        "all_routed",
    )
    validation_metrics_engine2_missed = _build_linkage_metrics(
        validation_low_raw_labels,
        validation_low_engine1_scores,
        high_threshold,
        low_threshold,
        validation_engine2_scores,
        engine2_threshold,
        validation_low_specialist_scores_all,
        threshold_by_scope["engine2_missed_only"],
        "engine2_missed_only",
    )
    test_metrics_all = _build_linkage_metrics(
        test_raw_labels,
        test_engine1_scores,
        high_threshold,
        low_threshold,
        test_engine2_scores,
        engine2_threshold,
        test_specialist_scores,
        threshold_by_scope["all_routed"],
        "all_routed",
    )
    test_metrics_engine2_missed = _build_linkage_metrics(
        test_raw_labels,
        test_engine1_scores,
        high_threshold,
        low_threshold,
        test_engine2_scores,
        engine2_threshold,
        test_specialist_scores,
        threshold_by_scope["engine2_missed_only"],
        "engine2_missed_only",
    )

    decision_source = test_metrics_engine2_missed if args.specialist_scope == "engine2_missed_only" else test_metrics_all
    improvement = decision_source["known_attack_fnr_improvement"]
    alert_delta = decision_source["alert_fpr_delta"]
    conditional_go = bool(
        improvement is not None
        and improvement >= args.min_known_attack_fnr_improvement
        and alert_delta is not None
        and alert_delta <= args.max_alert_fpr_delta
    )

    report = {
        "summary": {
            "engine1_bundle": str(args.engine1_bundle),
            "algorithm": args.algorithm,
            "engine1_thresholds": {
                "engine1_high_threshold": high_threshold,
                "engine1_low_threshold": low_threshold,
                "engine2_anomaly_threshold": engine2_threshold,
            },
            "specialist_thresholds": {scope: float(value) for scope, value in threshold_by_scope.items()},
            "train_benign_rows": int(np.sum(specialist_labels == 0)),
            "train_infilteration_rows": int(np.sum(specialist_labels == 1)),
            "family_counts": {family: int(count) for family, count in family_counts.items()},
        },
        "validation_low_all_routed": validation_metrics_all,
        "validation_low_engine2_missed_only": validation_metrics_engine2_missed,
        "test_full_all_routed": test_metrics_all,
        "test_full_engine2_missed_only": test_metrics_engine2_missed,
        "decision": {
            "specialist_scope": args.specialist_scope,
            "conditional_go": conditional_go,
            "min_known_attack_fnr_improvement": float(args.min_known_attack_fnr_improvement),
            "max_alert_fpr_delta": float(args.max_alert_fpr_delta),
        },
    }

    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate an Infilteration specialist as a routed secondary judge behind an existing Engine1 bundle")
    parser.add_argument("--engine1-bundle", required=True)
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
    parser.add_argument("--target-routed-benign-fpr", type=float, default=0.20)
    parser.add_argument("--min-known-attack-fnr-improvement", type=float, default=0.005)
    parser.add_argument("--max-alert-fpr-delta", type=float, default=0.02)
    parser.add_argument("--specialist-scope", choices=["all_routed", "engine2_missed_only"], default="engine2_missed_only")
    parser.add_argument("--output-json")
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    report = run_linkage_experiment(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
