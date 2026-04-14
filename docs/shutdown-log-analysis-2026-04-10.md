# GuardFlow 服务关闭阶段日志分析

## 文档目的

本文档记录 `./start.sh` 启动 GuardFlow 后，在手动关闭全部服务时出现的日志现象、源码定位、错误原因和影响评估，便于后续修复和回归验证。

分析时间：2026-04-10

## 结论摘要

本次关闭阶段日志中，大部分 Kafka 与服务退出信息属于正常现象，真正的异常点主要有两个：

1. `python/service/predictor.py` 的信号处理函数调用了 `consumer.wakeup()`，但当前使用的 `kafka-python` `KafkaConsumer` 对象并不提供该方法，导致关闭时抛出 `AttributeError`。
2. Python 解释器在异常退出过程中开始回收 Kafka 消费者内部线程，心跳线程未能在解释器关闭前完成 `join`，因此又触发了 `PythonFinalizationError`。

另外，`start.sh` 同时对 `EXIT INT TERM` 注册了同一个 `graceful_shutdown` trap，因此在按下 `Ctrl+C` 后会出现两次“正在关闭所有服务...”，这本身不是核心故障，但说明关停流程被重复执行了一次。

整体判断：程序运行阶段基本正常，问题集中在“关闭流程不够优雅”，通常不会影响服务启动和主要功能，但会带来异常日志、潜在未提交 offset、以及消费者组非优雅退出的副作用。

## 现场日志原文

以下为本次问题相关的关键日志原文，按阶段分组整理。

### 1. 启动和 Kafka 建连日志

```text
{"model_path": "/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/model/guardflow_phase3.pkl", "model_sha256": "ad6a031e1cc8dca59e1f25be0c936aa3aa94e3d513117d268ca8aa108e7f5247", "active_feature_keys": ["packet_size", "dst_port", "protocol", "window_size", "flags", "payload_len"], "mock_mode": false, "model_type": "ModelBundle", "kafka_addr": "localhost:9092", "parsed_topic": "guardflow.parsed.flows", "result_topic": "guardflow.infer.results", "dlq_topic": "guardflow.infer.results.dlq"}
Python service started   (PID: 28147)
Go service started       (PID: 28148)
Frontend service started (PID: 28149)
To stop: kill 28147 28148 28149

> guardflow-web@0.1.0 dev
> vite

2026/04/10 17:33:00 server listening on :8080

  VITE v5.4.21  ready in 190 ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: http://192.168.10.200:5173/
Sending Request to the Target: /api/detect/stream
Received Response from the Target: 200 /api/detect/stream
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=bootstrap-0 host=localhost:9092 <connecting> [IPv6 ('::1', 9092, 0, 0)]>: connecting to localhost:9092 [('::1', 9092, 0, 0) IPv6]
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=bootstrap-0 host=localhost:9092 <checking_api_versions_recv> [IPv6 ('::1', 9092, 0, 0)]>: Broker version identified as 2.6
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=bootstrap-0 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Connection complete.
INFO:kafka.consumer.subscription_state:Updating subscribed topics to: ('guardflow.parsed.flows',)
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-producer-1, node_id=bootstrap-0 host=localhost:9092 <connecting> [IPv6 ('::1', 9092, 0, 0)]>: connecting to localhost:9092 [('::1', 9092, 0, 0) IPv6]
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-producer-1, node_id=bootstrap-0 host=localhost:9092 <checking_api_versions_recv> [IPv6 ('::1', 9092, 0, 0)]>: Broker version identified as 2.6
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-producer-1, node_id=bootstrap-0 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Connection complete.
INFO:kafka.producer.kafka:<KafkaProducer client_id=kafka-python-producer-1 transactional_id=None>: Instantiated an idempotent producer.
INFO:kafka.producer.kafka:<KafkaProducer client_id=kafka-python-producer-1 transactional_id=None>: Overriding the default 'max_in_flight_requests_per_connection' to 1 since idempontence is enabled.
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=1 host=localhost:9092 <connecting> [IPv6 ('::1', 9092, 0, 0)]>: connecting to localhost:9092 [('::1', 9092, 0, 0) IPv6]
INFO:kafka.producer.transaction_manager:ProducerId set to 4010 with epoch 0
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=1 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Connection complete.
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=bootstrap-0 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Closing connection.
INFO:kafka.cluster:Coordinator for group/guardflow-python is BrokerMetadata(nodeId='coordinator-1', host='localhost', port=9092, rack=None)
INFO:kafka.coordinator:Discovered coordinator coordinator-1 for group guardflow-python
INFO:kafka.coordinator.heartbeat:Starting new heartbeat thread
INFO:kafka.coordinator.consumer:Revoking previously assigned partitions set() for group guardflow-python
INFO:kafka.coordinator:Failed to join group guardflow-python: NodeNotReadyError: coordinator-1
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=coordinator-1 host=localhost:9092 <connecting> [IPv6 ('::1', 9092, 0, 0)]>: connecting to localhost:9092 [('::1', 9092, 0, 0) IPv6]
INFO:kafka.coordinator:Failed to join group guardflow-python: NodeNotReadyError: coordinator-1
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-2.3.0, node_id=coordinator-1 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Connection complete.
INFO:kafka.coordinator:(Re-)joining group guardflow-python
INFO:kafka.coordinator:Received member id kafka-python-2.3.0-67d2524f-3dbc-41b1-8c9e-285dc7e9a4b1 for group guardflow-python; will retry join-group
INFO:kafka.coordinator:Failed to join group guardflow-python: [Error 79] MemberIdRequiredError
INFO:kafka.coordinator:(Re-)joining group guardflow-python
INFO:kafka.coordinator:Successfully joined group guardflow-python <Generation 38 (member_id: kafka-python-2.3.0-67d2524f-3dbc-41b1-8c9e-285dc7e9a4b1, protocol: range)>
INFO:kafka.coordinator:Elected group leader -- performing partition assignments using range
INFO:kafka.consumer.subscription_state:Updated partition assignment: [TopicPartition(topic='guardflow.parsed.flows', partition=0)]
INFO:kafka.coordinator.consumer:Setting newly assigned partitions {TopicPartition(topic='guardflow.parsed.flows', partition=0)} for group guardflow-python
```

### 2. 关闭阶段日志

```text
^CINFO:kafka.producer.kafka:<KafkaProducer client_id=kafka-python-producer-1 transactional_id=None>: Closing the Kafka producer with 9223372036.0 secs timeout.
正在关闭所有服务...
正在关闭所有服务...
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py", line 441, in <module>
INFO:kafka.conn:<BrokerConnection client_id=kafka-python-producer-1, node_id=bootstrap-0 host=localhost:9092 <connected> [IPv6 ('::1', 9092, 0, 0)]>: Closing connection.
    main()
  File "/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py", line 436, in main
    producer.close()
  File "/Users/greatstarwoker/Library/Python/3.14/lib/python/site-packages/kafka/producer/kafka.py", line 647, in close
    self._sender.join(timeout)
  File "/opt/homebrew/Cellar/python@3.14/3.14.3_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/threading.py", line 1133, in join
    self._os_thread_handle.join(timeout)
  File "/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py", line 375, in handle_shutdown
    consumer.wakeup()
AttributeError: 'KafkaConsumer' object has no attribute 'wakeup'
INFO:kafka.coordinator.heartbeat:Stopping heartbeat thread
Exception ignored while calling deallocator <function ConsumerCoordinator.__del__ at 0x1085a9c70>:
Traceback (most recent call last):
  File "/Users/greatstarwoker/Library/Python/3.14/lib/python/site-packages/kafka/coordinator/consumer.py", line 151, in __del__
    super(ConsumerCoordinator, self).__del__()
  File "/Users/greatstarwoker/Library/Python/3.14/lib/python/site-packages/kafka/coordinator/base.py", line 916, in __del__
    self._close_heartbeat_thread()
  File "/Users/greatstarwoker/Library/Python/3.14/lib/python/site-packages/kafka/coordinator/base.py", line 909, in _close_heartbeat_thread
    self._heartbeat_thread.close(timeout_ms=timeout_ms)
  File "/Users/greatstarwoker/Library/Python/3.14/lib/python/site-packages/kafka/coordinator/base.py", line 1145, in close
    self.join(timeout_ms / 1000)
  File "/opt/homebrew/Cellar/python@3.14/3.14.3_1/Frameworks/Python.framework/Versions/3.14/lib/python3.14/threading.py", line 1133, in join
    self._os_thread_handle.join(timeout)
PythonFinalizationError: cannot join thread at interpreter shutdown
```

## 日志逐段解释

### 启动阶段属于正常现象的日志

#### `preflight` JSON

说明 Python 预测服务在正式运行前完成了部署前自检，至少验证了以下内容：

- 模型文件路径
- 模型 SHA256
- 当前启用的特征列
- 是否处于 mock 模式
- Kafka 地址与输入输出 topic

这说明模型加载配置在启动当下是有效的。

#### `Broker version identified as 2.6`

Python 客户端成功与本地 Kafka 建立连接，并识别了 broker 版本。

#### `Failed to join group ... NodeNotReadyError`

这是 Kafka 消费者组在协调器尚未完全就绪时的一次或多次短暂重试，常见于消费者刚启动的瞬间，不单独构成故障。

#### `MemberIdRequiredError`

这同样常见于消费者组第一次 join group 的协商流程中，客户端收到 broker 分配的 member id 后会立即重试。后续日志已经给出：

```text
Successfully joined group guardflow-python
```

因此可以判断消费者加入分组最终成功。

### 关闭阶段的异常日志

#### `Closing the Kafka producer with 9223372036.0 secs timeout`

这行来自 `kafka-python` 的关闭日志。它表示生产者进入关闭流程，并不等于卡死。这个超大数字是库内部打印的超时参数表现形式，不是用户显式配置出来的数值。

#### 两次 `正在关闭所有服务...`

这不是 Python 打出来的，而是 `start.sh` 的 `graceful_shutdown()` 打出来的。

对应源码见 [`start.sh:17`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/start.sh:17) 和 [`start.sh:24`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/start.sh:24)：

```bash
graceful_shutdown() {
  echo "正在关闭所有服务..."
  [[ -n "${FRONTEND_PID:-}" ]] && kill "${FRONTEND_PID}" >/dev/null 2>&1
  [[ -n "${PYTHON_PID:-}" ]]   && kill "${PYTHON_PID}"   >/dev/null 2>&1
  [[ -n "${GO_PID:-}" ]]       && kill "${GO_PID}"        >/dev/null 2>&1
  kill "${SUDO_KEEP_ALIVE_PID}" >/dev/null 2>&1
}
trap graceful_shutdown EXIT INT TERM
```

原因分析：

- 你按下 `Ctrl+C` 时，shell 收到 `INT`，触发一次 `graceful_shutdown`
- 脚本随后退出，`EXIT` trap 又再执行一次 `graceful_shutdown`

因此会看到重复输出。

#### `AttributeError: 'KafkaConsumer' object has no attribute 'wakeup'`

这是本次关闭异常的核心根因。

对应源码见 [`python/service/predictor.py:373`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python\/service\/predictor.py:373) 到 [`python/service/predictor.py:378`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python\/service\/predictor.py:378)：

```python
stop_signal = threading.Event()

def handle_shutdown(_sig: int, _frame: Any) -> None:
    stop_signal.set()
    consumer.wakeup()

signal.signal(signal.SIGINT, handle_shutdown)
signal.signal(signal.SIGTERM, handle_shutdown)
```

原因分析：

- 该实现显然想在收到信号时，先设置 `stop_signal`，再中断消费者的阻塞轮询
- 但当前项目使用的是 `kafka-python`
- `kafka-python` 的 `KafkaConsumer` 并没有 `wakeup()` 这个接口
- 因此信号处理函数在退出过程中直接抛出 `AttributeError`

进一步看主循环，对应 [`python/service/predictor.py:380`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python\/service\/predictor.py:380) 到 [`python/service/predictor.py:437`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python\/service\/predictor.py:437)：

```python
try:
    while not stop_signal.is_set():
        try:
            records = consumer.poll(timeout_ms=1000)
        except Exception:
            if stop_signal.is_set():
                break
            raise
        ...
except KeyboardInterrupt:
    LOGGER.info("shutdown requested")
finally:
    producer.flush(10)
    producer.close()
    consumer.close()
```

这里的设计目标是：

- 轮询 Kafka
- 收到退出信号后让 `stop_signal` 生效
- 之后走到 `finally` 中执行 `producer.flush()`、`producer.close()`、`consumer.close()`

但由于 `handle_shutdown()` 本身抛出异常，关闭路径不再是完全受控的优雅退出，而是“信号处理异常 + 解释器进入回收”。

#### `PythonFinalizationError: cannot join thread at interpreter shutdown`

这是关闭链路中的第二个异常。

从日志可见，错误来自 `kafka-python` 消费者协调器析构时清理心跳线程：

```text
INFO:kafka.coordinator.heartbeat:Stopping heartbeat thread
...
PythonFinalizationError: cannot join thread at interpreter shutdown
```

原因分析：

- Python 已经开始解释器关闭流程
- Kafka consumer 内部的 heartbeat 线程还需要 `join`
- 但在解释器终结阶段，线程对象和底层资源的可用性已经受到限制
- 最终在线程收尾时触发 `PythonFinalizationError`

这通常不是“业务代码又产生了一个新逻辑 bug”，而是前一个关闭异常导致清理时机变差，引发的连锁现象。

## 源码定位与源码原文

### 1. `start.sh` 关闭 trap 定位

文件：[`start.sh`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/start.sh)

源码原文：

```bash
keep_sudo_alive &
SUDO_KEEP_ALIVE_PID=$!
graceful_shutdown() {
  echo "正在关闭所有服务..."
  [[ -n "${FRONTEND_PID:-}" ]] && kill "${FRONTEND_PID}" >/dev/null 2>&1
  [[ -n "${PYTHON_PID:-}" ]]   && kill "${PYTHON_PID}"   >/dev/null 2>&1
  [[ -n "${GO_PID:-}" ]]       && kill "${GO_PID}"        >/dev/null 2>&1
  kill "${SUDO_KEEP_ALIVE_PID}" >/dev/null 2>&1
}
trap graceful_shutdown EXIT INT TERM
```

结论：

- 该段逻辑解释了日志中两次出现的“正在关闭所有服务...”
- 这属于脚本层的重复 trap 触发，不是 Kafka 或 Python 内部行为

### 2. `predictor.py` 消费者与生产者初始化定位

文件：[`python/service/predictor.py`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python/service/predictor.py)

源码原文：

```python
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
```

结论：

- Kafka 消费者和生产者初始化本身没有明显异常
- 启动期日志也证明这两部分工作正常
- 故障不是出在建连或订阅阶段，而是退出阶段

### 3. `predictor.py` 关闭逻辑定位

文件：[`python/service/predictor.py`](\/Users\/greatstarwoker\/code\/github\/GreatstarWorker\/GuardFlow\/python/service/predictor.py)

源码原文：

```python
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
        consumer.wakeup()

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
                            "attack_type": result.attack_type,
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
```

重点分析：

- `consumer.poll(timeout_ms=1000)` 已经是有限时轮询，不是无限阻塞
- 这意味着即便没有 `wakeup()`，只要设置 `stop_signal`，主循环理论上也能在下一次 poll 超时后退出
- 因此当前 `consumer.wakeup()` 的设计不是必要条件
- 反而由于接口不存在，成为关闭失败的直接触发点

## 根因分析

### 根因 1：错误使用了不属于 `kafka-python` 的接口

`consumer.wakeup()` 是本次问题的直接根因。

从现有代码意图看，开发者希望模仿某些 Kafka 客户端库中的“中断阻塞轮询”模式，但当前工程依赖的库为 `kafka-python`，不支持该接口，因此代码与实际库能力不匹配。

这是“API 误用”问题，而不是 Kafka broker 异常。

### 根因 2：退出流程被异常打断，导致资源回收时机恶化

正常情况下，关闭顺序应该是：

1. 收到 SIGINT/SIGTERM
2. 设置停止标志
3. 结束 poll 循环
4. flush producer
5. close producer
6. close consumer
7. 关闭内部 heartbeat 线程
8. 解释器退出

但当前实际变成了：

1. 收到 SIGINT
2. 进入 `handle_shutdown`
3. 调用不存在的 `consumer.wakeup()`
4. 抛出 `AttributeError`
5. 解释器和库对象开始被动回收
6. 消费者协调器析构时再尝试关闭 heartbeat 线程
7. 触发 `PythonFinalizationError`

因此第二个错误是第一个错误导致的次级异常。

### 根因 3：Shell trap 重复触发导致日志重复

这不是核心 bug，但会放大故障观感：

- `INT` 触发一次 `graceful_shutdown`
- `EXIT` 又触发一次 `graceful_shutdown`

结果是服务已经在被关闭时，脚本层又发出一次关闭命令和提示。

## 对程序的实际影响

### 对运行期主功能的影响

影响较小。

从日志看：

- Python 服务成功启动
- Go 服务成功启动
- 前端服务成功启动
- Kafka 消费者成功加入组
- 分区成功分配

因此“启动失败”或“服务不可用”并不是这次问题的结论。

### 对关闭流程的影响

影响明确存在。

关闭阶段当前属于“带异常退出”，会产生以下风险：

- 日志中出现 Python Traceback，影响排障体验
- Kafka producer 未必总能在最佳时机完成 flush/close
- Kafka consumer 可能来不及优雅提交最后一批 offset
- 消费者组会经历一次非优雅离组，触发额外重平衡
- 若后续自动化脚本依赖“零异常退出”，则会把本次关闭视为失败

### 对数据一致性的影响

通常是轻微风险，不是确定性损坏。

因为当前代码在每条消息处理后都显式 `commit_message()`，所以大多数已完成处理的消息不会受影响。但在按下 `Ctrl+C` 的瞬间，仍可能出现：

- 某条消息结果尚未发出
- 结果已发出但 offset 尚未提交
- producer 正处于 flush/close 途中

这类窗口通常很小，但确实存在。

## 为什么启动阶段的 `NodeNotReadyError` 和 `MemberIdRequiredError` 不是主问题

这些日志容易引起误判，但从上下文看它们不是本次故障根因。

判断依据：

- 它们都出现在消费者组加入早期
- 紧接着出现 `Successfully joined group guardflow-python`
- 后续分区也已经成功分配

因此这两类日志只是 Kafka group coordination 的正常重试过程，不应和关闭阶段异常混为一谈。

## 建议修复方向

以下是建议修复方向，供后续改造参考：

1. 移除或替换 `consumer.wakeup()`
2. 保留 `stop_signal.set()`，让 `consumer.poll(timeout_ms=1000)` 自然超时退出
3. 为 `producer.flush()`、`producer.close()`、`consumer.close()` 增加更稳妥的异常保护
4. 调整 `start.sh` trap，避免 `INT` 与 `EXIT` 双重打印和双重 kill

一个更稳妥的设计原则是：

- 信号处理函数里只做“设置退出标志”这种轻量操作
- 不在信号处理函数中调用依赖复杂内部状态的对象方法

## 建议回归验证点

修复后建议至少验证以下场景：

1. 正常启动后，按 `Ctrl+C` 关闭，确认不再出现 `AttributeError`
2. 关闭时确认不再出现 `PythonFinalizationError`
3. 关闭日志中只出现一次“正在关闭所有服务...”
4. Kafka 消费者组退出后无异常 traceback
5. 重启服务后消费者组可正常重新加入并继续消费

## 涉及文件

- [`start.sh`](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/start.sh)
- [`python/service/predictor.py`](/Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/python/service/predictor.py)

## 最终判断

本次问题本质上是“关闭链路实现不匹配当前 Kafka Python 客户端接口”，属于退出流程 bug，而不是启动流程、Kafka 连接、模型加载或主业务推理流程的根本性故障。

换句话说：

- 服务能跑
- Kafka 能连
- 消费者能工作
- 但关闭时不够优雅，并且会抛出明确异常

后续修复应优先聚焦 `predictor.py` 的信号处理和 `start.sh` 的 trap 行为。
