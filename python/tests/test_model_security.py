import importlib
import os
from pathlib import Path
import shutil
import sys

import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ROOT = REPO_ROOT / "python"
SERVICE_ROOT = PYTHON_ROOT / "service"
MODEL_PATH = PYTHON_ROOT / "model" / "guardflow_phase3.pkl"
TEMP_ROOT = PYTHON_ROOT / ".tmp-tests"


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


def _base_env():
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
        "ts": "2026-04-12T12:00:00Z",
        "features": {"f1": 1, "f2": 2},
    }
    record.update(overrides)
    return record


def _setup_temp_model() -> Path:
    TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    temp_path = TEMP_ROOT / "temp_model.pkl"
    shutil.copy2(MODEL_PATH, temp_path)
    return temp_path


def _cleanup_temp_root() -> None:
    if TEMP_ROOT.exists():
        shutil.rmtree(TEMP_ROOT)


class _Env:
    def __init__(self, env: dict[str, str]):
        self.env = env
        self._original: dict[str, str] | None = None

    def __enter__(self):
        self._original = os.environ.copy()
        os.environ.update(self.env)
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._original is None:
            return False
        os.environ.clear()
        os.environ.update(self._original)
        return False


class _IdentityScaler:
    def transform(self, values):
        return values


def test_allowlist_missing():
    env = _base_env() | {
        "MOCK": "0",
        "MODEL_SHA256": "deadbeef",
    }
    module = _reload_predictor(env)
    try:
        module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
    except RuntimeError as exc:
        assert "allowlist" in str(exc).lower()
    else:
        raise AssertionError("expected allowlist failure")


def test_allowlist_rejects_unknown_dir():
    env = _base_env() | {
        "MOCK": "0",
        "MODEL_SHA256": "deadbeef",
        "MODEL_ALLOWLIST_DIRS": "/tmp",
    }
    module = _reload_predictor(env)
    try:
        module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
    except RuntimeError as exc:
        assert "allowlist" in str(exc).lower()
    else:
        raise AssertionError("expected allowlist failure")


def test_allows_allowlisted_file():
    env = _base_env() | {
        "MOCK": "0",
        "MODEL_SHA256": "deadbeef",
        "MODEL_ALLOWLIST_FILES": str(MODEL_PATH),
    }
    module = _reload_predictor(env)
    try:
        module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
    except RuntimeError as exc:
        assert "hash" in str(exc).lower()
    else:
        raise AssertionError("expected hash failure after allowlist")


def test_mock_skips_trust_boundary():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")
    result = predictor.predict(_flow_record(ts=""))
    assert result.ts is not None
    assert result.final_decision == "benign"
    assert result.action == "pass"
    assert result.engine1_score == result.score
    assert result.engine2_score is None


def test_predictor_emits_known_attack_contract():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.1, 0.9] for _ in vectors]

    predictor.model = _Model()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.0,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.id == "flow-1"
    assert result.engine1_label == "Attack"
    assert result.engine1_score == 0.9
    assert result.final_decision == "known_attack"
    assert result.action == "block"
    assert result.reason_code == "E1_HIGH_CONFIDENCE"
    assert result.attack_type == "attack_uncertain"
    assert result.is_attack is True
    assert result.score == 0.9


def test_predictor_uses_attack_classifier_for_known_attack():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.1, 0.9] for _ in vectors]

    class _AttackClassifier:
        def predict_proba(self, vectors):
            return [[0.1, 0.9] for _ in vectors]

    predictor.model = _Model()
    predictor.attack_classifier_model = _AttackClassifier()
    predictor.attack_classifier_label_mapping = {"0": "bot", "1": "dos_hulk"}
    predictor.attack_classifier_thresholds = {"default": 0.85}
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.0,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.final_decision == "known_attack"
    assert result.action == "block"
    assert result.attack_type == "dos_hulk"


def test_predictor_uses_attack_classifier_with_numpy_probabilities():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Model:
        def predict_proba(self, vectors):
            return np.array([[0.1, 0.9] for _ in vectors], dtype=float)

    class _AttackClassifier:
        def predict_proba(self, vectors):
            return np.array([[0.01, 0.99] for _ in vectors], dtype=float)

    predictor.model = _Model()
    predictor.attack_classifier_model = _AttackClassifier()
    predictor.attack_classifier_label_mapping = {"0": "ddos_hoic", "1": "dos_hulk"}
    predictor.attack_classifier_thresholds = {"default": 0.95}
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.0,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.final_decision == "known_attack"
    assert result.action == "block"
    assert result.attack_type == "dos_hulk"


def test_predictor_outbound_whitelist_falls_back_for_invalid_attack_type(caplog):
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.1, 0.9] for _ in vectors]

    class _AttackClassifier:
        def predict_proba(self, vectors):
            return [[0.95] for _ in vectors]

    predictor.model = _Model()
    predictor.attack_classifier_model = _AttackClassifier()
    predictor.attack_classifier_label_mapping = {"0": "not_registered"}
    predictor.attack_classifier_thresholds = {"default": 0.85}
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.0,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    with caplog.at_level("ERROR", logger="guardflow.predictor"):
        result = predictor.predict(_flow_record())

    assert result.final_decision == "known_attack"
    assert result.attack_type == "attack_uncertain"
    assert "not in taxonomy allowlist" in caplog.text


def test_predictor_emits_suspect_attack_contract():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Model:
        def predict_proba(self, vectors):
            return [[0.3, 0.7] for _ in vectors]

    predictor.model = _Model()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.0,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.engine1_label == "Attack"
    assert result.final_decision == "suspect_attack"
    assert result.action == "alert"
    assert result.reason_code == "E1_LOW_CONFIDENCE_SUSPECT"
    assert result.attack_type == "attack_uncertain"
    assert result.is_attack is False
    assert result.score == 0.7


def test_predictor_routes_to_engine2_unknown_suspect():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Engine1Model:
        def predict_proba(self, vectors):
            return [[0.7, 0.3] for _ in vectors]

    class _Engine2Model:
        def score_samples(self, vectors):
            return [-0.9 for _ in vectors]

    predictor.model = _Engine1Model()
    predictor.engine2_model = _Engine2Model()
    predictor.engine2_scaler = _IdentityScaler()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.engine1_label == "Benign"
    assert result.engine1_score == 0.3
    assert result.engine2_score == 0.9
    assert result.final_decision == "unknown_suspect"
    assert result.action == "alert"
    assert result.reason_code == "E2_ANOMALY_DETECTED"
    assert result.attack_type == "unknown_anomaly"
    assert result.is_attack is False
    assert result.score == 0.9


def test_predictor_routes_to_engine2_benign():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    class _Engine1Model:
        def predict_proba(self, vectors):
            return [[0.7, 0.3] for _ in vectors]

    class _Engine2Model:
        def score_samples(self, vectors):
            return [-0.2 for _ in vectors]

    predictor.model = _Engine1Model()
    predictor.engine2_model = _Engine2Model()
    predictor.engine2_scaler = _IdentityScaler()
    predictor.thresholds = {
        "engine1_high_threshold": 0.8,
        "engine1_low_threshold": 0.6,
        "engine2_anomaly_threshold": 0.5,
    }
    predictor.label_mapping = {"0": "Benign", "1": "Attack"}

    result = predictor.predict(_flow_record())

    assert result.engine1_label == "Benign"
    assert result.engine1_score == 0.3
    assert result.engine2_score == 0.2
    assert result.final_decision == "benign"
    assert result.action == "pass"
    assert result.reason_code == "E2_BELOW_ANOMALY_THRESHOLD"
    assert result.attack_type == "normal"
    assert result.is_attack is False
    assert result.score == 0.2


def test_predictor_requires_flow_transport_fields():
    env = _base_env()
    module = _reload_predictor(env)
    predictor = module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], "")

    try:
        predictor.predict(_flow_record(src_port=None))
    except ValueError as exc:
        assert "src_port" in str(exc)
    else:
        raise AssertionError("expected src_port validation failure")


def test_rejects_group_writable():
    temp_path = _setup_temp_model()
    try:
        os.chmod(temp_path, 0o666)
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_FILES": str(temp_path),
            "MODEL_PATH": str(temp_path),
            "MODEL_DIR": str(temp_path.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "writable" in str(exc).lower()
        else:
            raise AssertionError("expected permission failure")
    finally:
        _cleanup_temp_root()


def test_rejects_owner_uid_mismatch():
    temp_path = _setup_temp_model()
    try:
        os.chmod(temp_path, 0o640)
        wrong_uid = str(os.getuid() + 1)
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_FILES": str(temp_path),
            "MODEL_OWNER_UID": wrong_uid,
            "MODEL_PATH": str(temp_path),
            "MODEL_DIR": str(temp_path.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "uid" in str(exc).lower()
        else:
            raise AssertionError("expected owner uid failure")
    finally:
        _cleanup_temp_root()


def test_allowlist_dir_allows_inside_path():
    temp_path = _setup_temp_model()
    try:
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_DIRS": str(temp_path.parent),
            "MODEL_PATH": str(temp_path),
            "MODEL_DIR": str(temp_path.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "hash" in str(exc).lower()
        else:
            raise AssertionError("expected hash failure after allowlist dir")
    finally:
        _cleanup_temp_root()


def test_rejects_model_dir_outside_path():
    temp_path = _setup_temp_model()
    try:
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_FILES": str(temp_path),
            "MODEL_PATH": str(temp_path),
            "MODEL_DIR": str(MODEL_PATH.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "model path must be within model directory" in str(exc).lower()
        else:
            raise AssertionError("expected model dir boundary failure")
    finally:
        _cleanup_temp_root()


def test_rejects_owner_gid_mismatch():
    temp_path = _setup_temp_model()
    try:
        os.chmod(temp_path, 0o640)
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_FILES": str(temp_path),
            "MODEL_OWNER_GID": str(os.getgid() + 1),
            "MODEL_PATH": str(temp_path),
            "MODEL_DIR": str(temp_path.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "gid" in str(exc).lower()
        else:
            raise AssertionError("expected owner gid failure")
    finally:
        _cleanup_temp_root()


def test_rejects_symlink_outside_model_dir():
    if not hasattr(os, "symlink"):
        return
    temp_path = _setup_temp_model()
    outside_path = TEMP_ROOT / "outside.pkl"
    symlink_path = TEMP_ROOT / "link.pkl"
    try:
        shutil.copy2(temp_path, outside_path)
        os.symlink(outside_path, symlink_path)
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_FILES": str(outside_path),
            "MODEL_PATH": str(symlink_path),
            "MODEL_DIR": str(temp_path.parent / "nested"),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "model path must be within model directory" in str(exc).lower()
        else:
            raise AssertionError("expected symlink boundary failure")
    finally:
        _cleanup_temp_root()
        for path in (symlink_path, outside_path):
            if path.exists() or path.is_symlink():
                path.unlink()

def test_rejects_non_regular_file_path():
    temp_path = _setup_temp_model()
    try:
        env = _base_env() | {
            "MOCK": "0",
            "MODEL_SHA256": "deadbeef",
            "MODEL_ALLOWLIST_DIRS": str(temp_path.parent),
            "MODEL_PATH": str(temp_path.parent),
            "MODEL_DIR": str(temp_path.parent),
        }
        module = _reload_predictor(env)
        try:
            module.Predictor(env["MODEL_PATH"], env["MODEL_DIR"], env["MODEL_SHA256"])
        except RuntimeError as exc:
            assert "regular file" in str(exc).lower()
        else:
            raise AssertionError("expected regular file boundary failure")
    finally:
        _cleanup_temp_root()


def test_rejects_invalid_active_feature_keys_subset():
    env = _base_env()
    module = _reload_predictor(env)

    class _Model:
        active_feature_keys = ["f3"]

    try:
        module.Predictor._active_feature_keys_from_model(_Model())
    except RuntimeError as exc:
        assert "subset" in str(exc).lower()
    else:
        raise AssertionError("expected active_feature_keys subset failure")


def test_attack_classifier_contract_requires_four_fields():
    env = _base_env()
    module = _reload_predictor(env)
    allowed = module.Predictor._load_taxonomy_keys(module.TAXONOMY_PATH)

    class _Model:
        attack_classifier_feature_keys = []
        attack_classifier_label_mapping = {}
        attack_classifier_thresholds = {"default": 0.85}

    try:
        module.Predictor._validate_attack_classifier_contract(_Model(), ["f1", "f2"], allowed)
    except RuntimeError as exc:
        assert "attack_classifier_model" in str(exc)
    else:
        raise AssertionError("expected missing attack_classifier_model failure")


def test_attack_classifier_contract_rejects_non_callable_model():
    env = _base_env()
    module = _reload_predictor(env)
    allowed = module.Predictor._load_taxonomy_keys(module.TAXONOMY_PATH)

    class _Model:
        attack_classifier_model = object()
        attack_classifier_feature_keys = []
        attack_classifier_label_mapping = {}
        attack_classifier_thresholds = {"default": 0.85}

    try:
        module.Predictor._validate_attack_classifier_contract(_Model(), ["f1", "f2"], allowed)
    except RuntimeError as exc:
        assert "predict_proba" in str(exc)
    else:
        raise AssertionError("expected attack classifier predict_proba failure")


def test_attack_classifier_contract_rejects_feature_keys_outside_active_subset():
    env = _base_env()
    module = _reload_predictor(env)
    allowed = module.Predictor._load_taxonomy_keys(module.TAXONOMY_PATH)

    class _Model:
        attack_classifier_model = None
        attack_classifier_feature_keys = ["f3"]
        attack_classifier_label_mapping = {}
        attack_classifier_thresholds = {"default": 0.85}

    try:
        module.Predictor._validate_attack_classifier_contract(_Model(), ["f1", "f2"], allowed)
    except RuntimeError as exc:
        assert "subset" in str(exc).lower()
    else:
        raise AssertionError("expected attack classifier feature subset failure")


def test_attack_classifier_contract_rejects_invalid_mapping_target():
    env = _base_env()
    module = _reload_predictor(env)
    allowed = module.Predictor._load_taxonomy_keys(module.TAXONOMY_PATH)

    class _Model:
        attack_classifier_model = None
        attack_classifier_feature_keys = []
        attack_classifier_label_mapping = {"0": "not_registered"}
        attack_classifier_thresholds = {"default": 0.85}

    try:
        module.Predictor._validate_attack_classifier_contract(_Model(), ["f1", "f2"], allowed)
    except RuntimeError as exc:
        assert "taxonomy" in str(exc).lower()
    else:
        raise AssertionError("expected attack classifier mapping taxonomy failure")


def test_attack_classifier_contract_rejects_missing_default_threshold():
    env = _base_env()
    module = _reload_predictor(env)
    allowed = module.Predictor._load_taxonomy_keys(module.TAXONOMY_PATH)

    class _Model:
        attack_classifier_model = None
        attack_classifier_feature_keys = []
        attack_classifier_label_mapping = {}
        attack_classifier_thresholds = {}

    try:
        module.Predictor._validate_attack_classifier_contract(_Model(), ["f1", "f2"], allowed)
    except RuntimeError as exc:
        assert "default" in str(exc)
    else:
        raise AssertionError("expected attack classifier default threshold failure")


def test_preflight_returns_runtime_contract_in_mock_mode():
    env = _base_env() | {
        "KAFKA_ADDR": "localhost:9092",
        "KAFKA_PARSED_TOPIC": "guardflow.parsed.flows",
        "KAFKA_RESULT_TOPIC": "guardflow.infer.results",
        "KAFKA_DLQ_TOPIC": "guardflow.infer.results.dlq",
    }
    module = _reload_predictor(env)
    module.KAFKA_AVAILABLE = True
    payload = module.Predictor.preflight(env["MODEL_PATH"], env["MODEL_DIR"], "")
    assert payload["mock_mode"] is True
    assert payload["active_feature_keys"] == ["f1", "f2"]
    assert payload["thresholds"]["engine1_high_threshold"] == 0.5
    assert payload["label_mapping"] == {"0": "Benign", "1": "Attack"}
    assert payload["engine2_enabled"] is False
    assert payload["attack_classifier_enabled"] is False
    assert payload["attack_classifier_feature_keys"] == []
    assert payload["attack_classifier_label_mapping"] == {}
    assert payload["attack_classifier_thresholds"] == {"default": 0.85}
    assert payload["parsed_topic"] == "guardflow.parsed.flows"
    assert payload["result_topic"] == "guardflow.infer.results"
    assert payload["dlq_topic"] == "guardflow.infer.results.dlq"


def test_prepare_model_imports_registers_legacy_main_aliases():
    env = _base_env()
    module = _reload_predictor(env)
    module.Predictor._prepare_model_imports()

    main_module = sys.modules.get("__main__")
    assert main_module is not None
    assert hasattr(main_module, "IdentityScaler")
    assert hasattr(main_module, "SigmoidCalibrator")
    assert hasattr(main_module, "ModelBundle")
