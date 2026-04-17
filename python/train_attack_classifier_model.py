from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier

from train_model import FEATURE_KEYS, _build_feature_frame, _normalize_columns, _source_columns

try:
    from xgboost import XGBClassifier
except Exception:  # pragma: no cover - optional dependency
    XGBClassifier = None


@dataclass(frozen=True)
class ThresholdSelectionResult:
    threshold: float
    supported_family_top1_accuracy: float
    high_confidence_coverage: float
    ood_attack_false_family_rate: float
    supported_effective_accuracy: float


def _load_supported_split(
    path: Path,
    max_rows_per_class: int | None = None,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    usecols = [*_source_columns("Label"), "attack_type"]
    frame = pd.read_csv(path, usecols=usecols, low_memory=False)
    frame = _normalize_columns(frame)
    if max_rows_per_class is not None:
        sampled_parts: list[pd.DataFrame] = []
        for attack_type, part in frame.groupby("attack_type", sort=True):
            if len(part) > max_rows_per_class:
                part = part.sample(n=max_rows_per_class, random_state=42)
            sampled_parts.append(part)
        frame = pd.concat(sampled_parts, ignore_index=True)
    feature_matrix = _build_feature_frame(frame, FEATURE_KEYS).to_numpy(dtype=np.float64)
    labels = frame["attack_type"].astype(str).to_numpy(dtype=object)
    classes = sorted(frame["attack_type"].astype(str).unique().tolist())
    return feature_matrix, labels, classes


def _load_ood_split(path: Path, known_attack_only: bool) -> tuple[np.ndarray, np.ndarray]:
    usecols = [*_source_columns("Label"), "engine1_known_attack_candidate"]
    frame = pd.read_csv(path, usecols=usecols, low_memory=False)
    frame = _normalize_columns(frame)
    if known_attack_only:
        mask = frame["engine1_known_attack_candidate"].astype(bool)
        frame = frame.loc[mask].copy()
    feature_matrix = _build_feature_frame(frame, FEATURE_KEYS).to_numpy(dtype=np.float64)
    labels = frame["Label"].astype(str).to_numpy(dtype=object)
    return feature_matrix, labels


def _build_model(algorithm: str, num_classes: int, random_state: int) -> Any:
    if algorithm == "xgboost":
        if XGBClassifier is None:
            raise RuntimeError("xgboost is not installed in the active environment")
        return XGBClassifier(
            n_estimators=300,
            max_depth=8,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="multi:softprob",
            num_class=num_classes,
            eval_metric="mlogloss",
            tree_method="hist",
            random_state=random_state,
            n_jobs=0,
        )
    if algorithm == "extra_trees":
        return ExtraTreesClassifier(
            n_estimators=600,
            max_depth=None,
            min_samples_leaf=2,
            max_features="sqrt",
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=-1,
        )
    raise ValueError(f"unsupported algorithm: {algorithm}")


def _encode_labels(labels: np.ndarray, classes: list[str]) -> np.ndarray:
    mapping = {label: index for index, label in enumerate(classes)}
    return np.array([mapping[str(label)] for label in labels], dtype=np.int32)


def _evaluate_threshold(probabilities: np.ndarray, encoded_labels: np.ndarray, threshold: float) -> tuple[float, float, float]:
    if probabilities.size == 0:
        return 0.0, 0.0, 0.0
    predicted = np.argmax(probabilities, axis=1)
    confidence = np.max(probabilities, axis=1)
    accepted = confidence >= threshold
    coverage = float(np.mean(accepted))
    if not np.any(accepted):
        return 0.0, coverage, 0.0
    accepted_accuracy = float(np.mean(predicted[accepted] == encoded_labels[accepted]))
    effective_accuracy = float(np.mean((predicted == encoded_labels) & accepted))
    return accepted_accuracy, coverage, effective_accuracy


def _evaluate_ood_false_family_rate(probabilities: np.ndarray, threshold: float) -> float:
    if probabilities.size == 0:
        return 0.0
    confidence = np.max(probabilities, axis=1)
    return float(np.mean(confidence >= threshold))


def _select_threshold(
    supported_probabilities: np.ndarray,
    supported_labels: np.ndarray,
    ood_probabilities: np.ndarray,
    target_accuracy: float,
    max_ood_false_family_rate: float,
) -> ThresholdSelectionResult:
    confidence_values = np.concatenate(
        [
            np.max(supported_probabilities, axis=1) if supported_probabilities.size else np.array([], dtype=np.float64),
            np.max(ood_probabilities, axis=1) if ood_probabilities.size else np.array([], dtype=np.float64),
            np.linspace(0.50, 0.99, 100),
        ]
    )
    candidates = np.unique(np.clip(confidence_values, 0.0, 1.0))
    candidates.sort()

    acceptable: list[ThresholdSelectionResult] = []
    fallback: list[ThresholdSelectionResult] = []
    for threshold in candidates:
        supported_accuracy, coverage, effective_accuracy = _evaluate_threshold(
            supported_probabilities,
            supported_labels,
            float(threshold),
        )
        ood_false_family_rate = _evaluate_ood_false_family_rate(ood_probabilities, float(threshold))
        result = ThresholdSelectionResult(
            threshold=float(threshold),
            supported_family_top1_accuracy=supported_accuracy,
            high_confidence_coverage=coverage,
            ood_attack_false_family_rate=ood_false_family_rate,
            supported_effective_accuracy=effective_accuracy,
        )
        if supported_accuracy >= target_accuracy and ood_false_family_rate <= max_ood_false_family_rate:
            acceptable.append(result)
        fallback.append(result)

    if acceptable:
        acceptable.sort(
            key=lambda item: (
                item.high_confidence_coverage,
                item.supported_family_top1_accuracy,
                -item.ood_attack_false_family_rate,
                item.supported_effective_accuracy,
            ),
            reverse=True,
        )
        return acceptable[0]

    fallback.sort(
        key=lambda item: (
            -item.ood_attack_false_family_rate,
            item.supported_family_top1_accuracy,
            item.high_confidence_coverage,
            item.supported_effective_accuracy,
        ),
        reverse=True,
    )
    return fallback[0]


def _label_mapping(classes: list[str]) -> dict[str, str]:
    return {str(index): label for index, label in enumerate(classes)}


def train_attack_classifier(args: argparse.Namespace) -> dict[str, Any]:
    train_x, train_labels, classes = _load_supported_split(Path(args.train_data), args.max_train_rows_per_class)
    validation_x, validation_labels, _ = _load_supported_split(Path(args.validation_data), None)
    test_x, test_labels, _ = _load_supported_split(Path(args.test_data), None)
    ood_validation_x, ood_validation_labels = _load_ood_split(Path(args.ood_validation_data), args.ood_known_attack_only)
    ood_test_x, ood_test_labels = _load_ood_split(Path(args.ood_test_data), args.ood_known_attack_only)

    encoded_train = _encode_labels(train_labels, classes)
    encoded_validation = _encode_labels(validation_labels, classes)
    encoded_test = _encode_labels(test_labels, classes)

    model = _build_model(args.algorithm, len(classes), args.random_state)
    model.fit(train_x, encoded_train)

    validation_probabilities = np.asarray(model.predict_proba(validation_x), dtype=np.float64)
    test_probabilities = np.asarray(model.predict_proba(test_x), dtype=np.float64)
    ood_validation_probabilities = (
        np.asarray(model.predict_proba(ood_validation_x), dtype=np.float64) if ood_validation_x.size else np.empty((0, len(classes)))
    )
    ood_test_probabilities = (
        np.asarray(model.predict_proba(ood_test_x), dtype=np.float64) if ood_test_x.size else np.empty((0, len(classes)))
    )

    threshold_result = _select_threshold(
        validation_probabilities,
        encoded_validation,
        ood_validation_probabilities,
        args.target_supported_accuracy,
        args.max_ood_false_family_rate,
    )

    supported_test_accuracy, supported_test_coverage, supported_test_effective_accuracy = _evaluate_threshold(
        test_probabilities,
        encoded_test,
        threshold_result.threshold,
    )
    ood_test_false_family_rate = _evaluate_ood_false_family_rate(ood_test_probabilities, threshold_result.threshold)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as handle:
        pickle.dump(model, handle)

    metadata = {
        "model_path": str(output_path),
        "algorithm": args.algorithm,
        "attack_classifier_feature_keys": list(FEATURE_KEYS),
        "attack_classifier_label_mapping": _label_mapping(classes),
        "attack_classifier_thresholds": {"default": threshold_result.threshold},
        "attack_classifier_supported_types": classes,
        "attack_classifier_validation_metrics": {
            "supported_family_top1_accuracy": threshold_result.supported_family_top1_accuracy,
            "high_confidence_coverage": threshold_result.high_confidence_coverage,
            "supported_effective_accuracy": threshold_result.supported_effective_accuracy,
            "rows": int(validation_x.shape[0]),
        },
        "attack_classifier_ood_metrics": {
            "ood_attack_false_family_rate": threshold_result.ood_attack_false_family_rate,
            "rows": int(ood_validation_x.shape[0]),
            "labels": dict(Counter(str(label) for label in ood_validation_labels)),
        },
        "attack_classifier_test_metrics": {
            "supported_family_top1_accuracy": supported_test_accuracy,
            "high_confidence_coverage": supported_test_coverage,
            "supported_effective_accuracy": supported_test_effective_accuracy,
            "rows": int(test_x.shape[0]),
        },
        "attack_classifier_ood_test_metrics": {
            "ood_attack_false_family_rate": ood_test_false_family_rate,
            "rows": int(ood_test_x.shape[0]),
            "labels": dict(Counter(str(label) for label in ood_test_labels)),
        },
        "threshold_selection": asdict(threshold_result),
        "training_config": {
            "max_train_rows_per_class": args.max_train_rows_per_class,
            "ood_known_attack_only": bool(args.ood_known_attack_only),
            "target_supported_accuracy": args.target_supported_accuracy,
            "max_ood_false_family_rate": args.max_ood_false_family_rate,
            "random_state": args.random_state,
        },
    }
    metadata_path = output_path.with_name(f"{output_path.stem}_metadata.json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return {**metadata, "metadata_path": str(metadata_path)}


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train the real multi-class attack classifier model")
    parser.add_argument("--train-data", required=True)
    parser.add_argument("--validation-data", required=True)
    parser.add_argument("--test-data", required=True)
    parser.add_argument("--ood-validation-data", required=True)
    parser.add_argument("--ood-test-data", required=True)
    parser.add_argument("--output", default="python/model/guardflow_attack_classifier_phase3_3.pkl")
    parser.add_argument("--algorithm", choices=["xgboost", "extra_trees"], default="xgboost")
    parser.add_argument("--max-train-rows-per-class", type=int, default=120000)
    parser.add_argument("--target-supported-accuracy", type=float, default=0.90)
    parser.add_argument("--max-ood-false-family-rate", type=float, default=0.05)
    parser.add_argument("--ood-known-attack-only", action="store_true", default=True)
    parser.add_argument("--random-state", type=int, default=42)
    return parser


def main() -> None:
    args = _build_arg_parser().parse_args()
    result = train_attack_classifier(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
