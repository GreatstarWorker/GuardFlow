# 缺陷修复方案 - UID: 3

## 缺陷背景
在执行 `start.sh` 并按 `Ctrl+C` 停止服务时，由于 `python/service/predictor.py` 中的信号处理函数 `handle_shutdown` 错误地调用了不属于 `kafka-python` 库的 `consumer.wakeup()` 方法，导致抛出 `AttributeError` 异常。

## 根因分析
- 当前项目使用了 `kafka-python`，而不是其他提供 `wakeup()` 接口的客户端库（例如 confluent-kafka-python）。
- 接收到退出信号时，调用了不存在的方法 `consumer.wakeup()`。
- 这引发了未捕获的 `AttributeError`，中断了主线程正常的退出流程（例如跳过了原本在 `finally` 代码块里的资源清理），随后由于 Python 解释器在资源释放时的状态问题，进一步触发了心跳线程无法 join 的 `PythonFinalizationError`。

## 修复方案
1. **修改点**：在 `python/service/predictor.py` 中，修改信号处理函数 `handle_shutdown`。
2. **具体操作**：删除 `consumer.wakeup()` 调用。只需保留 `stop_signal.set()` 即可。由于主消费循环中的 `poll(timeout_ms=1000)` 已经具备了限时超时机制，主循环会自然超时并在下一次循环通过检查 `stop_signal.is_set()` 后自动退出，从而达到安全优雅退出的目的，使得 `finally` 中的 `close()` 操作得以正常执行。
