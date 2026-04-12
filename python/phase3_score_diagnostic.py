from __future__ import annotations

import __main__
import argparse
import json
import logging
import pickle
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import train_model
from train_model import (
    FEATURE_KEYS,
    ModelBundle,
    _build_feature_frame,
    _normalize_columns,
    _predict_positive_scores,
    _source_columns,
    normalize_label,
)

LOGGER = logging.getLogger("guardflow.phase3_score_diagnostic")


def _load_bundle(path: Path) -> ModelBundle:
    # Old experiments serialized bundle classes from script-mode __main__.
    for name in ("IdentityScaler", "SigmoidCalibrator", "ModelBundle"):
        setattr(__main__, name, getattr(train_model, name))
    with path.open("rb") as handle:
        bundle = pickle.load(handle)
    if not isinstance(bundle, ModelBundle):
        raise TypeError("bundle must deserialize to train_model.ModelBundle")
    return bundle


def _score_quantiles(values: pd.Series) -> dict[str, float]:
    return {
        "p01": float(values.quantile(0.01)),
        "p10": float(values.quantile(0.10)),
        "p50": float(values.quantile(0.50)),
        "p90": float(values.quantile(0.90)),
        "p99": float(values.quantile(0.99)),
        "mean": float(values.mean()),
        "std": float(values.std(ddof=0)),
    }


def _safe_auc(labels: np.ndarray, scores: np.ndarray) -> float | None:
    if np.unique(labels).size < 2:
        return None
    return float(roc_auc_score(labels, scores))


def _score_records_for_paths(
    bundle: ModelBundle,
    paths: Iterable[Path],
    label_column: str,
    chunksize: int,
) -> pd.DataFrame:
    usecols = _source_columns(label_column)
    frames: list[pd.DataFrame] = []

    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            raw_labels = normalized[label_column.strip()].astype(str).str.strip()
            valid_mask = raw_labels.str.lower() != label_column.strip().lower()
            if not valid_mask.any():
                continue
            normalized = normalized.loc[valid_mask].reset_index(drop=True)
            raw_labels = raw_labels.loc[valid_mask].reset_index(drop=True)
            feature_frame = _build_feature_frame(normalized, FEATURE_KEYS)
            vectors = feature_frame[FEATURE_KEYS].to_numpy(dtype=np.float64)
            scaled = bundle.scaler.transform(vectors)
            raw_scores = _predict_positive_scores(bundle.engine1_model, scaled)
            calibrated_scores = (
                bundle.engine1_calibrator.transform(raw_scores)
                if bundle.engine1_calibrator is not None
                else raw_scores.copy()
            )
            binary_labels = raw_labels.map(normalize_label).to_numpy(dtype=np.int8)
            frames.append(
                pd.DataFrame(
                    {
                        "source_file": path.name,
                        "raw_label": raw_labels.to_numpy(dtype=object),
                        "binary_label": binary_labels,
                        "raw_score": raw_scores,
                        "calibrated_score": calibrated_scores,
                    }
                )
            )

    if not frames:
        raise ValueError("no evaluation samples found")
    return pd.concat(frames, ignore_index=True)


def _family_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for family in sorted(frame["raw_label"].unique().tolist()):
        family_frame = frame.loc[frame["raw_label"] == family]
        rows.append(
            {
                "family": family,
                "rows": int(family_frame.shape[0]),
                "binary_label": int(family_frame["binary_label"].iloc[0]),
                "raw_score": _score_quantiles(family_frame["raw_score"]),
                "calibrated_score": _score_quantiles(family_frame["calibrated_score"]),
            }
        )
    return rows


def _source_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for source_file in sorted(frame["source_file"].unique().tolist()):
        source_frame = frame.loc[frame["source_file"] == source_file]
        labels = source_frame["binary_label"].to_numpy(dtype=np.int8)
        raw_scores = source_frame["raw_score"].to_numpy(dtype=np.float64)
        calibrated_scores = source_frame["calibrated_score"].to_numpy(dtype=np.float64)
        rows.append(
            {
                "source_file": source_file,
                "rows": int(source_frame.shape[0]),
                "benign_rows": int((source_frame["binary_label"] == 0).sum()),
                "attack_rows": int((source_frame["binary_label"] == 1).sum()),
                "raw_roc_auc": _safe_auc(labels, raw_scores),
                "calibrated_roc_auc": _safe_auc(labels, calibrated_scores),
                "families": _family_rows(source_frame),
            }
        )
    return rows


def _group_report(
    frame: pd.DataFrame,
    group_name: str,
    thresholds: dict[str, float],
) -> dict[str, Any]:
    labels = frame["binary_label"].to_numpy(dtype=np.int8)
    raw_scores = frame["raw_score"].to_numpy(dtype=np.float64)
    calibrated_scores = frame["calibrated_score"].to_numpy(dtype=np.float64)
    benign_mask = labels == 0
    attack_mask = labels == 1
    high_threshold = thresholds["engine1_high_threshold"]
    low_threshold = thresholds["engine1_low_threshold"]

    return {
        "group": group_name,
        "rows": int(frame.shape[0]),
        "benign_rows": int(np.sum(benign_mask)),
        "attack_rows": int(np.sum(attack_mask)),
        "raw_roc_auc": _safe_auc(labels, raw_scores),
        "calibrated_roc_auc": _safe_auc(labels, calibrated_scores),
        "engine1_block_fpr": float(np.mean(calibrated_scores[benign_mask] >= high_threshold)) if benign_mask.any() else 0.0,
        "engine1_alert_fpr": float(np.mean(calibrated_scores[benign_mask] >= low_threshold)) if benign_mask.any() else 0.0,
        "engine1_block_detection_rate": (
            float(np.mean(calibrated_scores[attack_mask] >= high_threshold)) if attack_mask.any() else None
        ),
        "engine1_alert_detection_rate": (
            float(np.mean(calibrated_scores[attack_mask] >= low_threshold)) if attack_mask.any() else None
        ),
        "families": _family_rows(frame),
        "source_files": _source_rows(frame),
    }


def run_phase3_score_diagnostic(args: argparse.Namespace) -> dict[str, Any]:
    bundle = _load_bundle(Path(args.bundle))
    groups: dict[str, list[Path]] = {}
    if args.train_data:
        groups["train"] = [Path(path) for path in args.train_data]
    if args.validation_data:
        groups["validation"] = [Path(path) for path in args.validation_data]
    if args.test_data:
        groups["test"] = [Path(path) for path in args.test_data]
    if not groups:
        raise ValueError("at least one of --train-data, --validation-data or --test-data is required")

    group_reports: list[dict[str, Any]] = []
    all_frames: list[pd.DataFrame] = []
    for group_name, paths in groups.items():
        frame = _score_records_for_paths(bundle, paths, args.label_column, args.chunksize)
        group_reports.append(_group_report(frame, group_name, bundle.thresholds))
        tagged = frame.copy()
        tagged["group"] = group_name
        all_frames.append(tagged)

    combined = pd.concat(all_frames, ignore_index=True)
    report = {
        "summary": {
            "bundle": str(args.bundle),
            "thresholds": bundle.thresholds,
            "groups": [row["group"] for row in group_reports],
            "overall_rows": int(combined.shape[0]),
            "overall_raw_roc_auc": _safe_auc(
                combined["binary_label"].to_numpy(dtype=np.int8),
                combined["raw_score"].to_numpy(dtype=np.float64),
            ),
            "overall_calibrated_roc_auc": _safe_auc(
                combined["binary_label"].to_numpy(dtype=np.int8),
                combined["calibrated_score"].to_numpy(dtype=np.float64),
            ),
        },
        "groups": group_reports,
    }
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Diagnose Phase 3.1 raw/calibrated score drift across datasets")
    parser.add_argument("--bundle", required=True, help="Model bundle path")
    parser.add_argument("--train-data", nargs="+", help="Optional CSV dataset paths used for training diagnostics")
    parser.add_argument("--validation-data", nargs="+", help="Optional CSV dataset paths used for validation diagnostics")
    parser.add_argument("--test-data", nargs="+", help="Optional CSV dataset paths used for test diagnostics")
    parser.add_argument("--label-column", default="Label", help="Label column name")
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--output-json", help="Optional JSON report output path")
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = _build_arg_parser()
    args = parser.parse_args()
    report = run_phase3_score_diagnostic(args)
    LOGGER.info("phase3 score diagnostic complete: %s", json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
