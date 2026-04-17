from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import hashlib
import json
import logging
from pathlib import Path
import pickle
import sys
from typing import Any, Iterable, Iterator, List, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, IsolationForest
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

try:
    from xgboost import XGBClassifier
except Exception:  # pragma: no cover - optional dependency
    XGBClassifier = None

try:
    from lightgbm import LGBMClassifier
except Exception:  # pragma: no cover - optional dependency
    LGBMClassifier = None

LOGGER = logging.getLogger("guardflow.train")

SOURCE_FEATURE_MAP = {
    "flow_duration": "Flow Duration",
    "fwd_pkts": "Tot Fwd Pkts",
    "bwd_pkts": "Tot Bwd Pkts",
    "fwd_bytes": "TotLen Fwd Pkts",
    "bwd_bytes": "TotLen Bwd Pkts",
    "packet_len_min": "Pkt Len Min",
    "packet_len_max": "Pkt Len Max",
    "packet_len_mean": "Pkt Len Mean",
    "packet_len_std": "Pkt Len Std",
    "pkt_size_avg": "Pkt Size Avg",
    "fwd_pkt_len_mean": "Fwd Pkt Len Mean",
    "fwd_pkt_len_max": "Fwd Pkt Len Max",
    "fwd_pkt_len_min": "Fwd Pkt Len Min",
    "fwd_pkt_len_std": "Fwd Pkt Len Std",
    "bwd_pkt_len_mean": "Bwd Pkt Len Mean",
    "bwd_pkt_len_max": "Bwd Pkt Len Max",
    "bwd_pkt_len_min": "Bwd Pkt Len Min",
    "bwd_pkt_len_std": "Bwd Pkt Len Std",
    "flow_iat_min": "Flow IAT Min",
    "flow_iat_max": "Flow IAT Max",
    "flow_iat_mean": "Flow IAT Mean",
    "flow_iat_std": "Flow IAT Std",
    "fwd_iat_mean": "Fwd IAT Mean",
    "fwd_iat_max": "Fwd IAT Max",
    "fwd_iat_min": "Fwd IAT Min",
    "fwd_iat_std": "Fwd IAT Std",
    "bwd_iat_mean": "Bwd IAT Mean",
    "bwd_iat_max": "Bwd IAT Max",
    "bwd_iat_min": "Bwd IAT Min",
    "bwd_iat_std": "Bwd IAT Std",
    "active_mean": "Active Mean",
    "active_max": "Active Max",
    "active_min": "Active Min",
    "active_std": "Active Std",
    "idle_mean": "Idle Mean",
    "idle_max": "Idle Max",
    "idle_min": "Idle Min",
    "idle_std": "Idle Std",
    "syn_flag_count": "SYN Flag Cnt",
    "fin_flag_count": "FIN Flag Cnt",
    "rst_flag_count": "RST Flag Cnt",
    "psh_flag_count": "PSH Flag Cnt",
    "ack_flag_count": "ACK Flag Cnt",
    "urg_flag_count": "URG Flag Cnt",
    "ece_flag_count": "ECE Flag Cnt",
    "cwr_flag_count": "CWE Flag Count",
    "down_up_ratio": "Down/Up Ratio",
    "bytes_per_sec": "Flow Byts/s",
    "pkts_per_sec": "Flow Pkts/s",
    "fwd_pkts_per_sec": "Fwd Pkts/s",
    "bwd_pkts_per_sec": "Bwd Pkts/s",
    "subflow_fwd_pkts": "Subflow Fwd Pkts",
    "subflow_fwd_bytes": "Subflow Fwd Byts",
    "subflow_bwd_pkts": "Subflow Bwd Pkts",
    "subflow_bwd_bytes": "Subflow Bwd Byts",
    "protocol": "Protocol",
    "dst_port": "Dst Port",
    "init_fwd_win_bytes": "Init Fwd Win Byts",
    "init_bwd_win_bytes": "Init Bwd Win Byts",
}

FEATURE_KEYS = [
    "flow_duration",
    "fwd_pkts",
    "bwd_pkts",
    "flow_pkts",
    "fwd_bytes",
    "bwd_bytes",
    "flow_bytes",
    "packet_len_min",
    "packet_len_max",
    "packet_len_mean",
    "packet_len_std",
    "pkt_size_avg",
    "fwd_pkt_len_mean",
    "fwd_pkt_len_max",
    "fwd_pkt_len_min",
    "fwd_pkt_len_std",
    "bwd_pkt_len_mean",
    "bwd_pkt_len_max",
    "bwd_pkt_len_min",
    "bwd_pkt_len_std",
    "flow_iat_min",
    "flow_iat_max",
    "flow_iat_mean",
    "flow_iat_std",
    "fwd_iat_mean",
    "fwd_iat_max",
    "fwd_iat_min",
    "fwd_iat_std",
    "bwd_iat_mean",
    "bwd_iat_max",
    "bwd_iat_min",
    "bwd_iat_std",
    "active_mean",
    "active_max",
    "active_min",
    "active_std",
    "idle_mean",
    "idle_max",
    "idle_min",
    "idle_std",
    "syn_flag_count",
    "fin_flag_count",
    "rst_flag_count",
    "psh_flag_count",
    "ack_flag_count",
    "urg_flag_count",
    "ece_flag_count",
    "cwr_flag_count",
    "down_up_ratio",
    "bytes_per_sec",
    "pkts_per_sec",
    "fwd_pkts_per_sec",
    "bwd_pkts_per_sec",
    "subflow_fwd_pkts",
    "subflow_fwd_bytes",
    "subflow_bwd_pkts",
    "subflow_bwd_bytes",
    "protocol",
    "dst_port",
    "init_fwd_win_bytes",
    "init_bwd_win_bytes",
]

POSITIVE_LABELS = {
    "attack",
    "malicious",
    "ddos",
    "dos",
    "portscan",
    "bruteforce",
    "bot",
    "webattack",
    "infiltration",
    "infilteration",
    "sqlinjection",
}

LABEL_MAPPING = {"0": "Benign", "1": "Attack"}

ATTACK_CLASSIFIER_LABEL_MAPPING = {"0": "dos_hulk"}
ATTACK_CLASSIFIER_THRESHOLDS = {"default": 0.85}
ATTACK_CLASSIFIER_METADATA_KEYS = (
    "attack_classifier_supported_types",
    "attack_classifier_validation_metrics",
    "attack_classifier_ood_metrics",
    "attack_classifier_test_metrics",
    "attack_classifier_ood_test_metrics",
    "threshold_selection",
    "attack_classifier_training_config",
)


@dataclass(frozen=True)
class MockAttackClassifier:
    label_index: int = 0
    confidence: float = 1.0

    def predict_proba(self, vectors: Sequence[Sequence[float]]) -> List[List[float]]:
        if vectors is None:
            raise ValueError("vectors must not be empty")
        if hasattr(vectors, "size") and vectors.size == 0:
            raise ValueError("vectors must not be empty")
        if len(vectors) == 0:
            raise ValueError("vectors must not be empty")
        confidence = min(max(float(self.confidence), 0.0), 1.0)
        return [[confidence] for _ in vectors]


@dataclass(frozen=True)
class ModelBundle:
    engine1_model: Any
    scaler: StandardScaler
    feature_list: list[str]
    thresholds: dict[str, float]
    label_mapping: dict[str, str]
    engine2_model: Any | None = None
    engine2_scaler: Any | None = None
    engine1_calibrator: Any | None = None
    active_feature_keys: list[str] = field(default_factory=list)
    attack_classifier_model: Any | None = None
    attack_classifier_feature_keys: list[str] = field(default_factory=list)
    attack_classifier_label_mapping: dict[str, str] = field(
        default_factory=lambda: dict(ATTACK_CLASSIFIER_LABEL_MAPPING)
    )
    attack_classifier_thresholds: dict[str, float] = field(
        default_factory=lambda: dict(ATTACK_CLASSIFIER_THRESHOLDS)
    )
    metadata: dict[str, Any] = field(default_factory=dict)

    def predict_proba(self, vectors: Sequence[Sequence[float]]) -> List[List[float]]:
        if vectors is None:
            raise ValueError("vectors must not be empty")
        if hasattr(vectors, "size") and vectors.size == 0:
            raise ValueError("vectors must not be empty")
        if len(vectors) == 0:
            raise ValueError("vectors must not be empty")
        scaled = self.scaler.transform(vectors)
        positive = _predict_positive_scores(self.engine1_model, scaled)
        if self.engine1_calibrator is not None:
            positive = self.engine1_calibrator.transform(positive)
        negative = 1.0 - positive
        return np.column_stack([negative, positive]).astype(float).tolist()


@dataclass(frozen=True)
class IdentityScaler:
    def transform(self, values: Sequence[Sequence[float]]) -> np.ndarray:
        return np.asarray(values, dtype=np.float64)


@dataclass(frozen=True)
class SigmoidCalibrator:
    model: Any

    def transform(self, scores: Sequence[float]) -> np.ndarray:
        values = np.asarray(scores, dtype=np.float64).reshape(-1, 1)
        return self.model.predict_proba(values)[:, 1].astype(np.float64)


def extract_features(row: dict, feature_keys: Sequence[str]) -> List[float]:
    values: List[float] = []
    missing = [key for key in feature_keys if key not in row]
    if missing:
        raise ValueError(f"missing features: {missing}")
    for key in feature_keys:
        raw = row[key]
        if isinstance(raw, bool):
            raise ValueError(f"feature {key} must be numeric")
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"feature {key} must be numeric") from exc
        values.append(value)
    return values


def _predict_positive_scores(model: Any, values: Sequence[Sequence[float]]) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        probabilities = np.asarray(model.predict_proba(values), dtype=np.float64)
        if probabilities.ndim != 2 or probabilities.shape[1] < 2:
            raise RuntimeError("engine1_model predict_proba must return Nx2 probabilities")
        return probabilities[:, 1]
    if not hasattr(model, "decision_function"):
        raise RuntimeError("engine1_model must support predict_proba or decision_function")
    margins = np.asarray(model.decision_function(values), dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-margins))


def normalize_label(label: str) -> int:
    if label is None:
        raise ValueError("label is required")
    normalized = str(label).strip().lower()
    if normalized in {"benign", "normal", "0"}:
        return 0
    compact = normalized.replace(" ", "").replace("-", "")
    if normalized == "1" or compact in POSITIVE_LABELS:
        return 1
    if normalized.startswith(("ddos", "dos", "ftp", "ssh", "brute", "sql", "bot", "infil", "web")):
        return 1
    raise ValueError(f"unknown label: {label}")


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_attack_classifier_artifacts(
    model_path: Path | None,
    metadata_path: Path | None,
    active_feature_keys: Sequence[str],
) -> dict[str, Any]:
    if model_path is None:
        if metadata_path is not None:
            raise ValueError("attack classifier metadata requires attack classifier model")
        feature_keys: list[str] = []
        label_mapping = dict(ATTACK_CLASSIFIER_LABEL_MAPPING)
        thresholds = dict(ATTACK_CLASSIFIER_THRESHOLDS)
        return {
            "model": MockAttackClassifier(),
            "feature_keys": feature_keys,
            "label_mapping": label_mapping,
            "thresholds": thresholds,
            "metadata": {
                "attack_classifier_enabled": True,
                "attack_classifier_feature_keys": feature_keys,
                "attack_classifier_label_mapping": label_mapping,
                "attack_classifier_thresholds": thresholds,
            },
        }

    resolved_metadata_path = metadata_path or model_path.with_name(f"{model_path.stem}_metadata.json")
    if not resolved_metadata_path.exists():
        raise FileNotFoundError(f"attack classifier metadata not found: {resolved_metadata_path}")

    with resolved_metadata_path.open("r", encoding="utf-8") as handle:
        metadata = json.load(handle)
    if not isinstance(metadata, dict):
        raise ValueError("attack classifier metadata must contain a JSON object")

    with model_path.open("rb") as handle:
        classifier_model = pickle.load(handle)
    if not hasattr(classifier_model, "predict_proba"):
        raise RuntimeError("attack classifier model must support predict_proba")

    raw_feature_keys = metadata.get("attack_classifier_feature_keys", [])
    if not isinstance(raw_feature_keys, list):
        raise ValueError("attack_classifier_feature_keys must be a list")
    feature_keys = [str(key) for key in raw_feature_keys]
    unknown_keys = [key for key in feature_keys if key not in active_feature_keys]
    if unknown_keys:
        raise ValueError("attack classifier feature keys must be a subset of active feature keys")

    raw_label_mapping = metadata.get("attack_classifier_label_mapping", {})
    if not isinstance(raw_label_mapping, dict):
        raise ValueError("attack_classifier_label_mapping must be a dict")
    label_mapping = {str(key): str(value) for key, value in raw_label_mapping.items()}

    raw_thresholds = metadata.get("attack_classifier_thresholds", {})
    if not isinstance(raw_thresholds, dict):
        raise ValueError("attack_classifier_thresholds must be a dict")
    thresholds = {str(key): float(value) for key, value in raw_thresholds.items()}
    if "default" not in thresholds:
        raise ValueError("attack_classifier_thresholds.default is required")

    attack_metadata = {
        "attack_classifier_enabled": True,
        "attack_classifier_feature_keys": feature_keys,
        "attack_classifier_label_mapping": label_mapping,
        "attack_classifier_thresholds": thresholds,
    }
    for key in ATTACK_CLASSIFIER_METADATA_KEYS:
        if key in metadata:
            attack_metadata[key] = metadata[key]
    if "training_config" in metadata and "attack_classifier_training_config" not in attack_metadata:
        attack_metadata["attack_classifier_training_config"] = metadata["training_config"]

    return {
        "model": classifier_model,
        "feature_keys": feature_keys,
        "label_mapping": label_mapping,
        "thresholds": thresholds,
        "metadata": attack_metadata,
    }


def update_config(config_path: Path, updates: dict) -> dict:
    payload = json.loads(config_path.read_text())
    if not isinstance(payload, dict):
        raise ValueError("config.json must contain an object")
    merged = {**payload, **updates}
    config_path.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")))
    return merged


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    normalized.columns = [str(column).strip() for column in normalized.columns]
    return normalized


def _source_columns(label_column: str) -> list[str]:
    return sorted({label_column, *SOURCE_FEATURE_MAP.values()})


def _numeric_series(frame: pd.DataFrame, column: str) -> pd.Series:
    return (
        pd.to_numeric(frame[column], errors="coerce")
        .replace([np.inf, -np.inf], 0.0)
        .fillna(0.0)
        .astype(np.float64)
    )


def _build_feature_frame(data: pd.DataFrame, feature_keys: Sequence[str]) -> pd.DataFrame:
    frame = _normalize_columns(data)
    missing = [source for source in SOURCE_FEATURE_MAP.values() if source not in frame.columns]
    if missing:
        raise ValueError(f"dataset missing features: {missing}")

    resolved: dict[str, pd.Series] = {}
    for feature_name, source_name in SOURCE_FEATURE_MAP.items():
        resolved[feature_name] = _numeric_series(frame, source_name)

    resolved["flow_pkts"] = resolved["fwd_pkts"] + resolved["bwd_pkts"]
    resolved["flow_bytes"] = resolved["fwd_bytes"] + resolved["bwd_bytes"]

    built = pd.DataFrame({feature: resolved[feature] for feature in feature_keys})
    return built.replace([np.inf, -np.inf], 0.0).fillna(0.0)


def _resolve_labels(data: pd.DataFrame, label_column: str | None) -> np.ndarray | None:
    if not label_column:
        return None
    frame = _normalize_columns(data)
    label_column = label_column.strip()
    if label_column not in frame.columns:
        raise ValueError(f"label column not found: {label_column}")
    labels = frame[label_column].astype(str).str.strip()
    valid_mask = labels.str.lower() != label_column.lower()
    filtered = labels[valid_mask]
    if filtered.empty:
        return np.array([], dtype=np.int8)
    return filtered.apply(normalize_label).to_numpy(dtype=np.int8)


def _resolve_raw_labels(data: pd.DataFrame, label_column: str) -> np.ndarray:
    frame = _normalize_columns(data)
    labels = frame[label_column.strip()].astype(str).str.strip()
    valid_mask = labels.str.lower() != label_column.strip().lower()
    return labels[valid_mask].to_numpy(dtype=str)


def _iter_dataset_chunks(
    paths: Iterable[Path],
    label_column: str,
    chunksize: int,
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    usecols = _source_columns(label_column)
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            valid_mask = normalized[label_column].astype(str).str.strip().str.lower() != label_column.strip().lower()
            normalized = normalized.loc[valid_mask].copy()
            if normalized.empty:
                continue
            features = _build_feature_frame(normalized, FEATURE_KEYS).to_numpy(dtype=np.float64)
            labels = _resolve_labels(normalized, label_column)
            if labels is None:
                raise ValueError("label column is required for supervised training")
            if labels.size == 0:
                continue
            yield features, labels


def _iter_dataset_chunks_with_raw_labels(
    paths: Iterable[Path],
    label_column: str,
    chunksize: int,
) -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    usecols = _source_columns(label_column)
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            valid_mask = normalized[label_column].astype(str).str.strip().str.lower() != label_column.strip().lower()
            normalized = normalized.loc[valid_mask].copy()
            if normalized.empty:
                continue
            features = _build_feature_frame(normalized, FEATURE_KEYS).to_numpy(dtype=np.float64)
            labels = _resolve_labels(normalized, label_column)
            raw_labels = _resolve_raw_labels(normalized, label_column)
            if labels is None:
                raise ValueError("label column is required for supervised training")
            if labels.size == 0:
                continue
            yield features, labels, raw_labels


def _iter_feature_chunks(
    paths: Iterable[Path],
    chunksize: int,
    feature_keys: Sequence[str],
) -> Iterator[np.ndarray]:
    usecols = sorted(set(SOURCE_FEATURE_MAP.values()))
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            if normalized.empty:
                continue
            features = _build_feature_frame(normalized, feature_keys).to_numpy(dtype=np.float64)
            if features.size == 0:
                continue
            yield features


def _fit_scaler(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[StandardScaler, np.ndarray, Counter[str]]:
    scaler = StandardScaler()
    class_counts = np.zeros(2, dtype=np.int64)
    family_counts: Counter[str] = Counter()
    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        scaler.partial_fit(features)
        class_counts += np.bincount(labels, minlength=2)
        family_counts.update(label for label in raw_labels.tolist() if normalize_label(label) == 1)
    if class_counts.sum() == 0:
        raise ValueError("no training samples found")
    return scaler, class_counts, family_counts


def _train_model(
    paths: Sequence[Path],
    label_column: str,
    scaler: StandardScaler,
    class_counts: np.ndarray,
    chunksize: int,
    alpha: float,
    epochs: int,
    random_state: int,
    family_counts: Counter[str],
    balance_attack_families: bool,
    attack_weighting_strategy: str = "none",
    target_attack_family: str = "Infilteration",
    target_attack_family_weight: float = 1.0,
) -> SGDClassifier:
    model = SGDClassifier(
        loss="log_loss",
        penalty="l2",
        alpha=alpha,
        random_state=random_state,
        learning_rate="optimal",
    )
    total = class_counts.sum()
    class_weights = {
        0: total / max(class_counts[0] * 2, 1),
        1: total / max(class_counts[1] * 2, 1),
    }
    classes = np.array([0, 1], dtype=np.int64)

    for epoch in range(epochs):
        LOGGER.info("training epoch %d/%d", epoch + 1, epochs)
        for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
            scaled = scaler.transform(features)
            sample_weight = np.where(labels == 1, class_weights[1], class_weights[0]).astype(np.float64)
            sample_weight *= _build_attack_sample_weight_multipliers(
                labels,
                raw_labels,
                family_counts,
                balance_attack_families=balance_attack_families,
                attack_weighting_strategy=attack_weighting_strategy,
                target_attack_family=target_attack_family,
                target_attack_family_weight=target_attack_family_weight,
            )
            model.partial_fit(scaled, labels, classes=classes, sample_weight=sample_weight)
    return model


def _resolve_attack_weighting_strategy(
    balance_attack_families: bool,
    attack_weighting_strategy: str | None,
) -> str:
    if attack_weighting_strategy:
        return attack_weighting_strategy
    if balance_attack_families:
        return "family_balance"
    return "none"


def _build_attack_sample_weight_multipliers(
    labels: np.ndarray,
    raw_labels: np.ndarray,
    family_counts: Counter[str] | None,
    *,
    balance_attack_families: bool,
    attack_weighting_strategy: str | None,
    target_attack_family: str,
    target_attack_family_weight: float,
) -> np.ndarray:
    strategy = _resolve_attack_weighting_strategy(balance_attack_families, attack_weighting_strategy)
    multipliers = np.ones(labels.shape[0], dtype=np.float64)
    attack_mask = labels == 1
    if not attack_mask.any():
        return multipliers

    if strategy == "none":
        return multipliers

    if strategy == "family_balance":
        if not family_counts:
            return multipliers
        attack_total = sum(family_counts.values())
        attack_family_count = max(len(family_counts), 1)
        if attack_total <= 0:
            return multipliers
        family_weight_map = {
            family: attack_total / max(count * attack_family_count, 1)
            for family, count in family_counts.items()
        }
        multipliers[attack_mask] = np.array(
            [family_weight_map.get(str(label), 1.0) for label in raw_labels[attack_mask]],
            dtype=np.float64,
        )
        return multipliers

    if strategy == "target_family_boost":
        boost = max(float(target_attack_family_weight), 1.0)
        target_mask = attack_mask & (np.asarray(raw_labels, dtype=object) == str(target_attack_family))
        multipliers[target_mask] = boost
        return multipliers

    raise ValueError(f"unsupported attack weighting strategy: {strategy}")


def _sample_training_data(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_class_rows: int,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(random_state)
    by_class: dict[int, list[np.ndarray]] = {0: [], 1: []}
    counts = {0: 0, 1: 0}

    for features, labels in _iter_dataset_chunks(paths, label_column, chunksize):
        for class_id in (0, 1):
            if counts[class_id] >= max_class_rows:
                continue
            class_features = features[labels == class_id]
            if class_features.size == 0:
                continue
            remaining = max_class_rows - counts[class_id]
            if class_features.shape[0] > remaining:
                indices = rng.choice(class_features.shape[0], size=remaining, replace=False)
                class_features = class_features[indices]
            by_class[class_id].append(class_features)
            counts[class_id] += class_features.shape[0]
        if counts[0] >= max_class_rows and counts[1] >= max_class_rows:
            break

    if counts[0] == 0 or counts[1] == 0:
        raise ValueError("failed to collect balanced supervised training samples")

    benign = np.vstack(by_class[0])
    attack = np.vstack(by_class[1])
    features = np.vstack([benign, attack])
    labels = np.concatenate(
        [np.zeros(benign.shape[0], dtype=np.int8), np.ones(attack.shape[0], dtype=np.int8)]
    )
    permutation = rng.permutation(labels.shape[0])
    return features[permutation], labels[permutation]


def _sample_tree_training_data(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, Counter[str]]:
    rng = np.random.default_rng(random_state)
    benign_parts: list[np.ndarray] = []
    benign_count = 0
    attack_parts: dict[str, list[np.ndarray]] = {}
    attack_counts: Counter[str] = Counter()

    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        benign_mask = labels == 0
        if benign_count < max_benign_rows and benign_mask.any():
            benign_features = features[benign_mask]
            remaining = max_benign_rows - benign_count
            if benign_features.shape[0] > remaining:
                indices = rng.choice(benign_features.shape[0], size=remaining, replace=False)
                benign_features = benign_features[indices]
            benign_parts.append(benign_features)
            benign_count += benign_features.shape[0]

        attack_mask = labels == 1
        if attack_mask.any():
            attack_features = features[attack_mask]
            attack_labels = raw_labels[attack_mask]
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
        raise ValueError("failed to collect sampled tree-training dataset")

    benign = np.vstack(benign_parts)
    attack_arrays = [np.vstack(parts) for parts in attack_parts.values() if parts]
    attack_family_labels = [
        np.full(np.vstack(parts).shape[0], family, dtype=object) for family, parts in attack_parts.items() if parts
    ]
    attack = np.vstack(attack_arrays)
    features = np.vstack([benign, attack])
    labels = np.concatenate(
        [np.zeros(benign.shape[0], dtype=np.int8), np.ones(attack.shape[0], dtype=np.int8)]
    )
    raw_labels = np.concatenate(
        [
            np.full(benign.shape[0], "Benign", dtype=object),
            np.concatenate(attack_family_labels),
        ]
    )
    permutation = rng.permutation(labels.shape[0])
    sampled_counts = Counter({family: int(count) for family, count in attack_counts.items()})
    return features[permutation], labels[permutation], raw_labels[permutation], sampled_counts


def _train_hist_gradient_model(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_class_rows: int,
    random_state: int,
) -> tuple[HistGradientBoostingClassifier, StandardScaler, np.ndarray]:
    features, labels = _sample_training_data(paths, label_column, chunksize, max_class_rows, random_state)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(features)
    unique, counts = np.unique(labels, return_counts=True)
    enable_early_stopping = unique.size >= 2 and np.all(counts >= 2) and labels.size >= 20
    model = HistGradientBoostingClassifier(
        learning_rate=0.05,
        max_depth=8,
        max_iter=300,
        min_samples_leaf=50,
        random_state=random_state,
        early_stopping=enable_early_stopping,
        validation_fraction=0.1,
    )
    model.fit(scaled, labels)
    class_counts = np.bincount(labels, minlength=2)
    return model, scaler, class_counts


def _fit_sigmoid_calibrator(scores: np.ndarray, labels: np.ndarray, random_state: int) -> SigmoidCalibrator:
    calibrator_model = SGDClassifier(
        loss="log_loss",
        penalty="l2",
        alpha=1e-4,
        random_state=random_state,
        learning_rate="optimal",
        class_weight="balanced",
    )
    calibrator_model.fit(scores.reshape(-1, 1), labels)
    return SigmoidCalibrator(model=calibrator_model)


def _fit_tree_model_for_algorithm(
    algorithm: str,
    features: np.ndarray,
    labels: np.ndarray,
    raw_labels: np.ndarray,
    random_state: int,
    family_counts: Counter[str] | None = None,
    balance_attack_families: bool = False,
    attack_weighting_strategy: str = "none",
    target_attack_family: str = "Infilteration",
    target_attack_family_weight: float = 1.0,
) -> Any:
    sample_weight = _build_attack_sample_weight_multipliers(
        labels,
        raw_labels,
        family_counts,
        balance_attack_families=balance_attack_families,
        attack_weighting_strategy=attack_weighting_strategy,
        target_attack_family=target_attack_family,
        target_attack_family_weight=target_attack_family_weight,
    )
    if np.allclose(sample_weight, 1.0):
        sample_weight = None

    if algorithm == "xgboost":
        if XGBClassifier is None:
            raise RuntimeError("xgboost is not installed in the active environment")
        model = XGBClassifier(
            n_estimators=400,
            max_depth=8,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="binary:logistic",
            eval_metric="logloss",
            tree_method="hist",
            random_state=random_state,
            n_jobs=0,
        )
    elif algorithm == "lightgbm":
        if LGBMClassifier is None:
            raise RuntimeError("lightgbm is not installed in the active environment")
        model = LGBMClassifier(
            n_estimators=500,
            learning_rate=0.05,
            num_leaves=63,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="binary",
            random_state=random_state,
            class_weight="balanced",
            verbose=-1,
        )
    elif algorithm == "extra_trees":
        model = ExtraTreesClassifier(
            n_estimators=600,
            max_depth=None,
            min_samples_leaf=2,
            max_features="sqrt",
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=-1,
        )
    else:
        raise ValueError(f"unsupported tree algorithm: {algorithm}")

    if sample_weight is None:
        model.fit(features, labels)
    else:
        model.fit(features, labels, sample_weight=sample_weight)
    return model


def _train_tree_model_with_validation(
    algorithm: str,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
    validation_paths: Sequence[Path] | None,
    balance_attack_families: bool,
    attack_weighting_strategy: str,
    target_attack_family: str,
    target_attack_family_weight: float,
) -> tuple[Any, IdentityScaler, SigmoidCalibrator, np.ndarray, Counter[str], np.ndarray, np.ndarray, np.ndarray]:
    features, labels, raw_labels, family_counts = _sample_tree_training_data(
        paths,
        label_column,
        chunksize,
        max_benign_rows,
        max_attack_family_rows,
        random_state,
    )
    scaler = IdentityScaler()

    if validation_paths:
        model = _fit_tree_model_for_algorithm(
            algorithm,
            features,
            labels,
            raw_labels,
            random_state,
            family_counts=family_counts,
            balance_attack_families=balance_attack_families,
            attack_weighting_strategy=attack_weighting_strategy,
            target_attack_family=target_attack_family,
            target_attack_family_weight=target_attack_family_weight,
        )
        validation_scores, validation_labels, validation_raw_labels = _collect_scores_labels_and_families(
            model,
            scaler,
            validation_paths,
            label_column,
            chunksize,
        )
        calibrator = _fit_sigmoid_calibrator(validation_scores, validation_labels, random_state)
        calibrated_validation_scores = calibrator.transform(validation_scores)
        class_counts = np.bincount(labels, minlength=2)
        return (
            model,
            scaler,
            calibrator,
            class_counts,
            family_counts,
            calibrated_validation_scores,
            validation_labels,
            validation_raw_labels,
        )

    indices = np.arange(labels.shape[0])
    train_idx, val_idx = train_test_split(
        indices,
        test_size=0.2,
        random_state=random_state,
        stratify=labels,
    )
    x_train = features[train_idx]
    y_train = labels[train_idx]
    x_val = features[val_idx]
    y_val = labels[val_idx]
    raw_val = raw_labels[val_idx]

    model = _fit_tree_model_for_algorithm(
        algorithm,
        x_train,
        y_train,
        raw_labels[train_idx],
        random_state,
        family_counts=Counter(raw_labels[train_idx][y_train == 1].tolist()),
        balance_attack_families=balance_attack_families,
        attack_weighting_strategy=attack_weighting_strategy,
        target_attack_family=target_attack_family,
        target_attack_family_weight=target_attack_family_weight,
    )
    raw_val_scores = _predict_positive_scores(model, x_val)
    calibrator = _fit_sigmoid_calibrator(raw_val_scores, y_val, random_state)
    calibrated_val_scores = calibrator.transform(raw_val_scores)
    class_counts = np.bincount(y_train, minlength=2)
    return model, scaler, calibrator, class_counts, family_counts, calibrated_val_scores, y_val, raw_val


def _train_xgboost_model(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
    validation_paths: Sequence[Path] | None,
    balance_attack_families: bool,
    attack_weighting_strategy: str,
    target_attack_family: str,
    target_attack_family_weight: float,
) -> tuple[Any, IdentityScaler, SigmoidCalibrator, np.ndarray, Counter[str], np.ndarray, np.ndarray, np.ndarray]:
    return _train_tree_model_with_validation(
        "xgboost",
        paths,
        label_column,
        chunksize,
        max_benign_rows,
        max_attack_family_rows,
        random_state,
        validation_paths,
        balance_attack_families,
        attack_weighting_strategy,
        target_attack_family,
        target_attack_family_weight,
    )


def _train_lightgbm_model(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
    validation_paths: Sequence[Path] | None,
    balance_attack_families: bool,
    attack_weighting_strategy: str,
    target_attack_family: str,
    target_attack_family_weight: float,
) -> tuple[Any, IdentityScaler, SigmoidCalibrator, np.ndarray, Counter[str], np.ndarray, np.ndarray, np.ndarray]:
    return _train_tree_model_with_validation(
        "lightgbm",
        paths,
        label_column,
        chunksize,
        max_benign_rows,
        max_attack_family_rows,
        random_state,
        validation_paths,
        balance_attack_families,
        attack_weighting_strategy,
        target_attack_family,
        target_attack_family_weight,
    )


def _train_extra_trees_model(
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
    max_benign_rows: int,
    max_attack_family_rows: int,
    random_state: int,
    validation_paths: Sequence[Path] | None,
    balance_attack_families: bool,
    attack_weighting_strategy: str,
    target_attack_family: str,
    target_attack_family_weight: float,
) -> tuple[Any, IdentityScaler, SigmoidCalibrator, np.ndarray, Counter[str], np.ndarray, np.ndarray, np.ndarray]:
    return _train_tree_model_with_validation(
        "extra_trees",
        paths,
        label_column,
        chunksize,
        max_benign_rows,
        max_attack_family_rows,
        random_state,
        validation_paths,
        balance_attack_families,
        attack_weighting_strategy,
        target_attack_family,
        target_attack_family_weight,
    )


def _collect_scores(
    model: Any,
    scaler: StandardScaler,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray]:
    scores: list[np.ndarray] = []
    labels_out: list[np.ndarray] = []
    for features, labels in _iter_dataset_chunks(paths, label_column, chunksize):
        probabilities = model.predict_proba(scaler.transform(features))[:, 1]
        scores.append(probabilities.astype(np.float64))
        labels_out.append(labels.astype(np.int8))
    if not scores:
        raise ValueError("no evaluation samples found")
    return np.concatenate(scores), np.concatenate(labels_out)


def _collect_scores_labels_and_families(
    model: Any,
    scaler: StandardScaler,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    scores: list[np.ndarray] = []
    labels_out: list[np.ndarray] = []
    families_out: list[np.ndarray] = []
    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        probabilities = model.predict_proba(scaler.transform(features))[:, 1]
        scores.append(probabilities.astype(np.float64))
        labels_out.append(labels.astype(np.int8))
        families_out.append(raw_labels.astype(str))
    if not scores:
        raise ValueError("no evaluation samples found")
    return np.concatenate(scores), np.concatenate(labels_out), np.concatenate(families_out)


def _collect_features_scores_labels_and_families(
    model: Any,
    scaler: StandardScaler,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    features_out: list[np.ndarray] = []
    scores_out: list[np.ndarray] = []
    labels_out: list[np.ndarray] = []
    families_out: list[np.ndarray] = []
    for features, labels, raw_labels in _iter_dataset_chunks_with_raw_labels(paths, label_column, chunksize):
        probabilities = model.predict_proba(scaler.transform(features))[:, 1]
        features_out.append(features.astype(np.float64))
        scores_out.append(probabilities.astype(np.float64))
        labels_out.append(labels.astype(np.int8))
        families_out.append(raw_labels.astype(str))
    if not scores_out:
        raise ValueError("no evaluation samples found")
    return (
        np.concatenate(features_out),
        np.concatenate(scores_out),
        np.concatenate(labels_out),
        np.concatenate(families_out),
    )


def _collect_calibrated_scores_labels_and_families(
    model: Any,
    scaler: StandardScaler,
    calibrator: Any | None,
    paths: Sequence[Path],
    label_column: str,
    chunksize: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    scores, labels, raw_labels = _collect_scores_labels_and_families(
        model,
        scaler,
        paths,
        label_column,
        chunksize,
    )
    if calibrator is not None:
        scores = calibrator.transform(scores)
    return scores, labels, raw_labels


def _select_thresholds(
    scores: np.ndarray,
    labels: np.ndarray,
    raw_labels: np.ndarray,
    known_attack_families: set[str],
    target_fpr: float,
) -> dict[str, float]:
    known_mask = (labels == 0) | ((labels == 1) & np.isin(raw_labels, list(known_attack_families)))
    if np.unique(labels[known_mask]).size < 2:
        known_mask = np.ones_like(labels, dtype=bool)
    eval_scores = scores[known_mask]
    eval_labels = labels[known_mask]
    fpr, tpr, thresholds = roc_curve(eval_labels, eval_scores)
    finite_mask = np.isfinite(thresholds)
    viable = np.where((fpr <= target_fpr) & finite_mask)[0]
    if viable.size == 0:
        high_threshold = 0.5
    else:
        best_idx = viable[np.argmax(tpr[viable])]
        high_threshold = float(np.clip(thresholds[best_idx], 0.0, 1.0))

    recall_floor = 0.995
    recall_candidates = np.where((tpr >= recall_floor) & finite_mask)[0]
    if recall_candidates.size == 0:
        low_threshold = max(0.0, high_threshold - 0.15)
    else:
        low_threshold = float(np.clip(np.min(thresholds[recall_candidates]), 0.0, high_threshold))

    if low_threshold > high_threshold:
        low_threshold = high_threshold
    low_threshold = max(0.0, low_threshold)

    return {
        "engine1_high_threshold": high_threshold,
        "engine1_low_threshold": low_threshold,
        "engine2_anomaly_threshold": 0.0,
    }


def _select_high_threshold(
    scores: np.ndarray,
    labels: np.ndarray,
    raw_labels: np.ndarray,
    known_attack_families: set[str],
    target_fpr: float,
) -> float:
    known_mask = (labels == 0) | ((labels == 1) & np.isin(raw_labels, list(known_attack_families)))
    if np.unique(labels[known_mask]).size < 2:
        known_mask = np.ones_like(labels, dtype=bool)
    eval_scores = scores[known_mask]
    eval_labels = labels[known_mask]
    fpr, tpr, thresholds = roc_curve(eval_labels, eval_scores)
    finite_mask = np.isfinite(thresholds)
    viable = np.where((fpr <= target_fpr) & finite_mask)[0]
    if viable.size == 0:
        return 0.5
    best_idx = viable[np.argmax(tpr[viable])]
    return float(np.clip(thresholds[best_idx], 0.0, 1.0))


def _select_low_threshold(
    scores: np.ndarray,
    labels: np.ndarray,
    raw_labels: np.ndarray,
    known_attack_families: set[str],
    high_threshold: float,
    target_known_alert_fnr: float,
    max_low_threshold_benign_fpr: float,
) -> float:
    benign_mask = labels == 0
    known_attack_mask = (labels == 1) & np.isin(raw_labels, list(known_attack_families))
    if not benign_mask.any() or not known_attack_mask.any():
        return max(0.0, min(high_threshold, high_threshold - 0.15))

    candidates = np.unique(scores[np.isfinite(scores)])
    candidates = candidates[candidates <= high_threshold]
    if candidates.size == 0:
        return max(0.0, min(high_threshold, high_threshold - 0.15))

    best_viable: tuple[float, float, float] | None = None
    best_fallback: tuple[float, float, float, float] | None = None
    for threshold in np.sort(candidates)[::-1]:
        benign_fpr = float(np.mean(scores[benign_mask] >= threshold))
        known_alert_fnr = float(np.mean(scores[known_attack_mask] < threshold))
        if known_alert_fnr <= target_known_alert_fnr and benign_fpr <= max_low_threshold_benign_fpr:
            candidate = (benign_fpr, known_alert_fnr, float(threshold))
            if best_viable is None or candidate < best_viable:
                best_viable = candidate

        penalty = max(0.0, known_alert_fnr - target_known_alert_fnr) * 10.0 + max(
            0.0, benign_fpr - max_low_threshold_benign_fpr
        )
        fallback = (penalty, known_alert_fnr, benign_fpr, float(threshold))
        if best_fallback is None or fallback < best_fallback:
            best_fallback = fallback

    if best_viable is not None:
        return max(0.0, min(high_threshold, best_viable[2]))
    assert best_fallback is not None
    return max(0.0, min(high_threshold, best_fallback[3]))


def _sample_baseline_features(
    paths: Sequence[Path],
    chunksize: int,
    max_rows: int,
    random_state: int,
) -> np.ndarray:
    rng = np.random.default_rng(random_state)
    parts: list[np.ndarray] = []
    total = 0

    for features in _iter_feature_chunks(paths, chunksize, FEATURE_KEYS):
        if total >= max_rows:
            break
        remaining = max_rows - total
        if features.shape[0] > remaining:
            indices = rng.choice(features.shape[0], size=remaining, replace=False)
            features = features[indices]
        parts.append(features)
        total += features.shape[0]

    if not parts:
        raise ValueError("no baseline samples found")
    return np.vstack(parts)


def _train_engine2_model(
    paths: Sequence[Path],
    chunksize: int,
    max_rows: int,
    random_state: int,
) -> tuple[IsolationForest, StandardScaler, int]:
    baseline_features = _sample_baseline_features(paths, chunksize, max_rows, random_state)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(baseline_features)
    max_samples = min(100_000, scaled.shape[0])
    model = IsolationForest(
        n_estimators=300,
        contamination="auto",
        max_samples=max_samples,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(scaled)
    return model, scaler, int(baseline_features.shape[0])


def _predict_engine2_anomaly_scores(
    model: Any,
    scaler: Any,
    values: Sequence[Sequence[float]],
) -> np.ndarray:
    scaled = scaler.transform(values)
    if hasattr(model, "score_samples"):
        return -np.asarray(model.score_samples(scaled), dtype=np.float64)
    if hasattr(model, "decision_function"):
        return -np.asarray(model.decision_function(scaled), dtype=np.float64)
    raise RuntimeError("engine2_model must support score_samples or decision_function")


def _select_engine2_threshold(
    anomaly_scores: np.ndarray,
    labels: np.ndarray,
    target_fpr: float,
) -> float:
    if anomaly_scores.size == 0:
        return 1.0
    benign_mask = labels == 0
    attack_mask = labels == 1
    if not benign_mask.any():
        return float(np.quantile(anomaly_scores, 0.95))

    if not attack_mask.any():
        quantile = min(max(1.0 - target_fpr, 0.0), 1.0)
        return float(np.quantile(anomaly_scores[benign_mask], quantile))

    fpr, tpr, thresholds = roc_curve(labels, anomaly_scores)
    finite_mask = np.isfinite(thresholds)
    viable = np.where((fpr <= target_fpr) & finite_mask)[0]
    if viable.size == 0:
        quantile = min(max(1.0 - target_fpr, 0.0), 1.0)
        return float(np.quantile(anomaly_scores[benign_mask], quantile))
    best_idx = viable[np.argmax(tpr[viable])]
    return float(thresholds[best_idx])


def _evaluate(
    scores: np.ndarray,
    labels: np.ndarray,
    high_threshold: float,
    low_threshold: float | None = None,
) -> dict:
    unique = np.unique(labels)
    metrics: dict[str, float | None] = {"roc_auc": None, "average_precision": None}
    if unique.size >= 2:
        metrics["roc_auc"] = float(roc_auc_score(labels, scores))
        metrics["average_precision"] = float(average_precision_score(labels, scores))

    decision_threshold = high_threshold if low_threshold is None else low_threshold
    predicted = scores >= decision_threshold
    benign_mask = labels == 0
    attack_mask = labels == 1

    false_positive = float(np.mean(predicted[benign_mask])) if benign_mask.any() else 0.0
    false_negative = float(np.mean(~predicted[attack_mask])) if attack_mask.any() else 0.0
    metrics["system_fpr"] = false_positive
    metrics["known_attack_fnr"] = false_negative
    return metrics


def _evaluate_operating_metrics(
    scores: np.ndarray,
    labels: np.ndarray,
    high_threshold: float,
    low_threshold: float,
    engine2_scores: np.ndarray | None = None,
    engine2_threshold: float | None = None,
) -> dict[str, Any]:
    benign_mask = labels == 0
    attack_mask = labels == 1
    engine1_block_mask = scores >= high_threshold
    engine1_alert_mask = scores >= low_threshold
    engine1_suspect_mask = (~engine1_block_mask) & engine1_alert_mask
    routed_mask = scores < low_threshold

    if engine2_scores is None or engine2_threshold is None:
        engine2_alert_mask = np.zeros_like(scores, dtype=bool)
    else:
        engine2_alert_mask = routed_mask & (engine2_scores > engine2_threshold)

    final_alert_mask = engine1_alert_mask | engine2_alert_mask

    metrics: dict[str, Any] = {
        "engine1_block_fpr": float(np.mean(engine1_block_mask[benign_mask])) if benign_mask.any() else 0.0,
        "engine1_alert_fpr": float(np.mean(engine1_alert_mask[benign_mask])) if benign_mask.any() else 0.0,
        "engine1_suspect_rate": float(np.mean(engine1_suspect_mask[benign_mask])) if benign_mask.any() else 0.0,
        "engine1_routed_benign_rate": float(np.mean(routed_mask[benign_mask])) if benign_mask.any() else 0.0,
        "engine1_block_detection_rate": float(np.mean(engine1_block_mask[attack_mask])) if attack_mask.any() else None,
        "engine1_alert_detection_rate": float(np.mean(engine1_alert_mask[attack_mask])) if attack_mask.any() else None,
        "engine1_known_attack_block_fnr": float(np.mean(~engine1_block_mask[attack_mask])) if attack_mask.any() else None,
        "engine1_known_attack_alert_fnr": float(np.mean(~engine1_alert_mask[attack_mask])) if attack_mask.any() else None,
        "end_to_end_block_fpr": float(np.mean(engine1_block_mask[benign_mask])) if benign_mask.any() else 0.0,
        "end_to_end_alert_fpr": float(np.mean(final_alert_mask[benign_mask])) if benign_mask.any() else 0.0,
        "end_to_end_known_attack_fnr": float(np.mean(~final_alert_mask[attack_mask])) if attack_mask.any() else None,
        "engine2_routed_benign_alert_rate": (
            float(np.mean(engine2_alert_mask[routed_mask & benign_mask])) if np.any(routed_mask & benign_mask) else 0.0
        ),
        "engine2_routed_attack_detection_rate": (
            float(np.mean(engine2_alert_mask[routed_mask & attack_mask])) if np.any(routed_mask & attack_mask) else None
        ),
    }
    metrics["engine2_routed_known_attack_detection_rate"] = metrics["engine2_routed_attack_detection_rate"]
    metrics["end_to_end_alert_or_suspect_rate"] = metrics["end_to_end_alert_fpr"]
    metrics["system_fpr"] = metrics["end_to_end_alert_fpr"]
    metrics["known_attack_fnr"] = metrics["end_to_end_known_attack_fnr"]
    return metrics


def _evaluate_family_split(
    scores: np.ndarray,
    labels: np.ndarray,
    raw_labels: np.ndarray,
    train_attack_families: set[str],
    high_threshold: float,
    low_threshold: float,
    engine2_scores: np.ndarray | None = None,
    engine2_threshold: float | None = None,
) -> dict[str, Any]:
    benign_mask = labels == 0
    attack_mask = labels == 1
    known_attack_mask = attack_mask & np.isin(raw_labels, list(train_attack_families))
    unknown_attack_mask = attack_mask & ~np.isin(raw_labels, list(train_attack_families))
    engine1_block_mask = scores >= high_threshold
    engine1_alert_mask = scores >= low_threshold
    routed_mask = scores < low_threshold
    if engine2_scores is None or engine2_threshold is None:
        engine2_alert_mask = np.zeros_like(scores, dtype=bool)
    else:
        engine2_alert_mask = routed_mask & (engine2_scores > engine2_threshold)
    final_alert_mask = engine1_alert_mask | engine2_alert_mask

    metrics: dict[str, Any] = {}
    metrics["engine1_block_fpr"] = float(np.mean(engine1_block_mask[benign_mask])) if benign_mask.any() else 0.0
    metrics["engine1_alert_fpr"] = float(np.mean(engine1_alert_mask[benign_mask])) if benign_mask.any() else 0.0
    metrics["end_to_end_alert_fpr"] = float(np.mean(final_alert_mask[benign_mask])) if benign_mask.any() else 0.0
    metrics["end_to_end_known_attack_fnr"] = (
        float(np.mean(~final_alert_mask[known_attack_mask])) if known_attack_mask.any() else None
    )
    metrics["engine1_known_attack_block_fnr"] = (
        float(np.mean(~engine1_block_mask[known_attack_mask])) if known_attack_mask.any() else None
    )
    metrics["engine1_known_attack_alert_fnr"] = (
        float(np.mean(~engine1_alert_mask[known_attack_mask])) if known_attack_mask.any() else None
    )
    metrics["unknown_attack_detection_rate_at_high_threshold"] = (
        float(np.mean(engine1_block_mask[unknown_attack_mask])) if unknown_attack_mask.any() else None
    )
    metrics["unknown_attack_alert_detection_rate"] = (
        float(np.mean(final_alert_mask[unknown_attack_mask])) if unknown_attack_mask.any() else None
    )
    metrics["engine2_routed_known_attack_detection_rate"] = (
        float(np.mean(engine2_alert_mask[routed_mask & known_attack_mask]))
        if np.any(routed_mask & known_attack_mask)
        else None
    )
    metrics["engine2_routed_unknown_attack_detection_rate"] = (
        float(np.mean(engine2_alert_mask[routed_mask & unknown_attack_mask]))
        if np.any(routed_mask & unknown_attack_mask)
        else None
    )
    metrics["end_to_end_alert_or_suspect_rate"] = metrics["end_to_end_alert_fpr"]
    metrics["known_attack_fnr"] = metrics["end_to_end_known_attack_fnr"]
    metrics["known_attack_high_confidence_fnr"] = metrics["engine1_known_attack_block_fnr"]
    metrics["known_attack_alert_fnr"] = metrics["engine1_known_attack_alert_fnr"]
    metrics["unknown_attack_family_count"] = int(np.unique(raw_labels[unknown_attack_mask]).size)
    metrics["known_attack_family_count"] = int(np.unique(raw_labels[known_attack_mask]).size)
    metrics["known_attack_families"] = sorted(np.unique(raw_labels[known_attack_mask]).tolist()) if known_attack_mask.any() else []
    metrics["unknown_attack_families"] = (
        sorted(np.unique(raw_labels[unknown_attack_mask]).tolist()) if unknown_attack_mask.any() else []
    )
    return metrics


def _save_bundle(bundle: ModelBundle, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as handle:
        pickle.dump(bundle, handle)


def _write_metadata(output_path: Path, metadata: dict[str, Any]) -> Path:
    metadata_path = output_path.with_name(f"{output_path.stem}_metadata.json")
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata_path


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train GuardFlow engine1 supervised binary model")
    parser.add_argument("--train-data", nargs="+", required=True, help="CSV dataset paths for training")
    parser.add_argument("--validation-data", nargs="+", help="CSV dataset paths for calibration and threshold search")
    parser.add_argument(
        "--validation-high-data",
        nargs="+",
        help="Optional CSV dataset paths used only for engine1 high-threshold search",
    )
    parser.add_argument(
        "--validation-low-data",
        nargs="+",
        help="Optional CSV dataset paths used only for engine1 low-threshold search",
    )
    parser.add_argument("--test-data", nargs="+", required=True, help="CSV dataset paths for evaluation")
    parser.add_argument(
        "--baseline-data",
        nargs="+",
        help="CSV dataset paths containing high-confidence benign flows for engine2 training",
    )
    parser.add_argument("--label-column", default="Label", help="Label column name")
    parser.add_argument("--output", default="./python/model/guardflow.pkl", help="Model output path")
    parser.add_argument("--config", default="./config.json", help="Config JSON path")
    parser.add_argument(
        "--algorithm",
        choices=["extra_trees", "xgboost", "lightgbm", "histgb", "sgd"],
        default="extra_trees",
    )
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--max-class-rows", type=int, default=250_000)
    parser.add_argument("--max-benign-rows", type=int, default=250_000)
    parser.add_argument("--max-attack-family-rows", type=int, default=80_000)
    parser.add_argument("--alpha", type=float, default=1e-5)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--target-fpr", type=float, default=0.05)
    parser.add_argument("--target-known-alert-fnr", type=float, default=0.03)
    parser.add_argument("--max-low-threshold-benign-fpr", type=float, default=0.40)
    parser.add_argument("--balance-attack-families", action="store_true")
    parser.add_argument(
        "--attack-weighting-strategy",
        choices=["none", "family_balance", "target_family_boost"],
        help="Optional attack weighting strategy for supervised training",
    )
    parser.add_argument(
        "--target-attack-family",
        default="Infilteration",
        help="Attack family used by target_family_boost weighting strategy",
    )
    parser.add_argument(
        "--target-attack-family-weight",
        type=float,
        default=1.0,
        help="Weight multiplier used by target_family_boost weighting strategy",
    )
    parser.add_argument("--max-baseline-rows", type=int, default=250_000)
    parser.add_argument("--attack-classifier-model", help="Optional pickle artifact for the real attack classifier")
    parser.add_argument(
        "--attack-classifier-metadata",
        help="Optional metadata JSON for the real attack classifier; defaults to <model>_metadata.json",
    )
    return parser


def _requires_explicit_validation(algorithm: str) -> bool:
    return algorithm in {"extra_trees", "xgboost", "lightgbm"}


def _resolve_validation_inputs(
    args: argparse.Namespace,
) -> tuple[list[Path] | None, list[Path] | None, list[Path] | None]:
    validation_paths = [Path(path) for path in args.validation_data] if getattr(args, "validation_data", None) else None
    validation_high_paths = (
        [Path(path) for path in args.validation_high_data] if getattr(args, "validation_high_data", None) else None
    )
    validation_low_paths = (
        [Path(path) for path in args.validation_low_data] if getattr(args, "validation_low_data", None) else None
    )

    calibration_paths = validation_paths
    if calibration_paths is None and (validation_high_paths or validation_low_paths):
        merged: list[Path] = []
        seen: set[Path] = set()
        for path in (validation_high_paths or []) + (validation_low_paths or []):
            if path not in seen:
                merged.append(path)
                seen.add(path)
        calibration_paths = merged or None

    if validation_high_paths is None:
        validation_high_paths = calibration_paths
    if validation_low_paths is None:
        validation_low_paths = calibration_paths
    return calibration_paths, validation_high_paths, validation_low_paths


def _describe_validation_inputs(
    validation_paths: Sequence[Path] | None,
    validation_high_paths: Sequence[Path] | None,
    validation_low_paths: Sequence[Path] | None,
) -> dict[str, Any]:
    return {
        "validation_mode": "split" if validation_high_paths is not None or validation_low_paths is not None else "shared",
        "calibration_paths": [str(path) for path in validation_paths] if validation_paths is not None else [],
        "validation_high_paths": [str(path) for path in validation_high_paths] if validation_high_paths is not None else [],
        "validation_low_paths": [str(path) for path in validation_low_paths] if validation_low_paths is not None else [],
    }


def train(args: argparse.Namespace) -> dict:
    train_paths = [Path(path) for path in args.train_data]
    validation_paths, validation_high_paths, validation_low_paths = _resolve_validation_inputs(args)
    test_paths = [Path(path) for path in args.test_data]
    baseline_paths = [Path(path) for path in args.baseline_data] if getattr(args, "baseline_data", None) else None
    target_known_alert_fnr = float(getattr(args, "target_known_alert_fnr", 0.03))
    max_low_threshold_benign_fpr = float(getattr(args, "max_low_threshold_benign_fpr", 0.40))
    attack_weighting_strategy = _resolve_attack_weighting_strategy(
        bool(getattr(args, "balance_attack_families", False)),
        getattr(args, "attack_weighting_strategy", None),
    )
    target_attack_family = str(getattr(args, "target_attack_family", "Infilteration"))
    target_attack_family_weight = float(getattr(args, "target_attack_family_weight", 1.0))
    if validation_paths is None and _requires_explicit_validation(args.algorithm):
        raise ValueError(
            f"{args.algorithm} training requires validation data via --validation-data or the --validation-high-data/--validation-low-data pair"
        )
    engine1_calibrator = None
    threshold_scores = None
    threshold_labels = None
    threshold_raw_labels = None

    if args.algorithm == "extra_trees":
        model, scaler, engine1_calibrator, class_counts, family_counts, threshold_scores, threshold_labels, threshold_raw_labels = _train_extra_trees_model(
            train_paths,
            args.label_column,
            args.chunksize,
            args.max_benign_rows,
            args.max_attack_family_rows,
            args.random_state,
            validation_paths,
            args.balance_attack_families,
            attack_weighting_strategy,
            target_attack_family,
            target_attack_family_weight,
        )
        algorithm_name = "sklearn.ensemble.ExtraTreesClassifier"
    elif args.algorithm == "xgboost":
        model, scaler, engine1_calibrator, class_counts, family_counts, threshold_scores, threshold_labels, threshold_raw_labels = _train_xgboost_model(
            train_paths,
            args.label_column,
            args.chunksize,
            args.max_benign_rows,
            args.max_attack_family_rows,
            args.random_state,
            validation_paths,
            args.balance_attack_families,
            attack_weighting_strategy,
            target_attack_family,
            target_attack_family_weight,
        )
        algorithm_name = "xgboost.XGBClassifier"
    elif args.algorithm == "lightgbm":
        model, scaler, engine1_calibrator, class_counts, family_counts, threshold_scores, threshold_labels, threshold_raw_labels = _train_lightgbm_model(
            train_paths,
            args.label_column,
            args.chunksize,
            args.max_benign_rows,
            args.max_attack_family_rows,
            args.random_state,
            validation_paths,
            args.balance_attack_families,
            attack_weighting_strategy,
            target_attack_family,
            target_attack_family_weight,
        )
        algorithm_name = "lightgbm.LGBMClassifier"
    elif args.algorithm == "histgb":
        model, scaler, class_counts = _train_hist_gradient_model(
            train_paths,
            args.label_column,
            args.chunksize,
            args.max_class_rows,
            args.random_state,
        )
        family_counts = Counter()
        algorithm_name = "sklearn.ensemble.HistGradientBoostingClassifier"
    else:
        scaler, class_counts, family_counts = _fit_scaler(train_paths, args.label_column, args.chunksize)
        model = _train_model(
            train_paths,
            args.label_column,
            scaler,
            class_counts,
            args.chunksize,
            args.alpha,
            args.epochs,
            args.random_state,
            family_counts,
            args.balance_attack_families,
            attack_weighting_strategy,
            target_attack_family,
            target_attack_family_weight,
        )
        algorithm_name = "sklearn.linear_model.SGDClassifier(loss=log_loss)"

    eval_features, scores, labels, raw_labels = _collect_features_scores_labels_and_families(
        model,
        scaler,
        test_paths,
        args.label_column,
        args.chunksize,
    )
    if engine1_calibrator is not None:
        scores = engine1_calibrator.transform(scores)
    use_split_validation = validation_high_paths is not None or validation_low_paths is not None
    if use_split_validation:
        high_threshold_scores, high_threshold_labels, high_threshold_raw_labels = _collect_calibrated_scores_labels_and_families(
            model,
            scaler,
            engine1_calibrator,
            validation_high_paths if validation_high_paths is not None else test_paths,
            args.label_column,
            args.chunksize,
        )
        low_threshold_scores, low_threshold_labels, low_threshold_raw_labels = _collect_calibrated_scores_labels_and_families(
            model,
            scaler,
            engine1_calibrator,
            validation_low_paths if validation_low_paths is not None else test_paths,
            args.label_column,
            args.chunksize,
        )
        high_threshold = _select_high_threshold(
            high_threshold_scores,
            high_threshold_labels,
            high_threshold_raw_labels,
            set(family_counts.keys()),
            args.target_fpr,
        )
        low_threshold = _select_low_threshold(
            low_threshold_scores,
            low_threshold_labels,
            low_threshold_raw_labels,
            set(family_counts.keys()),
            high_threshold,
            target_known_alert_fnr,
            max_low_threshold_benign_fpr,
        )
        thresholds = {
            "engine1_high_threshold": high_threshold,
            "engine1_low_threshold": low_threshold,
            "engine2_anomaly_threshold": 0.0,
        }
    else:
        if threshold_scores is None or threshold_labels is None or threshold_raw_labels is None:
            threshold_scores = scores
            threshold_labels = labels
            threshold_raw_labels = raw_labels
        thresholds = _select_thresholds(
            threshold_scores,
            threshold_labels,
            threshold_raw_labels,
            set(family_counts.keys()),
            args.target_fpr,
        )
    if threshold_scores is None or threshold_labels is None or threshold_raw_labels is None:
        threshold_scores = scores
        threshold_labels = labels
        threshold_raw_labels = raw_labels
    engine2_model = None
    engine2_scaler = None
    engine2_scores = None
    engine2_train_rows = 0
    engine2_routed_eval_rows = 0
    engine2_eval_metrics: dict[str, Any] = {
        "engine2_available": False,
        "engine2_routed_system_fpr": None,
        "engine2_routed_attack_detection_rate": None,
    }
    if baseline_paths:
        engine2_model, engine2_scaler, engine2_train_rows = _train_engine2_model(
            baseline_paths,
            args.chunksize,
            args.max_baseline_rows,
            args.random_state,
        )
        engine2_eval_metrics["engine2_available"] = True
        routed_mask = scores < thresholds["engine1_low_threshold"]
        if np.any(routed_mask):
            routed_scores = _predict_engine2_anomaly_scores(
                engine2_model,
                engine2_scaler,
                eval_features[routed_mask],
            )
            engine2_scores = np.full(scores.shape[0], -np.inf, dtype=np.float64)
            engine2_scores[routed_mask] = routed_scores
            engine2_threshold = _select_engine2_threshold(
                routed_scores,
                labels[routed_mask],
                args.target_fpr,
            )
            thresholds["engine2_anomaly_threshold"] = engine2_threshold
            engine2_train_rows = int(engine2_train_rows)
            engine2_routed_eval_rows = int(np.sum(routed_mask))
            benign_routed_mask = labels[routed_mask] == 0
            attack_routed_mask = labels[routed_mask] == 1
            engine2_eval_metrics = {
                "engine2_available": True,
                "engine2_routed_system_fpr": (
                    float(np.mean(routed_scores[benign_routed_mask] > engine2_threshold))
                    if benign_routed_mask.any()
                    else 0.0
                ),
                "engine2_routed_attack_detection_rate": (
                    float(np.mean(routed_scores[attack_routed_mask] > engine2_threshold))
                    if attack_routed_mask.any()
                    else None
                ),
            }

    metrics = _evaluate(
        scores,
        labels,
        thresholds["engine1_high_threshold"],
        thresholds["engine1_low_threshold"],
    )
    operating_metrics = _evaluate_operating_metrics(
        scores,
        labels,
        thresholds["engine1_high_threshold"],
        thresholds["engine1_low_threshold"],
        engine2_scores,
        thresholds.get("engine2_anomaly_threshold") if engine2_model is not None else None,
    )
    family_metrics = _evaluate_family_split(
        scores,
        labels,
        raw_labels,
        set(family_counts.keys()),
        thresholds["engine1_high_threshold"],
        thresholds["engine1_low_threshold"],
        engine2_scores,
        thresholds.get("engine2_anomaly_threshold") if engine2_model is not None else None,
    )
    attack_classifier = load_attack_classifier_artifacts(
        Path(args.attack_classifier_model) if getattr(args, "attack_classifier_model", None) else None,
        Path(args.attack_classifier_metadata) if getattr(args, "attack_classifier_metadata", None) else None,
        FEATURE_KEYS,
    )

    bundle = ModelBundle(
        engine1_model=model,
        scaler=scaler,
        feature_list=list(FEATURE_KEYS),
        thresholds=thresholds,
        label_mapping=dict(LABEL_MAPPING),
        engine2_model=engine2_model,
        engine2_scaler=engine2_scaler,
        engine1_calibrator=engine1_calibrator,
        active_feature_keys=list(FEATURE_KEYS),
        attack_classifier_model=attack_classifier["model"],
        attack_classifier_feature_keys=attack_classifier["feature_keys"],
        attack_classifier_label_mapping=attack_classifier["label_mapping"],
        attack_classifier_thresholds=attack_classifier["thresholds"],
        metadata={
            "algorithm": algorithm_name,
            "train_rows": int(class_counts.sum()),
            "train_class_distribution": {"0": int(class_counts[0]), "1": int(class_counts[1])},
            "train_attack_family_distribution": {family: int(count) for family, count in sorted(family_counts.items())},
            **attack_classifier["metadata"],
            "training_config": {
                "target_fpr": float(args.target_fpr),
                "target_known_alert_fnr": target_known_alert_fnr,
                "max_low_threshold_benign_fpr": max_low_threshold_benign_fpr,
                "balance_attack_families": bool(args.balance_attack_families),
                "attack_weighting_strategy": attack_weighting_strategy,
                "target_attack_family": target_attack_family,
                "target_attack_family_weight": target_attack_family_weight,
                "baseline_enabled": bool(baseline_paths),
                **_describe_validation_inputs(validation_paths, validation_high_paths, validation_low_paths),
            },
            "engine2_train_rows": engine2_train_rows,
            "engine2_routed_eval_rows": engine2_routed_eval_rows,
            **metrics,
            **operating_metrics,
            **family_metrics,
            **engine2_eval_metrics,
        },
    )
    module = sys.modules.setdefault("train_model", sys.modules[__name__])
    setattr(module, "ModelBundle", ModelBundle)
    setattr(module, "IdentityScaler", IdentityScaler)
    setattr(module, "SigmoidCalibrator", SigmoidCalibrator)
    setattr(module, "MockAttackClassifier", MockAttackClassifier)
    ModelBundle.__module__ = "train_model"
    IdentityScaler.__module__ = "train_model"
    SigmoidCalibrator.__module__ = "train_model"
    MockAttackClassifier.__module__ = "train_model"

    output_path = Path(args.output)
    _save_bundle(bundle, output_path)
    sha256 = compute_sha256(output_path)
    metadata = {
        "model_path": str(output_path),
        "model_sha256": sha256,
        "feature_list": bundle.feature_list,
        "label_mapping": bundle.label_mapping,
        "thresholds": bundle.thresholds,
        **bundle.metadata,
    }
    metadata_path = _write_metadata(output_path, metadata)
    config_path = Path(args.config)
    update_config(config_path, {"model_sha256": sha256})

    return {
        **metadata,
        "metadata_path": str(metadata_path),
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = _build_arg_parser()
    args = parser.parse_args()
    metrics = train(args)
    LOGGER.info("training complete: %s", json.dumps(metrics, ensure_ascii=False))


if __name__ == "__main__":
    main()
