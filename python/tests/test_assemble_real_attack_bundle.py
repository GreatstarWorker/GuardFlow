import json
from pathlib import Path
import pickle
import sys

import pytest

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from assemble_real_attack_bundle import assemble_bundle  # noqa: E402
from train_model import IdentityScaler, ModelBundle  # noqa: E402


class _Engine1Model:
    def predict_proba(self, values):
        return [[0.1, 0.9] for _ in values]


class _Engine2Model:
    def score_samples(self, values):
        return [-0.2 for _ in values]


class _AttackClassifier:
    def predict_proba(self, values):
        return [[0.05, 0.95] for _ in values]


def test_assemble_bundle_replaces_attack_classifier_and_updates_config(tmp_path: Path):
    engine1_bundle_path = tmp_path / "engine1.pkl"
    classifier_path = tmp_path / "classifier.pkl"
    output_path = tmp_path / "guardflow.pkl"
    config_path = tmp_path / "config.json"

    bundle = ModelBundle(
        engine1_model=_Engine1Model(),
        scaler=IdentityScaler(),
        feature_list=["f1", "f2"],
        thresholds={"engine1_high_threshold": 0.8, "engine1_low_threshold": 0.6, "engine2_anomaly_threshold": 0.4},
        label_mapping={"0": "Benign", "1": "Attack"},
        engine2_model=_Engine2Model(),
        engine2_scaler=IdentityScaler(),
        active_feature_keys=["f1", "f2"],
        metadata={"algorithm": "xgboost.XGBClassifier", "engine2_available": True},
    )
    with engine1_bundle_path.open("wb") as handle:
        pickle.dump(bundle, handle)

    engine1_metadata_path = tmp_path / "engine1_metadata.json"
    engine1_metadata_path.write_text(
        json.dumps(
            {
                "model_path": str(engine1_bundle_path),
                "model_sha256": "old",
                "feature_list": ["f1", "f2"],
                "label_mapping": {"0": "Benign", "1": "Attack"},
                "thresholds": bundle.thresholds,
                "algorithm": "xgboost.XGBClassifier",
                "engine2_available": True,
            }
        ),
        encoding="utf-8",
    )

    with classifier_path.open("wb") as handle:
        pickle.dump(_AttackClassifier(), handle)
    classifier_metadata_path = tmp_path / "classifier_metadata.json"
    classifier_metadata_path.write_text(
        json.dumps(
            {
                "attack_classifier_feature_keys": ["f1", "f2"],
                "attack_classifier_label_mapping": {"0": "ddos_hoic", "1": "dos_hulk"},
                "attack_classifier_thresholds": {"default": 0.91},
                "attack_classifier_supported_types": ["ddos_hoic", "dos_hulk"],
                "attack_classifier_validation_metrics": {"supported_family_top1_accuracy": 0.99},
                "attack_classifier_ood_metrics": {"ood_attack_false_family_rate": 0.01},
                "attack_classifier_test_metrics": {"supported_family_top1_accuracy": 0.98},
                "attack_classifier_ood_test_metrics": {"ood_attack_false_family_rate": 0.02},
                "threshold_selection": {"threshold": 0.91},
                "training_config": {"random_state": 42},
            }
        ),
        encoding="utf-8",
    )

    config_path.write_text(json.dumps({"model_sha256": "stale"}), encoding="utf-8")
    args = type(
        "Args",
        (),
        {
            "engine1_bundle": str(engine1_bundle_path),
            "engine1_metadata": str(engine1_metadata_path),
            "attack_classifier_model": str(classifier_path),
            "attack_classifier_metadata": str(classifier_metadata_path),
            "output": str(output_path),
            "config": str(config_path),
        },
    )()

    result = assemble_bundle(args)

    with output_path.open("rb") as handle:
        merged = pickle.load(handle)

    assert hasattr(merged.attack_classifier_model, "predict_proba")
    assert merged.attack_classifier_feature_keys == ["f1", "f2"]
    assert merged.attack_classifier_label_mapping == {"0": "ddos_hoic", "1": "dos_hulk"}
    assert merged.attack_classifier_thresholds == {"default": 0.91}
    assert result["attack_classifier_supported_types"] == ["ddos_hoic", "dos_hulk"]
    assert result["attack_classifier_validation_metrics"]["supported_family_top1_accuracy"] == pytest.approx(0.99)
    assert result["attack_classifier_ood_metrics"]["ood_attack_false_family_rate"] == pytest.approx(0.01)
    assert json.loads(config_path.read_text(encoding="utf-8"))["model_sha256"] == result["model_sha256"]
