package capture

import (
	"context"
	"errors"
	"math"
	"net"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/google/gopacket"
	"github.com/google/gopacket/layers"
	"github.com/google/gopacket/pcapgo"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

type mockPublisher struct {
	mu          sync.Mutex
	rawPackets  []model.RawPacket
	flowPackets []model.FlowRecord
	rawErr      error
	parsedErr   error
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

func (m *mockCapture) OpenLive(string, int32, bool, time.Duration) (PacketHandle, error) {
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
}

func TestBuildPacketRecordNoIP(t *testing.T) {
	eth := &layers.Ethernet{
		SrcMAC:       net.HardwareAddr{0x00, 0x11, 0x22, 0x33, 0x44, 0x55},
		DstMAC:       net.HardwareAddr{0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
		EthernetType: layers.EthernetTypeARP,
	}
	arp := &layers.ARP{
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

	packet := serializePacket(t, time.Now().UTC(), layers.LayerTypeEthernet, eth, arp)
	raw, meta := buildPacketRecord(packet)
	if raw != nil || meta != nil {
		t.Fatal("expected nil packet records for non-IP packet")
	}
}

func TestBuildPacketRecordTCP(t *testing.T) {
	ts := time.Date(2026, 4, 11, 12, 0, 0, 0, time.UTC)
	packet := makeTCPPacket(t, tcpPacketSpec{
		timestamp: ts,
		srcIP:     "10.0.0.1",
		dstIP:     "10.0.0.2",
		srcPort:   1234,
		dstPort:   8080,
		ttl:       64,
		window:    4096,
		payload:   []byte("abc"),
		syn:       true,
		ack:       true,
	})

	raw, meta := buildPacketRecord(packet)
	if raw == nil || meta == nil {
		t.Fatal("expected non-nil packet records")
	}
	if raw.SrcPort != 1234 || raw.DstPort != 8080 {
		t.Fatalf("unexpected ports: %d -> %d", raw.SrcPort, raw.DstPort)
	}
	if raw.Protocol != "TCP" {
		t.Fatalf("expected TCP protocol, got %q", raw.Protocol)
	}
	if raw.Features["window_size"] != 4096 {
		t.Fatalf("unexpected window size: %v", raw.Features["window_size"])
	}
	if raw.Features["payload_len"] != 3 {
		t.Fatalf("expected payload_len 3, got %v", raw.Features["payload_len"])
	}
	if !raw.Timestamp.Equal(ts) {
		t.Fatalf("expected timestamp %v, got %v", ts, raw.Timestamp)
	}
}

func TestBuildPacketRecordIPv6UDP(t *testing.T) {
	ts := time.Date(2026, 4, 11, 12, 0, 1, 0, time.UTC)
	ipv6 := &layers.IPv6{
		Version:    6,
		HopLimit:   32,
		NextHeader: layers.IPProtocolUDP,
		SrcIP:      net.ParseIP("2001:db8::1"),
		DstIP:      net.ParseIP("2001:db8::2"),
	}
	udp := &layers.UDP{SrcPort: 53, DstPort: 5300}
	udp.SetNetworkLayerForChecksum(ipv6)

	packet := serializePacket(t, ts, layers.LayerTypeIPv6, ipv6, udp, gopacket.Payload([]byte("payload")))
	raw, meta := buildPacketRecord(packet)
	if raw == nil || meta == nil {
		t.Fatal("expected non-nil packet records")
	}
	if raw.Protocol != "UDP" {
		t.Fatalf("expected UDP protocol, got %q", raw.Protocol)
	}
	if raw.Features["protocol"] != 17 {
		t.Fatalf("expected protocol code 17, got %v", raw.Features["protocol"])
	}
	if raw.Features["ttl"] != 32 {
		t.Fatalf("expected ttl 32, got %v", raw.Features["ttl"])
	}
}

func TestCollectorRunOpenLiveError(t *testing.T) {
	expected := errors.New("open failed")
	collector := NewCollector("dev0", &mockPublisher{}, nil, &mockCapture{err: expected})

	err := collector.Run(context.Background())
	if err == nil || !strings.Contains(err.Error(), "open capture device") {
		t.Fatalf("expected open capture device error, got %v", err)
	}
}

func TestCollectorRunPublishesAggregatedFlowOnClose(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 4)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})
	collector.flushInterval = 10 * time.Second

	base := time.Date(2026, 4, 11, 12, 0, 0, 0, time.UTC)
	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: base,
		srcIP:     "10.1.0.1",
		dstIP:     "10.1.0.2",
		srcPort:   40000,
		dstPort:   443,
		ttl:       64,
		window:    2048,
		syn:       true,
	})
	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: base.Add(20 * time.Millisecond),
		srcIP:     "10.1.0.2",
		dstIP:     "10.1.0.1",
		srcPort:   443,
		dstPort:   40000,
		ttl:       60,
		window:    1024,
		ack:       true,
		payload:   []byte("ok"),
	})
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || err.Error() != "packet source closed" {
		t.Fatalf("expected packet source closed error, got %v", err)
	}

	publisher.mu.Lock()
	defer publisher.mu.Unlock()
	if len(publisher.rawPackets) != 2 {
		t.Fatalf("expected 2 raw packets, got %d", len(publisher.rawPackets))
	}
	if len(publisher.flowPackets) != 1 {
		t.Fatalf("expected 1 aggregated flow, got %d", len(publisher.flowPackets))
	}
	flow := publisher.flowPackets[0]
	if flow.Protocol != "TCP" {
		t.Fatalf("expected TCP flow, got %q", flow.Protocol)
	}
	if flow.PacketCount != 2 || flow.ByteCount == 0 {
		t.Fatalf("unexpected flow counters: packets=%d bytes=%d", flow.PacketCount, flow.ByteCount)
	}
	if flow.SrcIP != "10.1.0.1" || flow.DstIP != "10.1.0.2" {
		t.Fatalf("unexpected flow direction: %s -> %s", flow.SrcIP, flow.DstIP)
	}
	if flow.Features["fwd_pkts"] != 1 || flow.Features["bwd_pkts"] != 1 {
		t.Fatalf("unexpected directional packet counts: %+v", flow.Features)
	}
	if flow.Features["fwd_pkt_len_mean"] <= 0 || flow.Features["bwd_pkt_len_mean"] <= 0 {
		t.Fatalf("expected directional packet length means, got %+v", flow.Features)
	}
	if flow.Features["subflow_fwd_pkts"] != 1 || flow.Features["subflow_bwd_pkts"] != 1 {
		t.Fatalf("unexpected subflow packet counts: %+v", flow.Features)
	}
	if flow.Features["init_fwd_win_bytes"] != 2048 || flow.Features["init_bwd_win_bytes"] != 1024 {
		t.Fatalf("unexpected initial window sizes: %+v", flow.Features)
	}
	if flow.Features["flow_duration"] <= 0 {
		t.Fatalf("expected positive flow duration, got %v", flow.Features["flow_duration"])
	}
	if flow.Features["fwd_pkts_per_sec"] <= 0 || flow.Features["bwd_pkts_per_sec"] <= 0 {
		t.Fatalf("expected positive directional packet rates, got %+v", flow.Features)
	}
}

func TestCollectorRunFlushesOnFIN(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 2)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})
	collector.flushInterval = 10 * time.Second

	base := time.Date(2026, 4, 11, 12, 1, 0, 0, time.UTC)
	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: base,
		srcIP:     "10.2.0.1",
		dstIP:     "10.2.0.2",
		srcPort:   50000,
		dstPort:   80,
		ttl:       64,
		window:    4096,
		syn:       true,
	})
	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: base.Add(10 * time.Millisecond),
		srcIP:     "10.2.0.1",
		dstIP:     "10.2.0.2",
		srcPort:   50000,
		dstPort:   80,
		ttl:       64,
		window:    4096,
		fin:       true,
		ack:       true,
	})
	close(handle.ch)

	err := collector.Run(context.Background())
	if err == nil || err.Error() != "packet source closed" {
		t.Fatalf("expected packet source closed error, got %v", err)
	}

	publisher.mu.Lock()
	defer publisher.mu.Unlock()
	if len(publisher.flowPackets) != 1 {
		t.Fatalf("expected 1 flushed flow, got %d", len(publisher.flowPackets))
	}
	flow := publisher.flowPackets[0]
	if flow.Features["fin_flag_count"] != 1 {
		t.Fatalf("expected fin_flag_count 1, got %v", flow.Features["fin_flag_count"])
	}
	if flow.Features["packet_len_std"] != 0 {
		t.Fatalf("expected zero packet_len_std for identical packet sizes, got %v", flow.Features["packet_len_std"])
	}
}

func TestCollectorRunPausedSkipsPublish(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{}
	control := NewController()
	control.Pause()
	collector := NewCollector("dev0", publisher, control, &mockCapture{handle: handle})

	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: time.Date(2026, 4, 11, 12, 2, 0, 0, time.UTC),
		srcIP:     "10.3.0.1",
		dstIP:     "10.3.0.2",
		srcPort:   1234,
		dstPort:   8080,
		ttl:       64,
		window:    1024,
		syn:       true,
	})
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

	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: time.Date(2026, 4, 11, 12, 3, 0, 0, time.UTC),
		srcIP:     "10.4.0.1",
		dstIP:     "10.4.0.2",
		srcPort:   1234,
		dstPort:   8080,
		ttl:       64,
		window:    1024,
		syn:       true,
	})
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
	collector.flushInterval = 10 * time.Second

	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: time.Date(2026, 4, 11, 12, 4, 0, 0, time.UTC),
		srcIP:     "10.5.0.1",
		dstIP:     "10.5.0.2",
		srcPort:   1234,
		dstPort:   8080,
		ttl:       64,
		window:    1024,
		syn:       true,
	})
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

func TestCollectorRunIdleTimeoutFlush(t *testing.T) {
	handle := &mockHandle{ch: make(chan gopacket.Packet, 1)}
	publisher := &mockPublisher{}
	collector := NewCollector("dev0", publisher, nil, &mockCapture{handle: handle})
	collector.idleTimeout = 20 * time.Millisecond
	collector.flushInterval = 5 * time.Millisecond

	handle.ch <- makeTCPPacket(t, tcpPacketSpec{
		timestamp: time.Date(2026, 4, 11, 12, 5, 0, 0, time.UTC),
		srcIP:     "10.6.0.1",
		dstIP:     "10.6.0.2",
		srcPort:   1234,
		dstPort:   8080,
		ttl:       64,
		window:    1024,
		syn:       true,
	})

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	done := make(chan error, 1)
	go func() {
		done <- collector.Run(ctx)
	}()

	time.Sleep(60 * time.Millisecond)
	cancel()
	err := <-done
	if err == nil || !errors.Is(err, context.Canceled) {
		t.Fatalf("expected context.Canceled, got %v", err)
	}

	publisher.mu.Lock()
	defer publisher.mu.Unlock()
	if len(publisher.flowPackets) == 0 {
		t.Fatal("expected idle timeout to flush at least one flow")
	}
}

func TestUpsertSessionTracksActiveAndIdleStats(t *testing.T) {
	sessions := make(map[flowKey]*flowSession)
	base := time.Date(2026, 4, 12, 8, 0, 0, 0, time.UTC)
	idleThreshold := 5 * time.Second

	first := packetMeta{
		timestamp:  base,
		srcIP:      "10.7.0.1",
		dstIP:      "10.7.0.2",
		srcPort:    34567,
		dstPort:    443,
		protocol:   "TCP",
		size:       100,
		windowSize: 2048,
		syn:        true,
	}
	second := packetMeta{
		timestamp:  base.Add(2 * time.Second),
		srcIP:      "10.7.0.1",
		dstIP:      "10.7.0.2",
		srcPort:    34567,
		dstPort:    443,
		protocol:   "TCP",
		size:       120,
		windowSize: 2048,
		ack:        true,
	}
	third := packetMeta{
		timestamp:  base.Add(8 * time.Second),
		srcIP:      "10.7.0.1",
		dstIP:      "10.7.0.2",
		srcPort:    34567,
		dstPort:    443,
		protocol:   "TCP",
		size:       140,
		windowSize: 2048,
		ack:        true,
	}

	if _, completed := upsertSession(sessions, first, idleThreshold); completed {
		t.Fatal("did not expect flow completion for first packet")
	}
	if _, completed := upsertSession(sessions, second, idleThreshold); completed {
		t.Fatal("did not expect flow completion for second packet")
	}
	flow, completed := upsertSession(sessions, packetMeta{
		timestamp:  third.timestamp,
		srcIP:      third.srcIP,
		dstIP:      third.dstIP,
		srcPort:    third.srcPort,
		dstPort:    third.dstPort,
		protocol:   third.protocol,
		size:       third.size,
		windowSize: third.windowSize,
		fin:        true,
		ack:        true,
	}, idleThreshold)
	if !completed {
		t.Fatal("expected FIN packet to complete flow")
	}

	if got := flow.Features["active_mean"]; got != 1000 {
		t.Fatalf("expected active_mean 1000ms, got %v", got)
	}
	if got := flow.Features["active_max"]; got != 2000 {
		t.Fatalf("expected active_max 2000ms, got %v", got)
	}
	if got := flow.Features["active_min"]; got != 0 {
		t.Fatalf("expected active_min 0ms, got %v", got)
	}
	if got := flow.Features["idle_mean"]; got != 6000 {
		t.Fatalf("expected idle_mean 6000ms, got %v", got)
	}
	if got := flow.Features["idle_max"]; got != 6000 {
		t.Fatalf("expected idle_max 6000ms, got %v", got)
	}
	if got := flow.Features["idle_min"]; got != 6000 {
		t.Fatalf("expected idle_min 6000ms, got %v", got)
	}
}

func TestNewPcapCapture(t *testing.T) {
	if NewPcapCapture() == nil {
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

func TestFlowRecordSanitizesNonFiniteFeatures(t *testing.T) {
	session := &flowSession{
		startTime:     time.Date(2026, 4, 14, 12, 0, 0, 0, time.UTC),
		lastSeen:      time.Date(2026, 4, 14, 12, 0, 1, 0, time.UTC),
		activeStart:   time.Date(2026, 4, 14, 12, 0, 0, 0, time.UTC),
		originSrcIP:   "10.0.0.1",
		originDstIP:   "10.0.0.2",
		originSrcPort: 1234,
		originDstPort: 443,
		protocol:      "TCP",
		totalPackets:  1,
		totalBytes:    128,
		fwdPackets:    1,
		fwdBytes:      128,
		packetLen: statsTracker{
			count: 1,
			sum:   128,
			avg:   128,
			m2:    math.NaN(),
			min:   128,
			max:   128,
		},
		fwdPktLen: statsTracker{
			count: 1,
			sum:   128,
			avg:   128,
			m2:    math.Inf(1),
			min:   128,
			max:   128,
		},
		bwdPktLen: statsTracker{},
		flowIAT: statsTracker{
			count: 1,
			sum:   0,
			avg:   0,
			m2:    math.Inf(-1),
			min:   0,
			max:   0,
		},
	}

	flow := session.toFlowRecord()
	for key, value := range flow.Features {
		if math.IsNaN(value) || math.IsInf(value, 0) {
			t.Fatalf("expected finite feature %s, got %v", key, value)
		}
	}
}

type tcpPacketSpec struct {
	timestamp time.Time
	srcIP     string
	dstIP     string
	srcPort   uint16
	dstPort   uint16
	ttl       uint8
	window    uint16
	payload   []byte
	fin       bool
	syn       bool
	rst       bool
	psh       bool
	ack       bool
	urg       bool
	ece       bool
	cwr       bool
}

func makeTCPPacket(t *testing.T, spec tcpPacketSpec) gopacket.Packet {
	t.Helper()

	ip := &layers.IPv4{
		Version:  4,
		TTL:      spec.ttl,
		Protocol: layers.IPProtocolTCP,
		SrcIP:    net.ParseIP(spec.srcIP).To4(),
		DstIP:    net.ParseIP(spec.dstIP).To4(),
	}
	tcp := &layers.TCP{
		SrcPort: layers.TCPPort(spec.srcPort),
		DstPort: layers.TCPPort(spec.dstPort),
		Window:  spec.window,
		FIN:     spec.fin,
		SYN:     spec.syn,
		RST:     spec.rst,
		PSH:     spec.psh,
		ACK:     spec.ack,
		URG:     spec.urg,
		ECE:     spec.ece,
		CWR:     spec.cwr,
	}
	tcp.SetNetworkLayerForChecksum(ip)

	layersToSerialize := []gopacket.SerializableLayer{ip, tcp}
	if len(spec.payload) > 0 {
		layersToSerialize = append(layersToSerialize, gopacket.Payload(spec.payload))
	}

	return serializePacket(t, spec.timestamp, layers.LayerTypeIPv4, layersToSerialize...)
}

func serializePacket(
	t *testing.T,
	timestamp time.Time,
	firstLayer gopacket.LayerType,
	layersToSerialize ...gopacket.SerializableLayer,
) gopacket.Packet {
	t.Helper()

	buffer := gopacket.NewSerializeBuffer()
	options := gopacket.SerializeOptions{FixLengths: true, ComputeChecksums: true}
	if err := gopacket.SerializeLayers(buffer, options, layersToSerialize...); err != nil {
		t.Fatalf("serialize packet: %v", err)
	}

	ci := gopacket.CaptureInfo{
		Timestamp:     timestamp,
		CaptureLength: len(buffer.Bytes()),
		Length:        len(buffer.Bytes()),
	}
	packet := gopacket.NewPacket(buffer.Bytes(), firstLayer, gopacket.Default)
	packet.Metadata().CaptureInfo = ci
	packet.Metadata().Timestamp = timestamp
	packet.Metadata().Truncated = false
	packet.Metadata().AncillaryData = append(packet.Metadata().AncillaryData[:0], pcapgo.NgInterface{})
	return packet
}
