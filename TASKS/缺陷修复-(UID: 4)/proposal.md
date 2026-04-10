# 缺陷修复方案 - UID: 4

## 缺陷背景
在执行 `start.sh` 启动所有 GuardFlow 服务后，当用户按下 `Ctrl+C` 中断服务时，终端会打印两次“正在关闭所有服务...”，说明关闭流程被触发了两次。

## 根因分析
在 `start.sh` 脚本的第 24 行左右，有以下信号捕获声明：
`trap graceful_shutdown EXIT INT TERM`

当用户按下 `Ctrl+C` 发送 `SIGINT` (INT) 信号时：
1. `trap` 立即拦截该信号并执行 `graceful_shutdown`，触发第一次关闭。
2. `graceful_shutdown` 函数执行完毕后脚本自然终止，此时会发出 `EXIT` 信号。
3. `trap` 捕获到 `EXIT` 信号，使得 `graceful_shutdown` 被重复调用，触发第二次关闭。

这导致了重复执行 kill 进程以及不必要的双重日志输出。

## 修复方案
**修改点**：在 `start.sh` 脚本的 `graceful_shutdown` 函数中加入执行状态标志，保证退出清理逻辑在整个脚本生命周期内只被有效执行一次。

**具体操作**：
1. 声明一个全局状态变量 `SHUTDOWN_CALLED=0`。
2. 在 `graceful_shutdown` 函数的第一行增加判断：如果 `SHUTDOWN_CALLED` 为 1 则直接 `return`，否则将其置为 1，再执行后续关闭指令。