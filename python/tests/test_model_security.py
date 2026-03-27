import importlib
import os
from pathlib import Path
import shutil
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ROOT = REPO_ROOT / "python"
SERVICE_ROOT = PYTHON_ROOT / "service"
MODEL_PATH = PYTHON_ROOT / "model" / "mock_model.pkl"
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
    result = predictor.predict(
        {"src_ip": "1.1.1.1", "dst_ip": "2.2.2.2", "ts": "", "features": {"f1": 1, "f2": 2}}
    )
    assert result.ts is not None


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


def test_preflight_returns_runtime_contract_in_mock_mode():
    env = _base_env() | {
        "KAFKA_ADDR": "localhost:9092",
        "KAFKA_PARSED_TOPIC": "guardflow.parsed.flows",
        "KAFKA_RESULT_TOPIC": "guardflow.infer.results",
        "KAFKA_DLQ_TOPIC": "guardflow.infer.results.dlq",
    }
    module = _reload_predictor(env)
    payload = module.Predictor.preflight(env["MODEL_PATH"], env["MODEL_DIR"], "")
    assert payload["mock_mode"] is True
    assert payload["active_feature_keys"] == ["f1", "f2"]
    assert payload["parsed_topic"] == "guardflow.parsed.flows"
    assert payload["result_topic"] == "guardflow.infer.results"
    assert payload["dlq_topic"] == "guardflow.infer.results.dlq"
