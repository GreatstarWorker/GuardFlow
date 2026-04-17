from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
from typing import Any

from eval_framework import _load_bundle
from train_model import (
    ModelBundle,
    _save_bundle,
    _write_metadata,
    compute_sha256,
    load_attack_classifier_artifacts,
    update_config,
)


def _load_base_metadata(bundle_path: Path, metadata_path: Path | None) -> dict[str, Any]:
    resolved_path = metadata_path or bundle_path.with_name(f"{bundle_path.stem}_metadata.json")
    if not resolved_path.exists():
        raise FileNotFoundError(f"base metadata not found: {resolved_path}")
    with resolved_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("base metadata must contain a JSON object")
    return payload


def assemble_bundle(args: argparse.Namespace) -> dict[str, Any]:
    bundle_path = Path(args.engine1_bundle)
    output_path = Path(args.output)
    base_bundle = _load_bundle(bundle_path)
    if not isinstance(base_bundle, ModelBundle):
        raise TypeError("engine1 bundle must deserialize to train_model.ModelBundle")
    base_metadata = _load_base_metadata(
        bundle_path,
        Path(args.engine1_metadata) if getattr(args, "engine1_metadata", None) else None,
    )
    attack_classifier = load_attack_classifier_artifacts(
        Path(args.attack_classifier_model),
        Path(args.attack_classifier_metadata) if getattr(args, "attack_classifier_metadata", None) else None,
        base_bundle.active_feature_keys or base_bundle.feature_list,
    )

    merged_bundle = replace(
        base_bundle,
        attack_classifier_model=attack_classifier["model"],
        attack_classifier_feature_keys=attack_classifier["feature_keys"],
        attack_classifier_label_mapping=attack_classifier["label_mapping"],
        attack_classifier_thresholds=attack_classifier["thresholds"],
        metadata={**base_bundle.metadata, **attack_classifier["metadata"]},
    )

    _save_bundle(merged_bundle, output_path)
    sha256 = compute_sha256(output_path)
    metadata = {
        **base_metadata,
        "model_path": str(output_path),
        "model_sha256": sha256,
        "feature_list": merged_bundle.feature_list,
        "label_mapping": merged_bundle.label_mapping,
        "thresholds": merged_bundle.thresholds,
        **merged_bundle.metadata,
    }
    metadata_path = _write_metadata(output_path, metadata)
    update_config(Path(args.config), {"model_sha256": sha256})
    return {
        **metadata,
        "metadata_path": str(metadata_path),
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Assemble a GuardFlow bundle with a real attack classifier artifact")
    parser.add_argument("--engine1-bundle", required=True, help="Existing engine1/engine2 bundle path")
    parser.add_argument(
        "--engine1-metadata",
        help="Optional metadata JSON for the existing bundle; defaults to <bundle>_metadata.json",
    )
    parser.add_argument("--attack-classifier-model", required=True, help="Real attack classifier pickle artifact")
    parser.add_argument(
        "--attack-classifier-metadata",
        help="Optional metadata JSON for the attack classifier; defaults to <model>_metadata.json",
    )
    parser.add_argument("--output", default="python/model/guardflow.pkl", help="Output bundle path")
    parser.add_argument("--config", default="./config.json", help="Config JSON path to update")
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    result = assemble_bundle(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
