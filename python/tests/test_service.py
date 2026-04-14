import importlib
import os
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ROOT = REPO_ROOT / "python"
SERVICE_ROOT = PYTHON_ROOT / "service"
MODEL_PATH = PYTHON_ROOT / "model" / "guardflow_xgboost_strong_feature.pkl"


def _reload_predictor(env: dict[str, str]):
    original = os.environ.copy()
    os.environ.update(env)
    sys.path.insert(0, str(SERVICE_ROOT))
    try:
        module = importlib.import_module("predictor")
        return importlib.reload(module)
    finally:
        os.environ.clear()
        os.environ.update(original)
        if sys.path and sys.path[0] == str(SERVICE_ROOT):
            sys.path.pop(0)


def _base_env() -> dict[str, str]:
    return {
        "MOCK": "1",
        "FEATURE_KEYS": "f1,f2",
        "MODEL_PATH": str(MODEL_PATH),
        "MODEL_DIR": str(MODEL_PATH.parent),
    }


def _flow_record(**overrides):
    record = {
        "id": "flow-1",
        "src_ip": "1.1.1.1",
        "dst_ip": "2.2.2.2",
        "src_port": 12345,
        "dst_port": 443,
        "protocol": "TCP",
        "ts": "2026-04-14T12:00:00Z",
        "features": {"f1": 1.0, "f2": 2.0},
    }
    record.update(overrides)
    return record


class _IdentityScaler:
    def transform(self, values):
        return values


def test_thresholds_from_model_rejects_low_above_high():
    module = _reload_predictor(_base_env())

    class _Model:
        thresholds = {
            "engine1_high_threshold": 0.2,
            "engine1_low_threshold": 0.3,
            "engine2_anomaly_threshold": 0.4,
        }

    try:
        module.Predictor._thresholds_from_model(_Model())
    except RuntimeError as exc:
        assert "low_threshold" in str(exc)
    else:
        raise AssertionError("expected threshold ordering validation failure")


def test_predictor_emits_below_low_reason_without_engine2():
    module = _reload_predictor(_base_env())
    predictor = module.Predictor(str(MODEL_PATH), str(MODEL_PATH.parent), "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.97, 0.03] for _ in vectors]

    predictor.model = _Model()
    predictor.engine2_model = None
    predictor.engine2_scaler = None
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.4,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.final_decision == "benign"
    assert result.action == "pass"
    assert result.reason_code == "E1_BELOW_LOW_THRESHOLD"
    assert result.engine2_score is None
    assert result.is_attack is False
    assert result.id == "flow-1"


def test_predictor_generates_fallback_id_from_flow_tuple():
    module = _reload_predictor(_base_env())
    predictor = module.Predictor(str(MODEL_PATH), str(MODEL_PATH.parent), "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.1, 0.9] for _ in vectors]

    predictor.model = _Model()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    record = _flow_record(id="", ts="2026-04-14T12:00:00Z")
    result = predictor.predict(record)

    assert result.id == "1.1.1.1-12345-2.2.2.2-443-TCP-2026-04-14T12:00:00Z"
    assert result.reason_code == "E1_HIGH_CONFIDENCE"


def test_predictor_uses_engine2_reason_codes_when_routed():
    module = _reload_predictor(_base_env())
    predictor = module.Predictor(str(MODEL_PATH), str(MODEL_PATH.parent), "")

    class _Engine1Model:
        def predict_proba(self, vectors):
            return [[0.8, 0.2] for _ in vectors]

    class _Engine2Model:
        def score_samples(self, vectors):
            return [-0.9 for _ in vectors]

    predictor.model = _Engine1Model()
    predictor.engine2_model = _Engine2Model()
    predictor.engine2_scaler = _IdentityScaler()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.4,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.final_decision == "unknown_suspect"
    assert result.action == "alert"
    assert result.reason_code == "E2_ANOMALY_DETECTED"
    assert result.engine2_score == 0.9


def test_predictor_uses_engine2_below_threshold_reason_when_routed_but_clean():
    module = _reload_predictor(_base_env())
    predictor = module.Predictor(str(MODEL_PATH), str(MODEL_PATH.parent), "")

    class _Engine1Model:
        def predict_proba(self, vectors):
            return [[0.8, 0.2] for _ in vectors]

    class _Engine2Model:
        def score_samples(self, vectors):
            return [-0.2 for _ in vectors]

    predictor.model = _Engine1Model()
    predictor.engine2_model = _Engine2Model()
    predictor.engine2_scaler = _IdentityScaler()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.4,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.final_decision == "benign"
    assert result.action == "pass"
    assert result.reason_code == "E2_BELOW_ANOMALY_THRESHOLD"
    assert result.engine2_score == 0.2
