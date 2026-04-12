from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from train_model import (
    FEATURE_KEYS,
    _build_feature_frame,
    _normalize_columns,
    _source_columns,
)

LOGGER = logging.getLogger("guardflow.feature_diagnostic")

DIAGNOSTIC_FEATURE_KEYS = [
    "fwd_iat_min",
    "fwd_iat_max",
    "fwd_iat_std",
    "bwd_iat_min",
    "bwd_iat_max",
    "bwd_iat_std",
    "active_mean",
    "active_max",
    "active_min",
    "active_std",
    "idle_mean",
    "idle_max",
    "idle_min",
    "idle_std",
    "subflow_fwd_bytes",
    "subflow_bwd_bytes",
    "fwd_pkt_len_max",
    "fwd_pkt_len_min",
    "bwd_pkt_len_max",
    "bwd_pkt_len_min",
]


def _normalize_diagnostic_label(label: str) -> str | None:
    normalized = str(label).strip().lower()
    if normalized == "benign":
        return "Benign"
    if normalized.replace(" ", "").replace("-", "") in {"infilteration", "infiltration"}:
        return "Infilteration"
    if normalized.startswith("infil"):
        return "Infilteration"
    return None


def _quantiles(values: pd.Series) -> dict[str, float]:
    return {
        "p10": float(values.quantile(0.10)),
        "p50": float(values.quantile(0.50)),
        "p90": float(values.quantile(0.90)),
    }


def _distribution_summary(frame: pd.DataFrame, feature: str) -> dict[str, Any]:
    benign = frame.loc[frame["diagnostic_label"] == "Benign", feature]
    infiltration = frame.loc[frame["diagnostic_label"] == "Infilteration", feature]
    return {
        "benign": {
            "count": int(benign.shape[0]),
            "mean": float(benign.mean()),
            "std": float(benign.std(ddof=0)),
            **_quantiles(benign),
        },
        "infilteration": {
            "count": int(infiltration.shape[0]),
            "mean": float(infiltration.mean()),
            "std": float(infiltration.std(ddof=0)),
            **_quantiles(infiltration),
        },
    }


def _feature_auc_rows(frame: pd.DataFrame, feature_keys: list[str]) -> list[dict[str, Any]]:
    labels = frame["target"].to_numpy(dtype=np.int8)
    rows: list[dict[str, Any]] = []
    for feature in feature_keys:
        raw_auc = float(roc_auc_score(labels, frame[feature].to_numpy(dtype=np.float64)))
        separability_auc = max(raw_auc, 1.0 - raw_auc)
        rows.append(
            {
                "feature": feature,
                "auc": raw_auc,
                "separability_auc": float(separability_auc),
                "distribution": _distribution_summary(frame, feature),
            }
        )
    rows.sort(key=lambda item: item["separability_auc"], reverse=True)
    return rows


def _feature_importance_rows(
    model: ExtraTreesClassifier,
    x_test: np.ndarray,
    y_test: np.ndarray,
    feature_keys: list[str],
    random_state: int,
) -> list[dict[str, Any]]:
    result = permutation_importance(
        model,
        x_test,
        y_test,
        n_repeats=5,
        random_state=random_state,
        scoring="roc_auc",
    )
    rows = []
    for feature, mean_value, std_value in zip(feature_keys, result.importances_mean, result.importances_std):
        rows.append(
            {
                "feature": feature,
                "importance_mean": float(mean_value),
                "importance_std": float(std_value),
            }
        )
    rows.sort(key=lambda item: item["importance_mean"], reverse=True)
    return rows


def _train_diagnostic_model(
    frame: pd.DataFrame,
    feature_keys: list[str],
    random_state: int,
) -> dict[str, Any]:
    x = frame[feature_keys].to_numpy(dtype=np.float64)
    y = frame["target"].to_numpy(dtype=np.int8)
    x_train, x_test, y_train, y_test = train_test_split(
        x,
        y,
        test_size=0.30,
        random_state=random_state,
        stratify=y,
    )
    model = ExtraTreesClassifier(
        n_estimators=200,
        random_state=random_state,
        class_weight="balanced",
        n_jobs=-1,
    )
    model.fit(x_train, y_train)
    scores = model.predict_proba(x_test)[:, 1]
    predictions = scores >= 0.5
    benign_mask = y_test == 0
    infiltration_mask = y_test == 1
    return {
        "train_rows": int(x_train.shape[0]),
        "test_rows": int(x_test.shape[0]),
        "roc_auc": float(roc_auc_score(y_test, scores)),
        "fpr": float(np.mean(predictions[benign_mask])) if np.any(benign_mask) else 0.0,
        "fnr": float(np.mean(~predictions[infiltration_mask])) if np.any(infiltration_mask) else 0.0,
        "importance": _feature_importance_rows(model, x_test, y_test, feature_keys, random_state),
    }


def _load_diagnostic_frame(
    paths: Iterable[Path],
    label_column: str,
    chunksize: int,
    max_rows_per_class: int | None = None,
) -> pd.DataFrame:
    usecols = _source_columns(label_column)
    frames: list[pd.DataFrame] = []
    collected_counts = {"Benign": 0, "Infilteration": 0}
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"dataset not found: {path}")
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=chunksize, low_memory=False):
            normalized = _normalize_columns(chunk)
            labels = normalized[label_column.strip()].astype(str).str.strip()
            normalized["diagnostic_label"] = labels.map(_normalize_diagnostic_label)
            filtered = normalized.loc[normalized["diagnostic_label"].notna()].copy()
            if filtered.empty:
                continue
            if max_rows_per_class is not None:
                sampled_parts: list[pd.DataFrame] = []
                for family in ("Benign", "Infilteration"):
                    remaining = max_rows_per_class - collected_counts[family]
                    if remaining <= 0:
                        continue
                    family_rows = filtered.loc[filtered["diagnostic_label"] == family].head(remaining)
                    if family_rows.empty:
                        continue
                    collected_counts[family] += int(family_rows.shape[0])
                    sampled_parts.append(family_rows)
                if not sampled_parts:
                    continue
                filtered = pd.concat(sampled_parts, ignore_index=True)
            features = _build_feature_frame(filtered, FEATURE_KEYS)
            filtered = filtered.reset_index(drop=True)
            filtered = pd.concat([filtered, features[DIAGNOSTIC_FEATURE_KEYS].reset_index(drop=True)], axis=1)
            filtered["target"] = (filtered["diagnostic_label"] == "Infilteration").astype(np.int8)
            frames.append(filtered)
            if max_rows_per_class is not None and all(
                collected_counts[family] >= max_rows_per_class for family in collected_counts
            ):
                break
        if max_rows_per_class is not None and all(
            collected_counts[family] >= max_rows_per_class for family in collected_counts
        ):
            break
    if not frames:
        raise ValueError("no Benign/Infilteration samples found in diagnostic dataset")
    frame = pd.concat(frames, ignore_index=True)
    class_counts = frame["diagnostic_label"].value_counts()
    if class_counts.get("Benign", 0) == 0 or class_counts.get("Infilteration", 0) == 0:
        raise ValueError("diagnostic dataset must contain both Benign and Infilteration samples")
    return frame


def run_diagnostic(args: argparse.Namespace) -> dict[str, Any]:
    frame = _load_diagnostic_frame(
        [Path(path) for path in args.input_data],
        args.label_column,
        args.chunksize,
        getattr(args, "max_rows_per_class", None),
    )
    feature_auc = _feature_auc_rows(frame, DIAGNOSTIC_FEATURE_KEYS)
    best_feature = feature_auc[0]
    model_metrics = _train_diagnostic_model(frame, DIAGNOSTIC_FEATURE_KEYS, args.random_state)
    gate_reasons: list[str] = []
    if best_feature["separability_auc"] > args.auc_threshold:
        gate_reasons.append(f"best_feature_auc>{args.auc_threshold}")
    if model_metrics["fnr"] < args.fnr_threshold:
        gate_reasons.append(f"diagnostic_model_fnr<{args.fnr_threshold}")

    report = {
        "summary": {
            "rows": int(frame.shape[0]),
            "benign_rows": int((frame["diagnostic_label"] == "Benign").sum()),
            "infilteration_rows": int((frame["diagnostic_label"] == "Infilteration").sum()),
            "feature_count": len(DIAGNOSTIC_FEATURE_KEYS),
            "best_feature": best_feature["feature"],
            "best_feature_auc": best_feature["separability_auc"],
            "diagnostic_model_fnr": model_metrics["fnr"],
            "diagnostic_model_fpr": model_metrics["fpr"],
            "diagnostic_model_roc_auc": model_metrics["roc_auc"],
            "gate_passed": bool(gate_reasons),
            "gate_reasons": gate_reasons,
            "auc_threshold": args.auc_threshold,
            "fnr_threshold": args.fnr_threshold,
        },
        "single_feature_auc": feature_auc,
        "diagnostic_model": model_metrics,
    }
    if args.output_json:
        output_path = Path(args.output_json)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Diagnose Benign vs Infilteration feature gain before full retraining")
    parser.add_argument("--input-data", nargs="+", required=True, help="CSV dataset paths for diagnostic analysis")
    parser.add_argument("--label-column", default="Label", help="Label column name")
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--auc-threshold", type=float, default=0.55)
    parser.add_argument("--fnr-threshold", type=float, default=0.80)
    parser.add_argument("--max-rows-per-class", type=int, help="Optional cap for Benign/Infilteration rows per class")
    parser.add_argument("--output-json", help="Optional JSON report output path")
    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    parser = _build_arg_parser()
    args = parser.parse_args()
    report = run_diagnostic(args)
    LOGGER.info("feature diagnostic complete: %s", json.dumps(report["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
