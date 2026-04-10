# GuardFlow 缺陷修复设计方案 (UID: 6)

## 1. 缺陷简述

项目启动后，前端在扫描数秒后突然显示“SSE 连接断开”。从终端的报错日志中可以观察到，前端（Vite Proxy）在向后端请求 `/api/detect/stream` 和 `/api/detect/summary` 时出现了大量 `ECONNREFUSED` 错误。根本原因是 Go 后端的包捕获模块在处理非 IPv4/IPv6 包（例如纯二层的 ARP 包）时引发了空指针异常，导致服务进程彻底崩溃退出。

## 2. 根因分析

崩溃发生在 `internal/capture/collector.go` 文件的 `buildRecords` 函数内（207 行附近）：
1. 在局域网环境抓包时，经常会捕捉到 ARP 请求等纯二层协议帧，它们不包含 IP 层。
2. 代码中首先区分了 IPv4 和 IPv6 包，但如果两者都不是，它会跳过 `if-else` 分支并继续执行。
3. 随后代码在 177 行执行了冗余且危险的重获取逻辑：`ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)`。对于结构化但非 IPv4 的包（如 ARP），此操作会导致 `ip` 被显式赋值为 `nil`。
4. 在 207 行尝试构建网络特征集合时，访问了 `float64(ip.TTL)`。由于此时 `ip` 为 `nil`，触发了 `nil pointer dereference` 报错，引发 `panic`。
5. **测试盲点**：现有的单元测试 `TestBuildRecordsNoIPv4` 构造的包过于简单（纯 payload），未能模拟出这种结构化的非 IP 包场景，因此未能发现此隐患。

## 3. 修复方案

### 3.1 代码修复
遇到既不是 IPv4 也不是 IPv6 的网络包时，直接忽略它们并安全返回，同时移除原先代码中多余的 `ip` 重新赋值逻辑。

**修改建议 (`internal/capture/collector.go`)：**
```go
	// 移除 177 行的冗余赋值：ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)
	
	// 在 IPv4/IPv6 逻辑分支结束后，立即判断 ip 是否仍为 nil
	if ip == nil {
		return nil, nil
	}
```

### 3.2 单元测试增强 (回归验证)
我们将修改并增强原有的 `TestBuildRecordsNoIPv4` 测试用例，使其模拟真实的 ARP 数据包场景。

**修改后的测试用例设计 (`internal/capture/collector_test.go`)：**
```go
func TestBuildRecordsNoIPv4(t *testing.T) {
	// 增强测试：模拟一个结构化的 ARP 包（包含 Ethernet 层和 ARP 层，但不含 IPv4 层）
	ethernetLayer := &layers.Ethernet{
		SrcMAC:       net.HardwareAddr{0x00, 0x11, 0x22, 0x33, 0x44, 0x55},
		DstMAC:       net.HardwareAddr{0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
		EthernetType: layers.EthernetTypeARP,
	}
	arpLayer := &layers.ARP{
		AddrType:          layers.LinkTypeEthernet,
		Protocol:          layers.EthernetTypeIPv4,
		HwAddressSize:     6,
		ProtAddressSize:   4,
		Operation:         layers.ARPRequest,
		SourceHwAddress:   []byte{0x00, 0x11, 0x22, 0x33, 0x44, 0x55},
		SourceProtAddress: []byte{192, 168, 1, 1},
		DstHwAddress:      []byte{0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
		DstProtAddress:    []byte{192, 168, 1, 2},
	}

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true}
	if err := gopacket.SerializeLayers(buffer, options, ethernetLayer, arpLayer); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeEthernet, gopacket.Default)
	
	// 执行测试。在修复前，对于这种结构化的非 IP 包，buildRecords 会 panic
	raw, flow := buildRecords(packet)
	if raw != nil || flow != nil {
		t.Fatal("expected nil records when no IPv4 layer")
	}
}
```

## 4. 影响范围与风险
- **影响范围**：彻底解决非 IP 包引发的解引用崩溃。
- **验证手段**：通过增强现有的单元测试，确保代码修复的有效性，并防止未来回归。
- **风险评估**：极低。修改符合系统对流量特征提取的原始设计预期。