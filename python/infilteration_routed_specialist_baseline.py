from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from eval_framework import _load_bundle
from infilteration_routed_linkage_eval import (
    _build_linkage_metrics,
    _load_engine1_scores_with_features,
    _load_specialist_scores,
    _prepare_pickle_compat,
    _select_routed_specialist_threshold,
)
from infilteration_submodel_experiment import _normalize_family, _sample_benign_infilteration_training_data
from train_model import (
    IdentityScaler,
    FEATURE_KEYS,
    _build_feature_frame,
    _collect_scores_labels_and_families,
    _fit_sigmoid_calibrator,
    _fit_tree_model_for_algorithm,
    _predict_engine2_anomaly_scores,
)


def _load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_raw_labels(raw_labels: np.ndarray) -> np.ndarray:
    return np.array([_normalize_family(label) for label in raw_labels], dtype=object)


def _sample_routed_training_data(
    path: Path,
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_infilteration_rows: int,
    max_spillover_negative_rows: int,
    random_state: int,
    benign_sampling_strategy: str,
    hard_negative_ratio: float,
    include_spillover_attack_negatives: bool,
    infilteration_oversample_factor: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, Counter[str]]:
    rng = np.random.default_rng(random_state)
    infil_parts: list[np.ndarray] = []
    infil_count = 0
    benign_random_parts: list[np.ndarray] = []
    benign_random_count = 0
    hard_benign_pool: list[np.ndarray] = []
    spillover_parts: list[np.ndarray] = []
    spillover_count = 0
    family_counts: Counter[str] = Counter()

    hard_benign_target = 0
    if benign_sampling_strategy == "engine1_topk":
        hard_benign_target = max_benign_rows
    elif benign_sampling_strategy == "mixed_hard_negative":
        hard_benign_target = min(max_benign_rows, max(1, int(max_benign_rows * hard_negative_ratio)))
    random_benign_target = max_benign_rows - hard_benign_target

    requested_cols = {
        label_column,
        "engine1_score",
        "normalized_family",
        *[
            source
            for source in (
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
                "Protocol",
                "Dst Port",
                "Init Fwd Win Byts",
                "Init Bwd Win Byts",
            )
        ],
    }
    available_cols = set(pd.read_csv(path, nrows=0).columns.tolist())
    usecols = sorted(requested_cols & available_cols)

    for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
        normalized_family = (
            chunk["normalized_family"].astype(str).map(_normalize_family)
            if "normalized_family" in chunk.columns
            else chunk[label_column].astype(str).map(_normalize_family)
        )
        frame = chunk.copy()
        frame["normalized_family"] = normalized_family

        infil_mask = frame["normalized_family"] == "Infilteration"
        if infil_count < max_infilteration_rows and infil_mask.any():
            infil_frame = frame.loc[infil_mask]
            remaining = max_infilteration_rows - infil_count
            if infil_frame.shape[0] > remaining:
                infil_frame = infil_frame.sample(n=remaining, random_state=random_state)
            infil_features = _build_feature_frame(infil_frame, FEATURE_KEYS).to_numpy(dtype=np.float64)
            infil_parts.append(infil_features)
            infil_count += infil_features.shape[0]
            family_counts["Infilteration"] += infil_features.shape[0]

        benign_mask = frame["normalized_family"] == "Benign"
        if benign_mask.any():
            benign_frame = frame.loc[benign_mask].copy()

            if hard_benign_target > 0 and "engine1_score" in benign_frame.columns:
                hard_count = min(hard_benign_target, benign_frame.shape[0])
                hard_candidates = benign_frame.nlargest(hard_count, columns="engine1_score")
                hard_features = _build_feature_frame(hard_candidates, FEATURE_KEYS).to_numpy(dtype=np.float64)
                hard_scores = hard_candidates["engine1_score"].to_numpy(dtype=np.float64)
                hard_benign_pool.append(np.column_stack([hard_scores, hard_features]))

            fallback_random_target = random_benign_target
            if hard_benign_target > 0 and "engine1_score" not in benign_frame.columns:
                fallback_random_target += hard_benign_target
            if fallback_random_target > 0 and benign_random_count < fallback_random_target:
                remaining = fallback_random_target - benign_random_count
                sampled = benign_frame
                if sampled.shape[0] > remaining:
                    sampled = sampled.sample(n=remaining, random_state=int(rng.integers(0, 1_000_000_000)))
                sampled_features = _build_feature_frame(sampled, FEATURE_KEYS).to_numpy(dtype=np.float64)
                benign_random_parts.append(sampled_features)
                benign_random_count += sampled_features.shape[0]

        if include_spillover_attack_negatives and max_spillover_negative_rows > 0:
            spillover_mask = ~frame["normalized_family"].isin(["Benign", "Infilteration"])
            if spillover_mask.any() and spillover_count < max_spillover_negative_rows:
                spillover_frame = frame.loc[spillover_mask].copy()
                remaining = max_spillover_negative_rows - spillover_count
                if spillover_frame.shape[0] > remaining:
                    if "engine1_score" in spillover_frame.columns:
                        spillover_frame = spillover_frame.nlargest(remaining, columns="engine1_score")
                    else:
                        spillover_frame = spillover_frame.sample(
                            n=remaining,
                            random_state=int(rng.integers(0, 1_000_000_000)),
                        )
                spillover_features = _build_feature_frame(spillover_frame, FEATURE_KEYS).to_numpy(dtype=np.float64)
                spillover_parts.append(spillover_features)
                spillover_count += spillover_features.shape[0]
                for family, count in spillover_frame["normalized_family"].astype(str).value_counts().items():
                    family_counts[str(family)] += int(count)

    if not infil_parts:
        raise ValueError("failed to collect routed infilteration training samples")

    benign_parts: list[np.ndarray] = []
    selected_hard_benign_rows = 0
    if hard_benign_pool:
        hard_benign = np.vstack(hard_benign_pool)
        order = np.argsort(hard_benign[:, 0])[::-1]
        selected = hard_benign[order[:hard_benign_target], 1:]
        benign_parts.append(selected)
        selected_hard_benign_rows = int(selected.shape[0])
    if benign_random_parts:
        benign_parts.append(np.vstack(benign_random_parts))
    if spillover_parts:
        benign_parts.append(np.vstack(spillover_parts))

    if not benign_parts:
        raise ValueError("failed to collect routed benign training samples")

    benign = np.vstack(benign_parts)
    infiltration = np.vstack(infil_parts)
    oversample_factor = max(float(infilteration_oversample_factor), 1.0)
    if oversample_factor > 1.0:
        base_rows = infiltration.shape[0]
        target_rows = int(np.floor(base_rows * oversample_factor))
        extra_rows = max(target_rows - base_rows, 0)
        if extra_rows > 0:
            extra_indices = rng.choice(base_rows, size=extra_rows, replace=True)
            infiltration = np.vstack([infiltration, infiltration[extra_indices]])
        family_counts["Infilteration"] = int(infiltration.shape[0])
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
    family_counts["Benign"] = int(benign.shape[0])
    family_counts["selected_hard_benign_rows"] = selected_hard_benign_rows
    return features[permutation], labels[permutation], raw_labels[permutation], family_counts


def _load_specialist_scores_and_labels(
    model: Any,
    scaler: IdentityScaler,
    calibrator: Any | None,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray]:
    scores, _, raw_labels = _collect_scores_labels_and_families(
        model,
        scaler,
        paths,
        label_column,
        chunksize,
    )
    normalized = _normalize_raw_labels(raw_labels)
    if calibrator is not None:
        scores = calibrator.transform(scores)
    return scores, normalized


def _build_benign_infilteration_calibrator(
    model: Any,
    scaler: IdentityScaler,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    random_state: int,
) -> Any | None:
    scores, raw_labels = _load_specialist_scores_and_labels(model, scaler, None, paths, label_column, chunksize)
    mask = np.isin(raw_labels, ["Benign", "Infilteration"])
    if np.sum(mask) == 0 or np.unique(raw_labels[mask]).size < 2:
        return None
    labels = (raw_labels[mask] == "Infilteration").astype(np.int8)
    return _fit_sigmoid_calibrator(scores[mask], labels, random_state)


def _build_routed_ranking_metrics(scores: np.ndarray, raw_labels: np.ndarray, threshold: float) -> dict[str, Any]:
    benign_mask = raw_labels == "Benign"
    infil_mask = raw_labels == "Infilteration"
    bot_mask = raw_labels == "Bot"
    ranking_mask = benign_mask | infil_mask

    roc_auc = None
    average_precision = None
    if np.unique(raw_labels[ranking_mask]).size == 2:
        y_true = (raw_labels[ranking_mask] == "Infilteration").astype(np.int8)
        roc_auc = float(roc_auc_score(y_true, scores[ranking_mask]))
        average_precision = float(average_precision_score(y_true, scores[ranking_mask]))

    alert_mask = scores >= threshold
    return {
        "roc_auc": roc_auc,
        "average_precision": average_precision,
        "benign_alert_rate": None if not np.any(benign_mask) else float(np.mean(alert_mask[benign_mask])),
        "infilteration_detection_rate": None if not np.any(infil_mask) else float(np.mean(alert_mask[infil_mask])),
        "bot_alert_rate": None if not np.any(bot_mask) else float(np.mean(alert_mask[bot_mask])),
    }


def run_routed_specialist_baseline(args: argparse.Namespace) -> dict[str, Any]:
    manifest = _load_manifest(Path(args.manifest))
    _prepare_pickle_compat()
    engine1_bundle = _load_bundle(Path(args.engine1_bundle or manifest["inputs"]["engine1_bundle"]))

    train_paths = [Path(manifest["outputs"]["train_routed"]["path"])]
    validation_routed_paths = [Path(manifest["outputs"]["validation_low_routed"]["path"])]
    test_routed_paths = [Path(manifest["outputs"]["test_routed"]["path"])]
    validation_low_paths = [Path(path) for path in manifest["inputs"]["validation_low_data"]]
    test_paths = [Path(path) for path in manifest["inputs"]["test_data"]]

    if args.benign_sampling_strategy == "none":
        specialist_features, specialist_labels, specialist_raw_labels, family_counts = _sample_benign_infilteration_training_data(
            train_paths,
            args.label_column,
            args.chunksize,
            args.max_benign_rows,
            args.max_infilteration_rows,
            args.random_state,
        )
    else:
        specialist_features, specialist_labels, specialist_raw_labels, family_counts = _sample_routed_training_data(
            train_paths[0],
            args.label_column,
            args.chunksize,
            args.max_benign_rows,
            args.max_infilteration_rows,
            args.max_spillover_negative_rows,
            args.random_state,
            args.benign_sampling_strategy,
            args.hard_negative_ratio,
            args.include_spillover_attack_negatives,
            args.infilteration_oversample_factor,
        )
    specialist_scaler = IdentityScaler()
    specialist_model = _fit_tree_model_for_algorithm(
        args.algorithm,
        specialist_features,
        specialist_labels,
        specialist_raw_labels,
        args.random_state,
        family_counts=family_counts,
        attack_weighting_strategy=args.attack_weighting_strategy,
        target_attack_family="Infilteration",
        target_attack_family_weight=args.target_attack_family_weight,
    )
    specialist_calibrator = _build_benign_infilteration_calibrator(
        specialist_model,
        specialist_scaler,
        validation_routed_paths,
        args.label_column,
        args.chunksize,
        args.random_state,
    )

    validation_routed_scores, validation_routed_labels = _load_specialist_scores_and_labels(
        specialist_model,
        specialist_scaler,
        specialist_calibrator,
        validation_routed_paths,
        args.label_column,
        args.chunksize,
    )
    threshold_mask = np.isin(validation_routed_labels, ["Benign", "Infilteration"])
    specialist_threshold = _select_routed_specialist_threshold(
        validation_routed_scores[threshold_mask],
        validation_routed_labels[threshold_mask],
        args.target_routed_benign_fpr,
    )

    test_routed_scores, test_routed_labels = _load_specialist_scores_and_labels(
        specialist_model,
        specialist_scaler,
        specialist_calibrator,
        test_routed_paths,
        args.label_column,
        args.chunksize,
    )

    thresholds = getattr(engine1_bundle, "thresholds", {})
    high_threshold = float(thresholds["engine1_high_threshold"])
    low_threshold = float(thresholds["engine1_low_threshold"])
    engine2_threshold = thresholds.get("engine2_anomaly_threshold")

    validation_low_features, validation_low_engine1_scores, _, validation_low_raw_labels = _load_engine1_scores_with_features(
        engine1_bundle,
        validation_low_paths,
        args.label_column,
        args.chunksize,
    )
    validation_low_specialist_scores = _load_specialist_scores(
        specialist_model,
        specialist_scaler,
        specialist_calibrator,
        validation_low_features,
    )
    validation_engine2_scores = None
    if getattr(engine1_bundle, "engine2_model", None) is not None and getattr(engine1_bundle, "engine2_scaler", None) is not None:
        validation_engine2_scores = _predict_engine2_anomaly_scores(
            engine1_bundle.engine2_model,
            engine1_bundle.engine2_scaler,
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
    if validation_engine2_scores is not None:
        test_engine2_scores = _predict_engine2_anomaly_scores(
            engine1_bundle.engine2_model,
            engine1_bundle.engine2_scaler,
            test_features,
        )

    report = {
        "summary": {
            "manifest": str(args.manifest),
            "engine1_bundle": str(args.engine1_bundle or manifest["inputs"]["engine1_bundle"]),
            "algorithm": args.algorithm,
            "benign_sampling_strategy": args.benign_sampling_strategy,
            "hard_negative_ratio": float(args.hard_negative_ratio),
            "include_spillover_attack_negatives": bool(args.include_spillover_attack_negatives),
            "max_spillover_negative_rows": int(args.max_spillover_negative_rows),
            "infilteration_oversample_factor": float(args.infilteration_oversample_factor),
            "attack_weighting_strategy": args.attack_weighting_strategy,
            "target_attack_family_weight": float(args.target_attack_family_weight),
            "specialist_threshold": float(specialist_threshold),
            "engine1_thresholds": {
                "engine1_high_threshold": high_threshold,
                "engine1_low_threshold": low_threshold,
                "engine2_anomaly_threshold": engine2_threshold,
            },
            "train_benign_rows": int(np.sum(specialist_labels == 0)),
            "train_infilteration_rows": int(np.sum(specialist_labels == 1)),
            "family_counts": {family: int(count) for family, count in family_counts.items()},
        },
        "validation_routed": _build_routed_ranking_metrics(
            validation_routed_scores,
            validation_routed_labels,
            specialist_threshold,
        ),
        "test_routed": _build_routed_ranking_metrics(
            test_routed_scores,
            test_routed_labels,
            specialist_threshold,
        ),
        "validation_low_linked": _build_linkage_metrics(
            validation_low_raw_labels,
            validation_low_engine1_scores,
            high_threshold,
            low_threshold,
            validation_engine2_scores,
            engine2_threshold,
            validation_low_specialist_scores,
            specialist_threshold,
            "all_routed",
        ),
        "test_full_linked": _build_linkage_metrics(
            test_raw_labels,
            test_engine1_scores,
            high_threshold,
            low_threshold,
            test_engine2_scores,
            engine2_threshold,
            test_specialist_scores,
            specialist_threshold,
            "all_routed",
        ),
    }
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train the routed-subspace Infilteration specialist baseline from a routed manifest")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--engine1-bundle")
    parser.add_argument("--label-column", default="Label")
    parser.add_argument("--algorithm", choices=["xgboost", "lightgbm", "extra_trees"], default="xgboost")
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--max-benign-rows", type=int, default=250_000)
    parser.add_argument("--max-infilteration-rows", type=int, default=80_000)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--target-routed-benign-fpr", type=float, default=0.20)
    parser.add_argument(
        "--benign-sampling-strategy",
        choices=["none", "engine1_topk", "mixed_hard_negative"],
        default="none",
    )
    parser.add_argument("--hard-negative-ratio", type=float, default=0.8)
    parser.add_argument("--include-spillover-attack-negatives", action="store_true")
    parser.add_argument("--max-spillover-negative-rows", type=int, default=0)
    parser.add_argument("--infilteration-oversample-factor", type=float, default=1.0)
    parser.add_argument(
        "--attack-weighting-strategy",
        choices=["none", "target_family_boost"],
        default="none",
    )
    parser.add_argument("--target-attack-family-weight", type=float, default=1.0)
    parser.add_argument("--output-json")
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    report = run_routed_specialist_baseline(args)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
