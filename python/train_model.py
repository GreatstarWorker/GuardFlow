from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import logging
from pathlib import Path
import sys
from typing import Iterable, List, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import RobustScaler

LOGGER = logging.getLogger("guardflow.train")

FEATURE_KEYS = [
    "packet_size",
    "src_port",
    "dst_port",
    "protocol",
    "ttl",
    "window_size",
    "flags",
    "payload_len",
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
    "sqlinjection",
}


@dataclass(frozen=True)
class ModelBundle:
    model: IsolationForest
    scaler: RobustScaler
    min_score: float
    max_score: float

    def predict_proba(self, vectors: Sequence[Sequence[float]]) -> List[List[float]]:
        if vectors is None:
            raise ValueError("vectors must not be empty")
        if hasattr(vectors, "size") and vectors.size == 0:
            raise ValueError("vectors must not be empty")
        if len(vectors) == 0:
            raise ValueError("vectors must not be empty")
        scaled = self.scaler.transform(vectors)
        scores = self.model.score_samples(scaled)
        if self.max_score == self.min_score:
            normalized = np.full_like(scores, 0.5, dtype=float)
        else:
            normalized = (scores - self.min_score) / (self.max_score - self.min_score)
        normalized = np.clip(normalized, 0.0, 1.0)
        return [[float(1 - value), float(value)] for value in normalized]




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


def normalize_label(label: str) -> int:
    if label is None:
        raise ValueError("label is required")
    normalized = str(label).strip().lower()
    if normalized in {"benign", "normal", "0"}:
        return 0
    if normalized in POSITIVE_LABELS or normalized == "1":
        return 1
    raise ValueError(f"unknown label: {label}")


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def update_config(config_path: Path, updates: dict) -> dict:
    payload = json.loads(config_path.read_text())
    if not isinstance(payload, dict):
        raise ValueError("config.json must contain an object")
    merged = {**payload, **updates}
    config_path.write_text(json.dumps(merged, ensure_ascii=False, separators=(",", ":")))
    return merged


def _load_dataset(paths: Iterable[Path]) -> pd.DataFrame:
    frames = []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        frames.append(pd.read_csv(path))
    if not frames:
        raise ValueError("no dataset files provided")
    return pd.concat(frames, ignore_index=True)


def _build_feature_frame(data: pd.DataFrame, feature_keys: Sequence[str]) -> pd.DataFrame:
    missing = [key for key in feature_keys if key not in data.columns]
    if missing:
        raise ValueError(f"dataset missing features: {missing}")
    return data.loc[:, list(feature_keys)].apply(pd.to_numeric, errors="raise")


def _resolve_labels(data: pd.DataFrame, label_column: str | None) -> np.ndarray | None:
    if not label_column:
        return None
    if label_column not in data.columns:
        raise ValueError(f"label column not found: {label_column}")
    return data[label_column].apply(normalize_label).to_numpy(dtype=int)


def _train_model(vectors: np.ndarray, contamination: float, n_estimators: int, random_state: int) -> IsolationForest:
    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(vectors)
    return model


def _evaluate(model: IsolationForest, vectors: np.ndarray, labels: np.ndarray) -> dict:
    unique = np.unique(labels)
    if unique.size < 2:
        return {"roc_auc": None, "average_precision": None}
    scores = model.score_samples(vectors)
    inverted = -scores
    return {
        "roc_auc": float(roc_auc_score(labels, inverted)),
        "average_precision": float(average_precision_score(labels, inverted)),
    }


def _save_bundle(bundle: ModelBundle, output_path: Path) -> None:
    import pickle

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as handle:
        pickle.dump(bundle, handle)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train GuardFlow IsolationForest model")
    parser.add_argument("--data", nargs="+", required=True, help="CSV dataset paths")
    parser.add_argument("--label-column", default="label", help="Label column name for evaluation")
    parser.add_argument("--output", default="./python/model/guardflow.pkl", help="Model output path")
    parser.add_argument("--config", default="./config.json", help="Config JSON path")
    parser.add_argument("--contamination", type=float, default=0.05)
    parser.add_argument("--n-estimators", type=int, default=200)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--test-size", type=float, default=0.2)
    return parser


def train(args: argparse.Namespace) -> dict:
    data_paths = [Path(path) for path in args.data]
    data = _load_dataset(data_paths)
    features = _build_feature_frame(data, FEATURE_KEYS)
    labels = _resolve_labels(data, args.label_column)
    scaler = RobustScaler()
    scaled = scaler.fit_transform(features.to_numpy())

    if labels is not None:
        unique, counts = np.unique(labels, return_counts=True)
        if unique.size < 2 or np.any(counts < 2):
            LOGGER.warning("insufficient label diversity; skipping evaluation")
            labels = None
    if labels is not None:
        n_samples = labels.size
        n_classes = np.unique(labels).size
        test_count = int(np.ceil(args.test_size * n_samples))
        train_count = n_samples - test_count
        if test_count < n_classes or train_count < n_classes:
            LOGGER.warning("test split too small for stratification; skipping evaluation")
            labels = None
    if labels is not None:
        x_train, x_test, y_train, y_test = train_test_split(
            scaled, labels, test_size=args.test_size, random_state=args.random_state, stratify=labels
        )
    else:
        x_train, x_test, y_train, y_test = scaled, scaled, None, None

    model = _train_model(x_train, args.contamination, args.n_estimators, args.random_state)
    train_scores = model.score_samples(x_train)
    min_score = float(train_scores.min())
    max_score = float(train_scores.max())
    bundle = ModelBundle(model=model, scaler=scaler, min_score=min_score, max_score=max_score)
    module = sys.modules.setdefault("train_model", sys.modules[__name__])
    setattr(module, "ModelBundle", ModelBundle)
    ModelBundle.__module__ = "train_model"
    output_path = Path(args.output)
    _save_bundle(bundle, output_path)
    sha256 = compute_sha256(output_path)
    config_path = Path(args.config)
    update_config(config_path, {"model_sha256": sha256})

    metrics = {"model_path": str(output_path), "model_sha256": sha256}
    if y_test is not None:
        metrics.update(_evaluate(model, x_test, y_test))
    return metrics


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = _build_arg_parser()
    args = parser.parse_args()
    metrics = train(args)
    LOGGER.info("training complete: %s", json.dumps(metrics, ensure_ascii=False))


if __name__ == "__main__":
    main()
