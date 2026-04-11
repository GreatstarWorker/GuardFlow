# GuardFlow 捕获模块空指针异常 Bug 分析报告

## 1. 现象描述

项目启动后，前端在扫描数秒后突然显示“SSE 连接断开”。从终端的报错日志中可以观察到，前端（Vite Proxy）在向后端请求 `/api/detect/stream` 和 `/api/detect/summary` 时出现了大量 `ECONNREFUSED` 错误。

回溯后端日志发现，Go 服务发生了 `panic` 导致进程直接退出（`exit status 2`），错误堆栈如下：
```text
panic: runtime error: invalid memory address or nil pointer dereference
[signal SIGSEGV: segmentation violation code=0x2 addr=0x3c pc=0x10520787c]

goroutine 10 [running]:
github.com/GreatstarWorker/GuardFlow/internal/capture.buildRecords({0x10583fd70, 0x73e63a854000})
        /Users/greatstarwoker/code/github/GreatstarWorker/GuardFlow/internal/capture/collector.go:207 +0x6bc
...
```

## 2. 源码与逻辑解析

根据堆栈信息，崩溃发生在 `internal/capture/collector.go` 文件的 `buildRecords` 函数内（大约 207 行附近）。此异常最终导致 `cmd/server/main.go:81` 启动的整个 Go 服务进程崩溃退出，引发了前端请求失败的连锁反应。

### 相关源码 (`collector.go`):
```go
func buildRecords(packet gopacket.Packet) (*model.RawPacket, *model.FlowRecord) {
	var ip *layers.IPv4
	if v4Layer := packet.Layer(layers.LayerTypeIPv4); v4Layer != nil {
		ip, _ = v4Layer.(*layers.IPv4)
	} else if v6Layer := packet.Layer(layers.LayerTypeIPv6); v6Layer != nil {
		// ... 此处是 IPv6 包的处理逻辑
		// 结束后会直接 return raw, flow
		return raw, flow
	}
	
	// 第 177 行 (错误发生前奏，冗余代码)
	ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)

	protocol := "UNKNOWN"
	size := len(packet.Data())
	// ... 省略部分变量定义
	
	// 第 207 行（发生空指针解引用的位置）
	features := map[string]float64{
		"packet_size": float64(size),
		"protocol":    protocolCode(protocol),
		"ttl":         float64(ip.TTL), // <--- 在此发生 panic
		"payload_len": float64(payloadLen),
		// ...
	}
    // ...
}
```

### Bug 逻辑解析：
1. **网络包类型多样性：** 在局域网内开启网卡抓包时，除了常规的 IPv4 和 IPv6 数据包外，经常会抓到 ARP 请求、LLDP 邻居发现协议等纯二层协议帧，这些包是不包含 IP 层的。
2. **逻辑漏洞：** 在 `buildRecords` 中，首先通过 `if-else` 分支区分了 IPv4 和 IPv6。如果它是 IPv6 包，处理完毕后提前 `return`；如果它是 IPv4 包，`ip` 变量会被正确赋值。如果当前抓到的包既不是 IPv4 也不是 IPv6，它会跳过 `if-else` 分支向下执行。
3. **冗余且危险的重获取：** 代码中在 177 行有一句多余的 `ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)`。对于非 IP 包，强制获取 IPv4 层会失败，导致之前可能未被初始化的 `ip` 变量（或本身为 `nil`）再次被显式赋值为 `nil`。
4. **空指针解引用：** 随后代码尝试构建 `features` 集合时，在 207 行调用了 `float64(ip.TTL)`。由于此时 `ip` 为 `nil`，从而触发了 `nil pointer dereference` 报错。
5. **服务崩溃雪崩效应：** Go 默认未在外部对该 goroutine 中的 panic 进行捕获恢复，导致整个后端服务直接崩溃，前端抛出 `ECONNREFUSED`。

## 3. 解决方案

**修复思路：**
遇到既不是 IPv4 也不是 IPv6 的网络包时，由于它们通常属于底层协议栈，不在模型流量分析的需求范围内，我们应当直接忽略它们并安全返回。

**具体代码修复建议：**
针对 `internal/capture/collector.go`：
**删除冗余的 IPv4 重新获取逻辑，并在既非 IPv4 也非 IPv6 时直接返回 `nil, nil`。**

修改前 (176 行附近)：
```go
	}
	ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)

	protocol := "UNKNOWN"
```

修改后：
```go
	}
	
	if ip == nil {
		return nil, nil
	}

	protocol := "UNKNOWN"
```

## 4. 影响范围、回归验证与风险

**回归验证依据：**
在进行此修复后，应使用现有的单元测试作为回归验证的基准。特别是 `internal/capture/collector_test.go` 文件第 115 行附近的 `TestBuildRecordsNoIPv4` 测试用例，该用例明确验证了传入非 IP 层包（如纯 Ethernet 负载）时，`buildRecords` 应该安全地返回 `nil, nil`：
```go
func TestBuildRecordsNoIPv4(t *testing.T) {
	packet := gopacket.NewPacket([]byte("payload"), layers.LayerTypeEthernet, gopacket.Default)
	raw, flow := buildRecords(packet)
	if raw != nil || flow != nil {
		t.Fatal("expected nil records when no IPv4 layer")
	}
}
```
应用修复后，需运行 `go test ./internal/capture/...` 确保此测试及其他相关测试全部通过。

**影响范围：**
- 此修复彻底解决了因非 IP 包引发的解引用崩溃，保障 Go 服务长效稳定运行，恢复前端界面的正常使用。
- 纯二层包在早期被丢弃，减少了后续多余计算。

**风险评估（极低风险）：**
本系统基于机器学习分析 IP 流数据特征（IP、端口、TTL、TCP Flags等）。过滤掉 ARP / STP 等二层协议包对异常流量识别模型完全没有负面影响（因为这些包无法用于提取相关特征）。直接返回 `nil` 已被外层调用方安全处理，未引入新的架构破坏。这是一个安全、精准且符合预期的最小正确修复。