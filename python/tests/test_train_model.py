import json
from pathlib import Path
import sys

import numpy as np
import pytest

PYTHON_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_ROOT))

from train_model import (  # noqa: E402
    ModelBundle,
    _evaluate,
    compute_sha256,
    extract_features,
    normalize_label,
    update_config,
)


class _IdentityScaler:
    def transform(self, values):
        return np.array(values, dtype=float)


class _ScoreModel:
    def __init__(self, scores):
        self._scores = np.array(scores, dtype=float)

    def score_samples(self, _values):
        return self._scores


def test_evaluate_single_class_returns_none():
    model = _ScoreModel(scores=[0.1, 0.2, 0.3])
    result = _evaluate(model, np.zeros((3, 1)), np.array([0, 0, 0]))
    assert result == {"roc_auc": None, "average_precision": None}


def test_extract_features_happy_path():
    row = {"f1": "1.5", "f2": "2"}
    assert extract_features(row, ["f1", "f2"]) == [1.5, 2.0]


def test_extract_features_missing_key():
    row = {"f1": "1"}
    with pytest.raises(ValueError):
        extract_features(row, ["f1", "f2"])


def test_extract_features_invalid_value():
    row = {"f1": "abc", "f2": "2"}
    with pytest.raises(ValueError):
        extract_features(row, ["f1", "f2"])


def test_extract_features_ignores_extra():
    row = {"f1": "1", "f2": "2", "extra": "3"}
    assert extract_features(row, ["f2", "f1"]) == [2.0, 1.0]


def test_normalize_label_benign():
    assert normalize_label("BENIGN") == 0


def test_normalize_label_attack():
    assert normalize_label("DoS") == 1


def test_normalize_label_invalid():
    with pytest.raises(ValueError):
        normalize_label("unknown")


def test_model_bundle_predict_proba_scales():
    scaler = _IdentityScaler()
    model = _ScoreModel(scores=[-1.0, 0.0, 1.0])
    bundle = ModelBundle(model=model, scaler=scaler, min_score=-1.0, max_score=1.0)
    proba = bundle.predict_proba([[0.0], [1.0], [2.0]])
    assert proba == [[1.0, 0.0], [0.5, 0.5], [0.0, 1.0]]


def test_model_bundle_rejects_empty_array():
    scaler = _IdentityScaler()
    model = _ScoreModel(scores=[])
    bundle = ModelBundle(model=model, scaler=scaler, min_score=0.0, max_score=1.0)
    with pytest.raises(ValueError):
        bundle.predict_proba(np.array([]))


def test_compute_sha256(tmp_path: Path):
    target = tmp_path / "sample.txt"
    target.write_text("abc", encoding="utf-8")
    assert (
        compute_sha256(target)
        == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_update_config_updates_only_target(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"raw_topic": "a", "model_sha256": "old"}))
    updated = update_config(config_path, {"model_sha256": "new"})
    assert updated == {"raw_topic": "a", "model_sha256": "new"}
    assert json.loads(config_path.read_text()) == updated
