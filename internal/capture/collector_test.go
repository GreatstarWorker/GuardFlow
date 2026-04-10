package capture

import (
	"context"
	"errors"
	"net"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/google/gopacket"
	"github.com/google/gopacket/layers"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type mockPublisher struct {
	mu           sync.Mutex
	rawPackets   []model.RawPacket
	flowPackets  []model.FlowRecord
	rawErr       error
	parsedErr    error
}

func (m *mockPublisher) PublishRaw(packet model.RawPacket) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.rawPackets = append(m.rawPackets, packet)
	return m.rawErr
}

func (m *mockPublisher) PublishParsed(flow model.FlowRecord) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.flowPackets = append(m.flowPackets, flow)
	return m.parsedErr
}

type mockCapture struct {
	handle PacketHandle
	err    error
}

func (m *mockCapture) OpenLive(device string, snaplen int32, promisc bool, timeout time.Duration) (PacketHandle, error) {
	if m.err != nil {
		return nil, m.err
	}
	return m.handle, nil
}

type mockHandle struct {
	ch      chan gopacket.Packet
	closed  bool
	closeMu sync.Mutex
}

func (m *mockHandle) Packets() <-chan gopacket.Packet {
	return m.ch
}

func (m *mockHandle) Close() error {
	m.closeMu.Lock()
	defer m.closeMu.Unlock()
	m.closed = true
	return nil
}

func (m *mockHandle) IsClosed() bool {
	m.closeMu.Lock()
	defer m.closeMu.Unlock()
	return m.closed
}

func TestProtocolCode(t *testing.T) {
	tests := []struct {
		name     string
		input    string
		expected float64
	}{
		{name: "tcp", input: "TCP", expected: 6},
		{name: "udp", input: "UDP", expected: 17},
		{name: "unknown", input: "ICMP", expected: 0},
		{name: "empty", input: "", expected: 0},
	}

	for _, test := range tests {
		if got := protocolCode(test.input); got != test.expected {
			t.Fatalf("%s: expected %v, got %v", test.name, test.expected, got)
		}
	}
}

func TestTCPFlags(t *testing.T) {
	flags := layers.TCP{FIN: true, SYN: true, ACK: true}
	if got := tcpFlags(&flags); got != 19 {
		t.Fatalf("expected flags 19, got %d", got)
	}

	all := layers.TCP{
		FIN: true,
		SYN: true,
		RST: true,
		PSH: true,
		ACK: true,
		URG: true,
		ECE: true,
		CWR: true,
	}
	if got := tcpFlags(&all); got != 255 {
		t.Fatalf("expected flags 255, got %d", got)
	}
}

func TestBuildRecordsNoIPv4(t *testing.T) {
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
	raw, flow := buildRecords(packet)
	if raw != nil || flow != nil {
		t.Fatal("expected nil records when no IPv4 layer")
	}
}

func TestBuildRecordsTCP(t *testing.T) {
	srcIP := net.IPv4(10, 0, 0, 1)
	dstIP := net.IPv4(10, 0, 0, 2)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      64,
		Protocol: layers.IPProtocolTCP,
	}
	tcp := &layers.TCP{
		SrcPort:  1234,
		DstPort:  8080,
		Window:   2048,
		SYN:      true,
		ACK:      true,
		Checksum: 1,
	}
	tcp.SetNetworkLayerForChecksum(ip)

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buffer, options, ip, tcp, gopacket.Payload([]byte("abc"))); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, flow := buildRecords(packet)
	if raw == nil || flow == nil {
		t.Fatal("expected non-nil records")
	}
	if raw.Protocol != "TCP" || flow.Protocol != "TCP" {
		t.Fatalf("expected TCP protocol, got raw=%q flow=%q", raw.Protocol, flow.Protocol)
	}
	if raw.SrcIP != srcIP.String() || raw.DstIP != dstIP.String() {
		t.Fatalf("unexpected IPs: %s -> %s", raw.SrcIP, raw.DstIP)
	}
	if raw.Features["src_port"] != float64(tcp.SrcPort) || raw.Features["dst_port"] != float64(tcp.DstPort) {
		t.Fatalf("unexpected ports: %v -> %v", raw.Features["src_port"], raw.Features["dst_port"])
	}
	if raw.Features["window_size"] != float64(tcp.Window) {
		t.Fatalf("unexpected window size: %v", raw.Features["window_size"])
	}
	if raw.Features["flags"] != float64(tcpFlags(tcp)) {
		t.Fatalf("unexpected flags: %v", raw.Features["flags"])
	}
	if raw.Features["protocol"] != 6 {
		t.Fatalf("expected protocol code 6, got %v", raw.Features["protocol"])
	}
	if raw.Features["ttl"] != float64(ip.TTL) {
		t.Fatalf("expected ttl %d, got %v", ip.TTL, raw.Features["ttl"])
	}
	if raw.Features["payload_len"] != float64(3) {
		t.Fatalf("expected payload_len 3, got %v", raw.Features["payload_len"])
	}
	if raw.Size == 0 || flow.Size == 0 {
		t.Fatalf("expected packet size > 0")
	}
	if raw.Timestamp.IsZero() || flow.Timestamp.IsZero() {
		t.Fatalf("expected timestamps to be set")
	}
}

func TestBuildRecordsUDP(t *testing.T) {
	srcIP := net.IPv4(10, 0, 0, 3)
	dstIP := net.IPv4(10, 0, 0, 4)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      32,
		Protocol: layers.IPProtocolUDP,
	}
	udp := &layers.UDP{
		SrcPort:  53,
		DstPort:  5353,
		Checksum: 1,
	}
	udp.SetNetworkLayerForChecksum(ip)

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buffer, options, ip, udp, gopacket.Payload([]byte("payload"))); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, flow := buildRecords(packet)
	if raw == nil || flow == nil {
		t.Fatal("expected non-nil records")
	}
	if raw.Protocol != "UDP" || flow.Protocol != "UDP" {
		t.Fatalf("expected UDP protocol, got raw=%q flow=%q", raw.Protocol, flow.Protocol)
	}
	if raw.SrcIP != srcIP.String() || raw.DstIP != dstIP.String() {
		t.Fatalf("unexpected IPs: %s -> %s", raw.SrcIP, raw.DstIP)
	}
	if raw.Features["src_port"] != float64(udp.SrcPort) || raw.Features["dst_port"] != float64(udp.DstPort) {
		t.Fatalf("unexpected ports: %v -> %v", raw.Features["src_port"], raw.Features["dst_port"])
	}
	if raw.Features["window_size"] != 0 || raw.Features["flags"] != 0 {
		t.Fatalf("expected zero window/flags, got %v/%v", raw.Features["window_size"], raw.Features["flags"])
	}
	if raw.Features["protocol"] != 17 {
		t.Fatalf("expected protocol code 17, got %v", raw.Features["protocol"])
	}
	if raw.Features["payload_len"] != 0 {
		t.Fatalf("expected payload_len 0, got %v", raw.Features["payload_len"])
	}
}

func TestBuildRecordsUnknownProtocol(t *testing.T) {
	srcIP := net.IPv4(192, 168, 1, 1)
	dstIP := net.IPv4(192, 168, 1, 2)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      128,
		Protocol: layers.IPProtocolICMPv4,
	}

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true}
	if err := gopacket.SerializeLayers(buffer, options, ip, gopacket.Payload([]byte("x"))); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, flow := buildRecords(packet)
	if raw == nil || flow == nil {
		t.Fatal("expected non-nil records")
	}
	if raw.Protocol != "UNKNOWN" || flow.Protocol != "UNKNOWN" {
		t.Fatalf("expected UNKNOWN protocol, got raw=%q flow=%q", raw.Protocol, flow.Protocol)
	}
	if raw.Features["src_port"] != 0 || raw.Features["dst_port"] != 0 {
		t.Fatalf("expected zero ports, got %v/%v", raw.Features["src_port"], raw.Features["dst_port"])
	}
	if raw.Features["window_size"] != 0 || raw.Features["flags"] != 0 {
		t.Fatalf("expected zero window/flags, got %v/%v", raw.Features["window_size"], raw.Features["flags"])
	}
	if raw.Features["protocol"] != 0 {
		t.Fatalf("expected protocol code 0, got %v", raw.Features["protocol"])
	}
}

func TestBuildRecordsTTLZero(t *testing.T) {
	srcIP := net.IPv4(10, 1, 1, 1)
	dstIP := net.IPv4(10, 1, 1, 2)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      0,
		Protocol: layers.IPProtocolTCP,
	}
	tcp := &layers.TCP{SrcPort: 1111, DstPort: 2222}
	tcp.SetNetworkLayerForChecksum(ip)

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buffer, options, ip, tcp); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, _ := buildRecords(packet)
	if raw == nil {
		t.Fatal("expected raw record")
	}
	if raw.Features["ttl"] != 0 {
		t.Fatalf("expected ttl 0, got %v", raw.Features["ttl"])
	}
}

func TestBuildRecordsEmptyPayload(t *testing.T) {
	srcIP := net.IPv4(10, 2, 2, 1)
	dstIP := net.IPv4(10, 2, 2, 2)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      16,
		Protocol: layers.IPProtocolUDP,
	}
	udp := &layers.UDP{SrcPort: 9090, DstPort: 9091}
	udp.SetNetworkLayerForChecksum(ip)

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buffer, options, ip, udp); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, _ := buildRecords(packet)
	if raw == nil {
		t.Fatal("expected raw record")
	}
	if raw.Features["payload_len"] != 0 {
		t.Fatalf("expected payload_len 0, got %v", raw.Features["payload_len"])
	}
}

func TestBuildRecordsIPv4NoTransport(t *testing.T) {
	srcIP := net.IPv4(172, 16, 0, 1)
	dstIP := net.IPv4(172, 16, 0, 2)
	ip := &layers.IPv4{
		SrcIP: srcIP,
		DstIP: dstIP,
		TTL:   8,
	}

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true}
	if err := gopacket.SerializeLayers(buffer, options, ip); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	packet := gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
	raw, flow := buildRecords(packet)
	if raw == nil || flow == nil {
		t.Fatal("expected non-nil records")
	}
	if raw.Protocol != "UNKNOWN" || flow.Protocol != "UNKNOWN" {
		t.Fatalf("expected UNKNOWN protocol, got raw=%q flow=%q", raw.Protocol, flow.Protocol)
	}
	if raw.Features["src_port"] != 0 || raw.Features["dst_port"] != 0 {
		t.Fatalf("expected zero ports, got %v/%v", raw.Features["src_port"], raw.Features["dst_port"])
	}
	if raw.Features["window_size"] != 0 || raw.Features["flags"] != 0 {
		t.Fatalf("expected zero window/flags, got %v/%v", raw.Features["window_size"], raw.Features["flags"])
	}
}

func makeTCPPacket(t *testing.T, payload []byte) gopacket.Packet {
	t.Helper()
	srcIP := net.IPv4(10, 9, 0, 1)
	dstIP := net.IPv4(10, 9, 0, 2)
	ip := &layers.IPv4{
		SrcIP:    srcIP,
		DstIP:    dstIP,
		TTL:      64,
		Protocol: layers.IPProtocolTCP,
	}
	tcp := &layers.TCP{SrcPort: 1234, DstPort: 8080, SYN: true}
	tcp.SetNetworkLayerForChecksum(ip)

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	layersToSerialize := []gopacket.SerializableLayer{ip, tcp}
	if len(payload) > 0 {
		layersToSerialize = append(layersToSerialize, gopacket.Payload(payload))
	}
	if err := gopacket.SerializeLayers(buffer, options, layersToSerialize...); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	return gopacket.NewPacket(buffer.Bytes(), layers.LayerTypeIPv4, gopacket.Default)
}

func TestCollectorRunOpenLiveError(t *testing.T) {
	expected := errors.New("open failed")
	collector := NewCollector("dev0", &mockPublisher{}, nil, &mockCapture{err: expected})

	err := collector.Run(context.Background())
	if err == nil || !strings.Contains(err.Error(), "open capture device") {
		t.Fatalf("expected open capture device error, got %v", err)
	}
}

func TestCollectorRunPublishSuccess(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})

	handle.ch <- makeTCPPacket(t, []byte("abc"))
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || err.Error() != "packet source closed" {
		t.Fatalf("expected packet source closed error, got %v", err)
	}

	publisher.mu.Lock()
	defer publisher.mu.Unlock()
	if len(publisher.rawPackets) != 1 || len(publisher.flowPackets) != 1 {
		t.Fatalf("expected 1 raw and 1 flow publish, got %d/%d", len(publisher.rawPackets), len(publisher.flowPackets))
	}
}

func TestCollectorRunPausedSkipsPublish(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{}
	control := NewController()
	control.Pause()
	collector := NewCollector("dev0", publisher, control, &mockCapture{handle: handle})

	handle.ch <- makeTCPPacket(t, []byte("abc"))
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || err.Error() != "packet source closed" {
		t.Fatalf("expected packet source closed error, got %v", err)
	}

	publisher.mu.Lock()
	defer publisher.mu.Unlock()
	if len(publisher.rawPackets) != 0 || len(publisher.flowPackets) != 0 {
		t.Fatalf("expected no publishes while paused, got %d/%d", len(publisher.rawPackets), len(publisher.flowPackets))
	}
}

func TestCollectorRunPublishRawError(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{rawErr: errors.New("raw fail")}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})

	handle.ch <- makeTCPPacket(t, []byte("abc"))
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || !strings.Contains(err.Error(), "publish raw packet") {
		t.Fatalf("expected publish raw packet error, got %v", err)
	}
}

func TestCollectorRunPublishParsedError(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{parsedErr: errors.New("parsed fail")}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})

	handle.ch <- makeTCPPacket(t, []byte("abc"))
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || !strings.Contains(err.Error(), "publish parsed flow") {
		t.Fatalf("expected publish parsed flow error, got %v", err)
	}
}

func TestCollectorRunContextCancel(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})

	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	err := collector.Run(ctx)
	if err == nil || !errors.Is(err, context.Canceled) {
		t.Fatalf("expected context.Canceled, got %v", err)
	}
	if !handle.IsClosed() {
		t.Fatal("expected handle to be closed")
	}
}

func TestCollectorRunPacketsClosedCallsClose(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})

	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || err.Error() != "packet source closed" {
		t.Fatalf("expected packet source closed error, got %v", err)
	}
	if !handle.IsClosed() {
		t.Fatal("expected handle to be closed")
	}
}

func TestNewPcapCapture(t *testing.T) {
	capture := NewPcapCapture()
	if capture == nil {
		t.Fatal("expected non-nil capture")
	}
}

func TestNewCollectorDefaultCapture(t *testing.T) {
	collector := NewCollector("dev0", &mockPublisher{}, nil, nil)
	if collector.capture == nil {
		t.Fatal("expected default capture")
	}
	if _, ok := collector.capture.(*pcapCapture); !ok {
		t.Fatalf("expected *pcapCapture, got %T", collector.capture)
	}
}
