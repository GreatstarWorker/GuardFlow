import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
import pickle
import signal
import threading
from typing import Any, Dict, Optional
import sys

import numpy as np

try:
    from kafka import KafkaConsumer, KafkaProducer, TopicPartition
    from kafka.errors import KafkaTimeoutError
    from kafka.structs import OffsetAndMetadata
    KAFKA_AVAILABLE = True
except ModuleNotFoundError:
    KafkaConsumer = Any  # type: ignore[assignment]
    KafkaProducer = Any  # type: ignore[assignment]
    TopicPartition = Any  # type: ignore[assignment]
    OffsetAndMetadata = Any  # type: ignore[assignment]

    class KafkaTimeoutError(Exception):
        pass

    KAFKA_AVAILABLE = False

PARSED_TOPIC = os.getenv("KAFKA_PARSED_TOPIC", "guardflow.parsed.flows")
RESULT_TOPIC = os.getenv("KAFKA_RESULT_TOPIC", "guardflow.infer.results")
DLQ_TOPIC = os.getenv("KAFKA_DLQ_TOPIC", "guardflow.infer.results.dlq")
BOOTSTRAP = os.getenv("KAFKA_ADDR", "localhost:9092")
MODEL_PATH = os.getenv("MODEL_PATH", "./python/model/guardflow.pkl")
MODEL_SHA256 = os.getenv("MODEL_SHA256", "").strip()
MODEL_DIR = os.getenv("MODEL_DIR", "./python/model")
MODEL_ALLOWLIST_DIRS = os.getenv("MODEL_ALLOWLIST_DIRS", "").strip()
MODEL_ALLOWLIST_FILES = os.getenv("MODEL_ALLOWLIST_FILES", "").strip()
MODEL_OWNER_UID = os.getenv("MODEL_OWNER_UID", "").strip()
MODEL_OWNER_GID = os.getenv("MODEL_OWNER_GID", "").strip()
FEATURE_KEYS = [key.strip() for key in os.getenv("FEATURE_KEYS", "").split(",") if key.strip()]
MOCK_MODE = os.getenv("MOCK", "0").strip() == "1"
TAXONOMY_PATH = os.getenv(
    "TAXONOMY_PATH",
    os.path.realpath(os.path.join(os.path.dirname(__file__), "..", "..", "taxonomy.json")),
)
ATTACK_TYPE_UNCERTAIN = "attack_uncertain"
UNKNOWN_ANOMALY = "unknown_anomaly"
BENIGN_ATTACK_TYPE = "normal"

logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("guardflow.predictor")


@dataclass(frozen=True)
class InferResult:
    id: str
    ts: Optional[str]
    src_ip: str
    dst_ip: str
    src_port: int
    dst_port: int
    protocol: str
    attack_type: str
    engine1_label: str
    engine1_score: float
    engine2_score: Optional[float]
    final_decision: str
    action: str
    reason_code: str
    is_attack: bool
    score: float


class MockModel:
    attack_classifier_model = None
    attack_classifier_feature_keys: list[str] = []
    attack_classifier_label_mapping: dict[str, str] = {}
    attack_classifier_thresholds = {"default": 0.85}

    def predict_proba(self, vectors: list[list[float]]) -> list[list[float]]:
        results: list[list[float]] = []
        for vector in vectors:
            base = sum(float(value) for value in vector)
            score = (base % 100) / 100
            if score < 0.01:
                score = 0.01
            if score > 0.99:
                score = 0.99
            results.append([1 - score, score])
        return results


class Predictor:
    def __init__(self, model_path: str, model_dir: str, expected_hash: str) -> None:
        model, active_feature_keys = self.load_and_validate(model_path, model_dir, expected_hash)
        self.model = model
        self.active_feature_keys = active_feature_keys
        self.thresholds = self._thresholds_from_model(model)
        self.label_mapping = self._label_mapping_from_model(model)
        self.engine2_model = getattr(model, "engine2_model", None)
        self.engine2_scaler = getattr(model, "engine2_scaler", None)
        self.allowed_attack_types = self._load_taxonomy_keys(TAXONOMY_PATH)
        self._validate_attack_classifier_contract(model, active_feature_keys, self.allowed_attack_types)
        self.attack_classifier_model = getattr(model, "attack_classifier_model", None)
        self.attack_classifier_feature_keys = list(getattr(model, "attack_classifier_feature_keys", []))
        self.attack_classifier_label_mapping = self._attack_classifier_label_mapping_from_model(model)
        self.attack_classifier_thresholds = self._attack_classifier_thresholds_from_model(model)

    @staticmethod
    def _active_feature_keys_from_model(model: Any) -> list[str]:
        active_feature_keys = list(getattr(model, "active_feature_keys", FEATURE_KEYS))
        if not active_feature_keys:
            raise RuntimeError("model active_feature_keys must not be empty")
        if any(key not in FEATURE_KEYS for key in active_feature_keys):
            raise RuntimeError("model active_feature_keys must be a subset of FEATURE_KEYS")
        return active_feature_keys

    @classmethod
    def _thresholds_from_model(cls, model: Any) -> dict[str, float]:
        raw_thresholds = getattr(model, "thresholds", None)
        if raw_thresholds is None:
            return {
                "engine1_high_threshold": 0.5,
                "engine1_low_threshold": 0.5,
                "engine2_anomaly_threshold": 0.0,
            }
        if not isinstance(raw_thresholds, dict):
            raise RuntimeError("model thresholds must be a dict")
        thresholds: dict[str, float] = {}
        defaults = {
            "engine1_high_threshold": 0.5,
            "engine1_low_threshold": 0.5,
            "engine2_anomaly_threshold": 0.0,
        }
        for key, default in defaults.items():
            value = raw_thresholds.get(key, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise RuntimeError(f"model threshold {key} must be numeric")
            thresholds[key] = float(value)
        if thresholds["engine1_low_threshold"] > thresholds["engine1_high_threshold"]:
            raise RuntimeError("engine1_low_threshold must be <= engine1_high_threshold")
        return thresholds

    @staticmethod
    def _label_mapping_from_model(model: Any) -> dict[str, str]:
        raw_mapping = getattr(model, "label_mapping", None)
        if raw_mapping is None:
            return {"0": "Benign", "1": "Attack"}
        if not isinstance(raw_mapping, dict):
            raise RuntimeError("model label_mapping must be a dict")
        mapping = {str(key): str(value) for key, value in raw_mapping.items()}
        if "1" not in mapping:
            mapping["1"] = "Attack"
        if "0" not in mapping:
            mapping["0"] = "Benign"
        return mapping

    @staticmethod
    def _attack_classifier_label_mapping_from_model(model: Any) -> dict[str, str]:
        raw_mapping = getattr(model, "attack_classifier_label_mapping")
        if not isinstance(raw_mapping, dict):
            raise RuntimeError("model attack_classifier_label_mapping must be a dict")
        return {str(key): str(value) for key, value in raw_mapping.items()}

    @staticmethod
    def _attack_classifier_thresholds_from_model(model: Any) -> dict[str, float]:
        raw_thresholds = getattr(model, "attack_classifier_thresholds")
        if not isinstance(raw_thresholds, dict):
            raise RuntimeError("model attack_classifier_thresholds must be a dict")
        value = raw_thresholds.get("default")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise RuntimeError("model attack_classifier_thresholds.default must be numeric")
        return {"default": float(value)}

    @staticmethod
    def _load_taxonomy_keys(path: str) -> set[str]:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                items = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"failed to load taxonomy: {exc}") from exc
        if not isinstance(items, list):
            raise RuntimeError("taxonomy must be a list")
        allowed: set[str] = set()
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("key"), str):
                raise RuntimeError("taxonomy items must contain string key")
            allowed.add(item["key"])
        if ATTACK_TYPE_UNCERTAIN not in allowed or UNKNOWN_ANOMALY not in allowed:
            raise RuntimeError("taxonomy must include fallback attack types")
        return allowed

    @classmethod
    def _validate_attack_classifier_contract(
        cls,
        model: Any,
        active_feature_keys: list[str],
        allowed_attack_types: set[str],
    ) -> dict[str, Any]:
        required_fields = (
            "attack_classifier_model",
            "attack_classifier_feature_keys",
            "attack_classifier_label_mapping",
            "attack_classifier_thresholds",
        )
        for field_name in required_fields:
            if not hasattr(model, field_name):
                raise RuntimeError(f"model {field_name} is required")

        classifier_model = getattr(model, "attack_classifier_model")
        if classifier_model is not None and not hasattr(classifier_model, "predict_proba"):
            raise RuntimeError("model attack_classifier_model must support predict_proba when configured")

        raw_feature_keys = getattr(model, "attack_classifier_feature_keys")
        if not isinstance(raw_feature_keys, list):
            raise RuntimeError("model attack_classifier_feature_keys must be a list")
        attack_feature_keys = [str(key) for key in raw_feature_keys]
        unknown_keys = [key for key in attack_feature_keys if key not in active_feature_keys]
        if unknown_keys:
            raise RuntimeError("model attack_classifier_feature_keys must be a subset of active_feature_keys")

        label_mapping = cls._attack_classifier_label_mapping_from_model(model)
        for label in label_mapping.values():
            if label not in allowed_attack_types:
                raise RuntimeError(f"model attack_classifier_label_mapping target {label!r} is not in taxonomy")

        thresholds = cls._attack_classifier_thresholds_from_model(model)
        return {
            "attack_classifier_enabled": classifier_model is not None,
            "attack_classifier_feature_keys": attack_feature_keys,
            "attack_classifier_label_mapping": label_mapping,
            "attack_classifier_thresholds": thresholds,
        }

    @classmethod
    def load_and_validate(cls, model_path: str, model_dir: str, expected_hash: str) -> tuple[Any, list[str]]:
        model_path_real = os.path.realpath(model_path)
        model_dir_real = os.path.realpath(model_dir)
        if os.path.commonpath([model_path_real, model_dir_real]) != model_dir_real:
            raise RuntimeError("model path must be within model directory")
        if not expected_hash and not MOCK_MODE:
            raise RuntimeError("MODEL_SHA256 is required")
        if not FEATURE_KEYS:
            raise RuntimeError("FEATURE_KEYS is required")
        if MOCK_MODE:
            return MockModel(), FEATURE_KEYS
        cls._enforce_trust_boundary(model_path_real)
        try:
            with open(model_path_real, "rb") as f:
                payload = f.read()
            cls._verify_hash(payload, expected_hash)
            cls._prepare_model_imports()
            model = pickle.loads(payload)
        except (OSError, pickle.UnpicklingError, ImportError, RuntimeError) as exc:
            raise RuntimeError(f"failed to load model: {exc}") from exc
        return model, cls._active_feature_keys_from_model(model)

    @classmethod
    def preflight(cls, model_path: str, model_dir: str, expected_hash: str) -> dict[str, Any]:
        if not KAFKA_AVAILABLE:
            raise RuntimeError("kafka-python is required for runtime")
        model, active_feature_keys = cls.load_and_validate(model_path, model_dir, expected_hash)
        allowed_attack_types = cls._load_taxonomy_keys(TAXONOMY_PATH)
        attack_classifier_contract = cls._validate_attack_classifier_contract(
            model,
            active_feature_keys,
            allowed_attack_types,
        )
        model_path_real = os.path.realpath(model_path)
        return {
            "model_path": model_path_real,
            "model_sha256": expected_hash,
            "active_feature_keys": active_feature_keys,
            "thresholds": cls._thresholds_from_model(model),
            "label_mapping": cls._label_mapping_from_model(model),
            "engine2_enabled": getattr(model, "engine2_model", None) is not None,
            **attack_classifier_contract,
            "mock_mode": MOCK_MODE,
            "model_type": type(model).__name__,
            "kafka_addr": BOOTSTRAP,
            "parsed_topic": PARSED_TOPIC,
            "result_topic": RESULT_TOPIC,
            "dlq_topic": DLQ_TOPIC,
        }

    @staticmethod
    def _parse_allowlist(raw: str) -> list[str]:
        entries = [item.strip() for item in raw.split(",") if item.strip()]
        return [os.path.realpath(entry) for entry in entries]

    @staticmethod
    def _parse_optional_int(value: str, label: str) -> Optional[int]:
        if not value:
            return None
        try:
            return int(value)
        except ValueError as exc:
            raise RuntimeError(f"{label} must be an integer") from exc

    @staticmethod
    def _register_legacy_main_aliases(module: Any) -> None:
        main_module = sys.modules.get("__main__")
        if main_module is None:
            return
        for name in ("IdentityScaler", "SigmoidCalibrator", "MockAttackClassifier", "ModelBundle"):
            if not hasattr(main_module, name):
                setattr(main_module, name, getattr(module, name))

    @staticmethod
    def _prepare_model_imports() -> None:
        repo_root = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
        module_path = os.path.join(repo_root, "train_model.py")
        if not os.path.isfile(module_path):
            raise RuntimeError("train_model.py not found")
        existing = sys.modules.get("train_model")
        if existing is not None:
            existing_path = getattr(existing, "__file__", "")
            if existing_path and os.path.realpath(existing_path) == module_path:
                Predictor._register_legacy_main_aliases(existing)
                return
            sys.modules.pop("train_model", None)
            raise RuntimeError("train_model module path mismatch")
        import importlib.util

        spec = importlib.util.spec_from_file_location("train_model", module_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("failed to load train_model module")
        module = importlib.util.module_from_spec(spec)
        sys.modules["train_model"] = module
        try:
            spec.loader.exec_module(module)
            Predictor._register_legacy_main_aliases(module)
        except Exception:
            sys.modules.pop("train_model", None)
            raise

    @staticmethod
    def _enforce_trust_boundary(path: str) -> None:
        if not MODEL_ALLOWLIST_DIRS and not MODEL_ALLOWLIST_FILES:
            raise RuntimeError("MODEL_ALLOWLIST_DIRS or MODEL_ALLOWLIST_FILES is required")
        allow_dirs = Predictor._parse_allowlist(MODEL_ALLOWLIST_DIRS)
        allow_files = Predictor._parse_allowlist(MODEL_ALLOWLIST_FILES)
        real_path = os.path.realpath(path)
        allowed = False
        if allow_files and real_path in allow_files:
            allowed = True
        elif allow_dirs:
            allowed = any(
                os.path.commonpath([real_path, allow_dir]) == allow_dir for allow_dir in allow_dirs
            )
        if not allowed:
            raise RuntimeError("model path not in allowlist")
        try:
            stat_info = os.stat(real_path)
        except OSError as exc:
            raise RuntimeError(f"failed to stat model: {exc}") from exc
        if not os.path.isfile(real_path):
            raise RuntimeError("model path must be a regular file")
        if stat_info.st_mode & 0o022:
            raise RuntimeError("model file is group/world writable; run chmod 640")
        uid = Predictor._parse_optional_int(MODEL_OWNER_UID, "MODEL_OWNER_UID")
        gid = Predictor._parse_optional_int(MODEL_OWNER_GID, "MODEL_OWNER_GID")
        if uid is None:
            uid = os.getuid()
        if stat_info.st_uid != uid:
            raise RuntimeError("model owner uid mismatch")
        if gid is not None and stat_info.st_gid != gid:
            raise RuntimeError("model owner gid mismatch")

    @staticmethod
    def _verify_hash(payload: bytes, expected: str) -> None:
        digest = hashlib.sha256(payload)
        actual = digest.hexdigest()
        if actual != expected:
            raise RuntimeError("model hash mismatch")

    def _predict_engine2_score(self, vector: list[float]) -> Optional[float]:
        if self.engine2_model is None:
            return None
        scaler = self.engine2_scaler
        if scaler is None:
            raise RuntimeError("engine2_scaler is required when engine2_model is configured")
        scaled = scaler.transform([vector])
        if hasattr(self.engine2_model, "score_samples"):
            return float(-self.engine2_model.score_samples(scaled)[0])
        if hasattr(self.engine2_model, "decision_function"):
            return float(-self.engine2_model.decision_function(scaled)[0])
        raise RuntimeError("engine2_model must support score_samples or decision_function")

    def _sanitize_attack_type(self, attack_type: str) -> str:
        if attack_type == BENIGN_ATTACK_TYPE or attack_type in self.allowed_attack_types:
            return attack_type
        LOGGER.error(
            "attack_type %r is not in taxonomy allowlist; falling back to %s",
            attack_type,
            ATTACK_TYPE_UNCERTAIN,
        )
        return ATTACK_TYPE_UNCERTAIN

    def _predict_attack_type(self, features: Dict[str, Any], active_vector: list[float]) -> str:
        if self.attack_classifier_model is None:
            return ATTACK_TYPE_UNCERTAIN
        try:
            classifier_keys = self.attack_classifier_feature_keys or self.active_feature_keys
            if self.attack_classifier_feature_keys:
                missing = [key for key in classifier_keys if key not in features]
                if missing:
                    raise RuntimeError(f"missing attack classifier features: {missing}")
                vector = [features[key] for key in classifier_keys]
            else:
                vector = active_vector
            if not hasattr(self.attack_classifier_model, "predict_proba"):
                raise RuntimeError("attack_classifier_model must support predict_proba")
            probabilities = np.asarray(self.attack_classifier_model.predict_proba([vector]), dtype=np.float64)
            if probabilities.ndim != 2 or probabilities.shape[0] == 0 or probabilities.shape[1] == 0:
                raise RuntimeError("attack_classifier_model predict_proba returned empty result")
            row = probabilities[0].astype(float).tolist()
            label_index = max(range(len(row)), key=row.__getitem__)
            confidence = row[label_index]
            threshold = self.attack_classifier_thresholds["default"]
            if confidence < threshold:
                return ATTACK_TYPE_UNCERTAIN
            return self.attack_classifier_label_mapping.get(str(label_index), ATTACK_TYPE_UNCERTAIN)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("attack classifier failed; falling back to %s: %s", ATTACK_TYPE_UNCERTAIN, exc)
            return ATTACK_TYPE_UNCERTAIN

    def predict(self, record: Dict[str, Any]) -> InferResult:
        src_ip = record.get("src_ip")
        dst_ip = record.get("dst_ip")
        ts = record.get("ts")
        src_port = record.get("src_port")
        dst_port = record.get("dst_port")
        protocol = record.get("protocol")
        if not isinstance(src_ip, str) or not isinstance(dst_ip, str):
            raise ValueError("src_ip or dst_ip missing/invalid")
        if isinstance(src_port, bool) or not isinstance(src_port, int):
            raise ValueError("src_port missing/invalid")
        if isinstance(dst_port, bool) or not isinstance(dst_port, int):
            raise ValueError("dst_port missing/invalid")
        if not isinstance(protocol, str) or not protocol:
            raise ValueError("protocol missing/invalid")
        if ts is not None and not isinstance(ts, str):
            raise ValueError("ts must be string or null")
        features = record.get("features", {})
        if not isinstance(features, dict) or not features:
            raise ValueError("features missing or invalid")
        keys = self.active_feature_keys
        missing = [key for key in keys if key not in features]
        if missing:
            raise ValueError(f"missing features: {missing}")
        for key in keys:
            value = features[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"feature {key} must be numeric")
        vector = [features[key] for key in keys]
        if not hasattr(self.model, "predict_proba"):
            raise RuntimeError("model does not support predict_proba")
        engine1_score = float(self.model.predict_proba([vector])[0][1])
        if ts is None:
            ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        else:
            ts = normalize_timestamp(ts)
            if ts is None:
                ts = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            record_id = f"{src_ip}-{src_port}-{dst_ip}-{dst_port}-{protocol}-{ts}"

        attack_label = self.label_mapping.get("1", "Attack")
        benign_label = self.label_mapping.get("0", "Benign")
        high_threshold = self.thresholds["engine1_high_threshold"]
        low_threshold = self.thresholds["engine1_low_threshold"]
        engine2_score: Optional[float] = None

        if engine1_score >= high_threshold:
            final_decision = "known_attack"
            action = "block"
            reason_code = "E1_HIGH_CONFIDENCE"
            engine1_label = attack_label
            attack_type = self._predict_attack_type(features, vector)
        elif engine1_score >= low_threshold:
            final_decision = "suspect_attack"
            action = "alert"
            reason_code = "E1_LOW_CONFIDENCE_SUSPECT"
            engine1_label = attack_label
            attack_type = ATTACK_TYPE_UNCERTAIN
        else:
            engine1_label = benign_label
            engine2_score = self._predict_engine2_score(vector)
            if engine2_score is not None and engine2_score > self.thresholds["engine2_anomaly_threshold"]:
                final_decision = "unknown_suspect"
                action = "alert"
                reason_code = "E2_ANOMALY_DETECTED"
                attack_type = UNKNOWN_ANOMALY
            else:
                final_decision = "benign"
                action = "pass"
                reason_code = (
                    "E2_BELOW_ANOMALY_THRESHOLD" if engine2_score is not None else "E1_BELOW_LOW_THRESHOLD"
                )
                attack_type = BENIGN_ATTACK_TYPE

        attack_type = self._sanitize_attack_type(attack_type)
        is_attack = action == "block"
        score = engine2_score if engine2_score is not None else engine1_score
        return InferResult(
            id=record_id,
            ts=ts,
            src_ip=src_ip,
            dst_ip=dst_ip,
            src_port=src_port,
            dst_port=dst_port,
            protocol=protocol,
            attack_type=attack_type,
            engine1_label=engine1_label,
            engine1_score=engine1_score,
            engine2_score=engine2_score,
            final_decision=final_decision,
            action=action,
            reason_code=reason_code,
            is_attack=is_attack,
            score=score,
        )


def normalize_timestamp(ts: Optional[str]) -> Optional[str]:
    if ts is None or ts == "":
        return None
    parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_record(record: Any) -> Dict[str, Any]:
    if not isinstance(record, dict):
        raise ValueError("record must be object")
    if "src_ip" not in record or "dst_ip" not in record:
        raise ValueError("record missing src_ip or dst_ip")
    if "src_port" not in record or "dst_port" not in record or "protocol" not in record:
        raise ValueError("record missing src_port, dst_port or protocol")
    if "features" not in record:
        raise ValueError("record missing features")
    return record


def safe_deserialize(payload: bytes) -> Dict[str, Any] | None:
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        LOGGER.warning("invalid json payload: %s", exc)
        return None


def build_consumer() -> KafkaConsumer:
    if not KAFKA_AVAILABLE:
        raise RuntimeError("kafka-python is required to run predictor consumer")
    return KafkaConsumer(
        PARSED_TOPIC,
        bootstrap_servers=BOOTSTRAP,
        value_deserializer=safe_deserialize,
        auto_offset_reset="latest",
        enable_auto_commit=False,
        group_id="guardflow-python",
    )


def build_producer() -> KafkaProducer:
    if not KAFKA_AVAILABLE:
        raise RuntimeError("kafka-python is required to run predictor producer")
    return KafkaProducer(
        bootstrap_servers=BOOTSTRAP,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        retries=5,
        request_timeout_ms=10000,
        linger_ms=5,
        enable_idempotence=True,
        acks="all",
    )


def send_with_retry(producer: KafkaProducer, topic: str, payload: Dict[str, Any]) -> None:
    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            future = producer.send(topic, payload)
            future.get(timeout=10)
            return
        except KafkaTimeoutError as exc:
            last_exc = exc
            LOGGER.warning("send timeout (attempt %s): %s", attempt + 1, exc)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            LOGGER.warning("send failed (attempt %s): %s", attempt + 1, exc)
    if last_exc:
        raise last_exc


def build_dlq_payload(record: Dict[str, Any], reason: str) -> Dict[str, Any]:
    safe_record = record if isinstance(record, dict) else {}
    ts = safe_record.get("ts")
    dlq_record = {
        "src_ip": safe_record.get("src_ip"),
        "dst_ip": safe_record.get("dst_ip"),
        "ts": ts,
        "attack_type": safe_record.get("attack_type"),
        "protocol": safe_record.get("protocol"),
    }
    return {"reason": reason, "record": dlq_record}


def send_dlq_with_retry(producer: KafkaProducer, record: Dict[str, Any], reason: str) -> None:
    dlq_payload = build_dlq_payload(record, reason)
    send_with_retry(producer, DLQ_TOPIC, dlq_payload)


def commit_message(consumer: KafkaConsumer, message: Any) -> None:
    if message is None:
        return
    partition = TopicPartition(message.topic, message.partition)
    leader_epoch = getattr(message, "leader_epoch", -1)
    offsets = {partition: OffsetAndMetadata(message.offset + 1, None, leader_epoch)}
    consumer.commit(offsets=offsets)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GuardFlow predictor")
    parser.add_argument("--preflight", action="store_true", help="run model/deploy preflight checks and exit")
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()
    if args.preflight:
        payload = Predictor.preflight(MODEL_PATH, MODEL_DIR, MODEL_SHA256)
        print(json.dumps(payload, ensure_ascii=False))
        return
    predictor = Predictor(MODEL_PATH, MODEL_DIR, MODEL_SHA256)
    consumer = build_consumer()
    producer = build_producer()
    stop_signal = threading.Event()

    def handle_shutdown(_sig: int, _frame: Any) -> None:
        stop_signal.set()

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    try:
        while not stop_signal.is_set():
            try:
                records = consumer.poll(timeout_ms=1000)
            except Exception:
                if stop_signal.is_set():
                    break
                raise
            for messages in records.values():
                for message in messages:
                    if stop_signal.is_set():
                        break
                    record = message.value
                    if record is None:
                        record = {}
                    try:
                        record = validate_record(record)
                        result = predictor.predict(record)
                        payload = {
                            "id": result.id,
                            "ts": result.ts
                            or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                            "src_ip": result.src_ip,
                            "dst_ip": result.dst_ip,
                            "src_port": result.src_port,
                            "dst_port": result.dst_port,
                            "protocol": result.protocol,
                            "attack_type": result.attack_type,
                            "engine1_label": result.engine1_label,
                            "engine1_score": result.engine1_score,
                            "engine2_score": result.engine2_score,
                            "final_decision": result.final_decision,
                            "action": result.action,
                            "reason_code": result.reason_code,
                            "is_attack": result.is_attack,
                            "score": result.score,
                        }
                        send_with_retry(producer, RESULT_TOPIC, payload)
                        commit_message(consumer, message)
                    except KafkaTimeoutError as exc:
                        LOGGER.exception("send timeout: %s", exc)
                    except (ValueError, RuntimeError) as exc:
                        LOGGER.warning("predict failed: %s", exc)
                        try:
                            send_dlq_with_retry(producer, record, str(exc))
                            commit_message(consumer, message)
                        except KafkaTimeoutError as dlq_exc:
                            LOGGER.exception("dlq timeout: %s", dlq_exc)
                        except Exception as dlq_exc:  # noqa: BLE001
                            LOGGER.exception("dlq failed: %s", dlq_exc)
                    except Exception as exc:  # noqa: BLE001
                        LOGGER.exception("unexpected error: %s", exc)
                        try:
                            send_dlq_with_retry(producer, record, str(exc))
                            commit_message(consumer, message)
                        except KafkaTimeoutError as dlq_exc:
                            LOGGER.exception("dlq timeout: %s", dlq_exc)
                        except Exception as dlq_exc:  # noqa: BLE001
                            LOGGER.exception("dlq failed: %s", dlq_exc)
                if stop_signal.is_set():
                    break
    except KeyboardInterrupt:
        LOGGER.info("shutdown requested")
    finally:
        producer.flush(10)
        producer.close()
        consumer.close()


if __name__ == "__main__":
    main()
