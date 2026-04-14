package capture

import (
	"context"
	"crypto/sha1"
	"encoding/hex"
	"errors"
	"fmt"
	"log"
	"math"
	"net"
	"sort"
	"time"

	"github.com/google/gopacket"
	"github.com/google/gopacket/layers"
	"github.com/google/gopacket/pcap"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
)

const (
	defaultIdleTimeout   = 5 * time.Second
	defaultFlushInterval = 1 * time.Second
)

type Publisher interface {
	PublishRaw(packet model.RawPacket) error
	PublishParsed(flow model.FlowRecord) error
}

type PacketCapture interface {
	OpenLive(device string, snaplen int32, promisc bool, timeout time.Duration) (PacketHandle, error)
}

type PacketHandle interface {
	Packets() <-chan gopacket.Packet
	Close() error
}

type Collector struct {
	device        string
	publisher     Publisher
	control       *Controller
	capture       PacketCapture
	idleTimeout   time.Duration
	flushInterval time.Duration
}

type pcapCapture struct{}

type pcapHandle struct {
	handle *pcap.Handle
	source *gopacket.PacketSource
}

type packetMeta struct {
	timestamp  time.Time
	srcIP      string
	dstIP      string
	srcPort    uint16
	dstPort    uint16
	protocol   string
	protocolID float64
	size       int
	payloadLen int
	ttl        uint8
	windowSize uint16
	flags      int
	fin        bool
	syn        bool
	rst        bool
	psh        bool
	ack        bool
	urg        bool
	ece        bool
	cwr        bool
}

type flowKey struct {
	protocol string
	aIP      string
	aPort    uint16
	bIP      string
	bPort    uint16
}

type statsTracker struct {
	count int
	sum   float64
	avg   float64
	m2    float64
	min   float64
	max   float64
}

type flowSession struct {
	key flowKey

	startTime   time.Time
	lastSeen    time.Time
	lastAny     time.Time
	lastFwd     time.Time
	lastBwd     time.Time
	activeStart time.Time

	originSrcIP   string
	originDstIP   string
	originSrcPort uint16
	originDstPort uint16
	protocol      string

	totalPackets int
	totalBytes   int
	fwdPackets   int
	bwdPackets   int
	fwdBytes     int
	bwdBytes     int

	packetLen   statsTracker
	fwdPktLen   statsTracker
	bwdPktLen   statsTracker
	flowIAT     statsTracker
	fwdIAT      statsTracker
	bwdIAT      statsTracker
	activeStats statsTracker
	idleStats   statsTracker

	synCount int
	finCount int
	rstCount int
	pshCount int
	ackCount int
	urgCount int
	eceCount int
	cwrCount int

	initFwdWindow uint16
	initBwdWindow uint16
}

func NewCollector(device string, publisher Publisher, control *Controller, capture PacketCapture) *Collector {
	if capture == nil {
		capture = NewPcapCapture()
	}
	return &Collector{
		device:        device,
		publisher:     publisher,
		control:       control,
		capture:       capture,
		idleTimeout:   defaultIdleTimeout,
		flushInterval: defaultFlushInterval,
	}
}

func NewPcapCapture() PacketCapture {
	return &pcapCapture{}
}

func (pcapCapture) OpenLive(device string, snaplen int32, promisc bool, timeout time.Duration) (PacketHandle, error) {
	handle, err := pcap.OpenLive(device, snaplen, promisc, timeout)
	if err != nil {
		return nil, err
	}
	source := gopacket.NewPacketSource(handle, handle.LinkType())
	return &pcapHandle{handle: handle, source: source}, nil
}

func (h *pcapHandle) Packets() <-chan gopacket.Packet {
	return h.source.Packets()
}

func (h *pcapHandle) Close() error {
	h.handle.Close()
	return nil
}

func (c *Collector) Run(ctx context.Context) error {
	log.Printf("opening capture device: %s", c.device)
	handle, err := c.capture.OpenLive(c.device, 1600, true, pcap.BlockForever)
	if err != nil {
		return fmt.Errorf("open capture device: %w", err)
	}
	log.Printf("capture device %s opened successfully", c.device)
	defer func() {
		_ = handle.Close()
	}()

	sessions := make(map[flowKey]*flowSession)
	ticker := time.NewTicker(c.flushInterval)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			if err := c.flushAll(sessions); err != nil {
				return err
			}
			return ctx.Err()
		case now := <-ticker.C:
			if err := c.flushExpired(sessions, now.UTC()); err != nil {
				return err
			}
		case packet, ok := <-handle.Packets():
			if !ok {
				if err := c.flushAll(sessions); err != nil {
					return err
				}
				return errors.New("packet source closed")
			}
			if c.control != nil && c.control.IsPaused() {
				continue
			}

			raw, meta := buildPacketRecord(packet)
			if raw == nil || meta == nil {
				continue
			}
			if err := c.publisher.PublishRaw(*raw); err != nil {
				return fmt.Errorf("publish raw packet: %w", err)
			}

			flow, completed := upsertSession(sessions, *meta, c.idleTimeout)
			if completed {
				if err := c.publisher.PublishParsed(flow); err != nil {
					return fmt.Errorf("publish parsed flow: %w", err)
				}
			}
		}
	}
}

func (c *Collector) flushExpired(sessions map[flowKey]*flowSession, now time.Time) error {
	var expiredKeys []flowKey
	for key, session := range sessions {
		if now.Sub(session.lastSeen) >= c.idleTimeout {
			expiredKeys = append(expiredKeys, key)
		}
	}
	if len(expiredKeys) == 0 {
		return nil
	}
	sort.Slice(expiredKeys, func(i, j int) bool {
		return keyString(expiredKeys[i]) < keyString(expiredKeys[j])
	})
	for _, key := range expiredKeys {
		flow := sessions[key].toFlowRecord()
		delete(sessions, key)
		if err := c.publisher.PublishParsed(flow); err != nil {
			return fmt.Errorf("publish parsed flow: %w", err)
		}
	}
	return nil
}

func (c *Collector) flushAll(sessions map[flowKey]*flowSession) error {
	if len(sessions) == 0 {
		return nil
	}
	keys := make([]flowKey, 0, len(sessions))
	for key := range sessions {
		keys = append(keys, key)
	}
	sort.Slice(keys, func(i, j int) bool {
		return keyString(keys[i]) < keyString(keys[j])
	})
	for _, key := range keys {
		flow := sessions[key].toFlowRecord()
		delete(sessions, key)
		if err := c.publisher.PublishParsed(flow); err != nil {
			return fmt.Errorf("publish parsed flow: %w", err)
		}
	}
	return nil
}

func buildPacketRecord(packet gopacket.Packet) (*model.RawPacket, *packetMeta) {
	meta := parsePacket(packet)
	if meta == nil {
		return nil, nil
	}

	raw := &model.RawPacket{
		Timestamp: meta.timestamp,
		SrcIP:     meta.srcIP,
		DstIP:     meta.dstIP,
		SrcPort:   meta.srcPort,
		DstPort:   meta.dstPort,
		Protocol:  meta.protocol,
		Size:      meta.size,
		Features: map[string]float64{
			"packet_size": float64(meta.size),
			"protocol":    meta.protocolID,
			"ttl":         float64(meta.ttl),
			"payload_len": float64(meta.payloadLen),
			"src_port":    float64(meta.srcPort),
			"dst_port":    float64(meta.dstPort),
			"window_size": float64(meta.windowSize),
			"flags":       float64(meta.flags),
		},
	}

	return raw, meta
}

func parsePacket(packet gopacket.Packet) *packetMeta {
	timestamp := time.Now().UTC()
	if metadata := packet.Metadata(); metadata != nil && !metadata.Timestamp.IsZero() {
		timestamp = metadata.Timestamp.UTC()
	}

	var srcIP net.IP
	var dstIP net.IP
	var ttl uint8

	switch {
	case packet.Layer(layers.LayerTypeIPv4) != nil:
		ip, _ := packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)
		if ip == nil {
			return nil
		}
		srcIP = ip.SrcIP
		dstIP = ip.DstIP
		ttl = ip.TTL
	case packet.Layer(layers.LayerTypeIPv6) != nil:
		ip, _ := packet.Layer(layers.LayerTypeIPv6).(*layers.IPv6)
		if ip == nil {
			return nil
		}
		srcIP = ip.SrcIP
		dstIP = ip.DstIP
		ttl = ip.HopLimit
	default:
		return nil
	}

	meta := &packetMeta{
		timestamp: timestamp,
		srcIP:     srcIP.String(),
		dstIP:     dstIP.String(),
		protocol:  "UNKNOWN",
		size:      len(packet.Data()),
		ttl:       ttl,
	}

	if appLayer := packet.ApplicationLayer(); appLayer != nil {
		meta.payloadLen = len(appLayer.Payload())
	}

	switch {
	case packet.Layer(layers.LayerTypeTCP) != nil:
		tcp, _ := packet.Layer(layers.LayerTypeTCP).(*layers.TCP)
		if tcp == nil {
			return nil
		}
		meta.protocol = "TCP"
		meta.protocolID = protocolCode(meta.protocol)
		meta.srcPort = uint16(tcp.SrcPort)
		meta.dstPort = uint16(tcp.DstPort)
		meta.windowSize = tcp.Window
		meta.flags = tcpFlags(tcp)
		meta.fin = tcp.FIN
		meta.syn = tcp.SYN
		meta.rst = tcp.RST
		meta.psh = tcp.PSH
		meta.ack = tcp.ACK
		meta.urg = tcp.URG
		meta.ece = tcp.ECE
		meta.cwr = tcp.CWR
	case packet.Layer(layers.LayerTypeUDP) != nil:
		udp, _ := packet.Layer(layers.LayerTypeUDP).(*layers.UDP)
		if udp == nil {
			return nil
		}
		meta.protocol = "UDP"
		meta.protocolID = protocolCode(meta.protocol)
		meta.srcPort = uint16(udp.SrcPort)
		meta.dstPort = uint16(udp.DstPort)
	default:
		meta.protocolID = protocolCode(meta.protocol)
	}

	return meta
}

func upsertSession(sessions map[flowKey]*flowSession, meta packetMeta, idleTimeout time.Duration) (model.FlowRecord, bool) {
	key := newFlowKey(meta.protocol, meta.srcIP, meta.srcPort, meta.dstIP, meta.dstPort)
	session, ok := sessions[key]
	if !ok {
		session = &flowSession{
			key:           key,
			startTime:     meta.timestamp,
			lastSeen:      meta.timestamp,
			activeStart:   meta.timestamp,
			originSrcIP:   meta.srcIP,
			originDstIP:   meta.dstIP,
			originSrcPort: meta.srcPort,
			originDstPort: meta.dstPort,
			protocol:      meta.protocol,
		}
		sessions[key] = session
	}

	isForward := meta.srcIP == session.originSrcIP &&
		meta.dstIP == session.originDstIP &&
		meta.srcPort == session.originSrcPort &&
		meta.dstPort == session.originDstPort

	session.consume(meta, isForward, idleTimeout)

	if meta.fin || meta.rst {
		flow := session.toFlowRecord()
		delete(sessions, key)
		return flow, true
	}
	return model.FlowRecord{}, false
}

func (s *flowSession) consume(meta packetMeta, isForward bool, idleTimeout time.Duration) {
	if !s.lastSeen.IsZero() && !s.activeStart.IsZero() {
		gap := meta.timestamp.Sub(s.lastSeen)
		if gap > idleTimeout {
			s.activeStats.observe(durationMillisBetween(s.activeStart, s.lastSeen))
			s.idleStats.observe(gap.Seconds() * 1000)
			s.activeStart = meta.timestamp
		}
	}

	s.totalPackets++
	s.totalBytes += meta.size
	s.packetLen.observe(float64(meta.size))

	if !s.lastAny.IsZero() {
		s.flowIAT.observe(meta.timestamp.Sub(s.lastAny).Seconds() * 1000)
	}
	s.lastAny = meta.timestamp
	s.lastSeen = meta.timestamp

	if isForward {
		s.fwdPackets++
		s.fwdBytes += meta.size
		s.fwdPktLen.observe(float64(meta.size))
		if s.fwdPackets == 1 {
			s.initFwdWindow = meta.windowSize
		}
		if !s.lastFwd.IsZero() {
			s.fwdIAT.observe(meta.timestamp.Sub(s.lastFwd).Seconds() * 1000)
		}
		s.lastFwd = meta.timestamp
	} else {
		s.bwdPackets++
		s.bwdBytes += meta.size
		s.bwdPktLen.observe(float64(meta.size))
		if s.bwdPackets == 1 {
			s.initBwdWindow = meta.windowSize
		}
		if !s.lastBwd.IsZero() {
			s.bwdIAT.observe(meta.timestamp.Sub(s.lastBwd).Seconds() * 1000)
		}
		s.lastBwd = meta.timestamp
	}

	if meta.syn {
		s.synCount++
	}
	if meta.fin {
		s.finCount++
	}
	if meta.rst {
		s.rstCount++
	}
	if meta.psh {
		s.pshCount++
	}
	if meta.ack {
		s.ackCount++
	}
	if meta.urg {
		s.urgCount++
	}
	if meta.ece {
		s.eceCount++
	}
	if meta.cwr {
		s.cwrCount++
	}
}

func (s *flowSession) toFlowRecord() model.FlowRecord {
	durationMillis := s.lastSeen.Sub(s.startTime).Seconds() * 1000
	if durationMillis < 0 {
		durationMillis = 0
	}
	activeStats := s.activeStats
	if !s.activeStart.IsZero() && !s.lastSeen.IsZero() {
		activeStats.observe(durationMillisBetween(s.activeStart, s.lastSeen))
	}

	features := map[string]float64{
		"flow_duration":      durationMillis,
		"fwd_pkts":           float64(s.fwdPackets),
		"bwd_pkts":           float64(s.bwdPackets),
		"flow_pkts":          float64(s.totalPackets),
		"fwd_bytes":          float64(s.fwdBytes),
		"bwd_bytes":          float64(s.bwdBytes),
		"flow_bytes":         float64(s.totalBytes),
		"packet_len_min":     s.packetLen.minValue(),
		"packet_len_max":     s.packetLen.maxValue(),
		"packet_len_mean":    s.packetLen.mean(),
		"packet_len_std":     s.packetLen.stdDev(),
		"packet_len_var":     s.packetLen.variance(),
		"pkt_size_avg":       s.packetLen.mean(),
		"fwd_pkt_len_mean":   s.fwdPktLen.mean(),
		"fwd_pkt_len_max":    s.fwdPktLen.maxValue(),
		"fwd_pkt_len_min":    s.fwdPktLen.minValue(),
		"fwd_pkt_len_std":    s.fwdPktLen.stdDev(),
		"fwd_pkt_len_var":    s.fwdPktLen.variance(),
		"bwd_pkt_len_mean":   s.bwdPktLen.mean(),
		"bwd_pkt_len_max":    s.bwdPktLen.maxValue(),
		"bwd_pkt_len_min":    s.bwdPktLen.minValue(),
		"bwd_pkt_len_std":    s.bwdPktLen.stdDev(),
		"bwd_pkt_len_var":    s.bwdPktLen.variance(),
		"flow_iat_min":       s.flowIAT.minValue(),
		"flow_iat_max":       s.flowIAT.maxValue(),
		"flow_iat_mean":      s.flowIAT.mean(),
		"flow_iat_std":       s.flowIAT.stdDev(),
		"flow_iat_var":       s.flowIAT.variance(),
		"fwd_iat_mean":       s.fwdIAT.mean(),
		"fwd_iat_max":        s.fwdIAT.maxValue(),
		"fwd_iat_min":        s.fwdIAT.minValue(),
		"fwd_iat_std":        s.fwdIAT.stdDev(),
		"bwd_iat_mean":       s.bwdIAT.mean(),
		"bwd_iat_max":        s.bwdIAT.maxValue(),
		"bwd_iat_min":        s.bwdIAT.minValue(),
		"bwd_iat_std":        s.bwdIAT.stdDev(),
		"active_mean":        activeStats.mean(),
		"active_max":         activeStats.maxValue(),
		"active_min":         activeStats.minValue(),
		"active_std":         activeStats.stdDev(),
		"idle_mean":          s.idleStats.mean(),
		"idle_max":           s.idleStats.maxValue(),
		"idle_min":           s.idleStats.minValue(),
		"idle_std":           s.idleStats.stdDev(),
		"syn_flag_count":     float64(s.synCount),
		"fin_flag_count":     float64(s.finCount),
		"rst_flag_count":     float64(s.rstCount),
		"psh_flag_count":     float64(s.pshCount),
		"ack_flag_count":     float64(s.ackCount),
		"urg_flag_count":     float64(s.urgCount),
		"ece_flag_count":     float64(s.eceCount),
		"cwr_flag_count":     float64(s.cwrCount),
		"down_up_ratio":      ratio(s.bwdPackets, s.fwdPackets),
		"bytes_per_sec":      rate(float64(s.totalBytes), durationMillis),
		"pkts_per_sec":       rate(float64(s.totalPackets), durationMillis),
		"fwd_pkts_per_sec":   rate(float64(s.fwdPackets), durationMillis),
		"bwd_pkts_per_sec":   rate(float64(s.bwdPackets), durationMillis),
		"subflow_fwd_pkts":   float64(s.fwdPackets),
		"subflow_bwd_pkts":   float64(s.bwdPackets),
		"subflow_fwd_bytes":  float64(s.fwdBytes),
		"subflow_bwd_bytes":  float64(s.bwdBytes),
		"protocol":           protocolCode(s.protocol),
		"src_port":           float64(s.originSrcPort),
		"dst_port":           float64(s.originDstPort),
		"init_fwd_win_bytes": float64(s.initFwdWindow),
		"init_bwd_win_bytes": float64(s.initBwdWindow),
	}
	sanitizeFeatureMap(features)

	return model.FlowRecord{
		ID:          flowID(s),
		Timestamp:   s.lastSeen,
		StartTime:   s.startTime,
		EndTime:     s.lastSeen,
		SrcIP:       s.originSrcIP,
		DstIP:       s.originDstIP,
		SrcPort:     s.originSrcPort,
		DstPort:     s.originDstPort,
		Protocol:    s.protocol,
		PacketCount: s.totalPackets,
		ByteCount:   s.totalBytes,
		Size:        s.totalBytes,
		Features:    features,
	}
}

func durationMillisBetween(start time.Time, end time.Time) float64 {
	durationMillis := end.Sub(start).Seconds() * 1000
	if durationMillis < 0 {
		return 0
	}
	return durationMillis
}

func newFlowKey(protocol string, srcIP string, srcPort uint16, dstIP string, dstPort uint16) flowKey {
	src := endpointString(srcIP, srcPort)
	dst := endpointString(dstIP, dstPort)
	if src <= dst {
		return flowKey{protocol: protocol, aIP: srcIP, aPort: srcPort, bIP: dstIP, bPort: dstPort}
	}
	return flowKey{protocol: protocol, aIP: dstIP, aPort: dstPort, bIP: srcIP, bPort: srcPort}
}

func endpointString(ip string, port uint16) string {
	return net.JoinHostPort(ip, fmt.Sprintf("%d", port))
}

func keyString(key flowKey) string {
	return fmt.Sprintf("%s|%s|%d|%s|%d", key.protocol, key.aIP, key.aPort, key.bIP, key.bPort)
}

func flowID(session *flowSession) string {
	payload := fmt.Sprintf(
		"%s|%d|%s|%d|%s|%d",
		session.originSrcIP,
		session.originSrcPort,
		session.originDstIP,
		session.originDstPort,
		session.protocol,
		session.startTime.UnixNano(),
	)
	sum := sha1.Sum([]byte(payload))
	return hex.EncodeToString(sum[:])
}

func (s *statsTracker) observe(value float64) {
	if s.count == 0 {
		s.min = value
		s.max = value
	} else {
		if value < s.min {
			s.min = value
		}
		if value > s.max {
			s.max = value
		}
	}
	s.count++
	s.sum += value
	delta := value - s.avg
	s.avg += delta / float64(s.count)
	s.m2 += delta * (value - s.avg)
}

func (s statsTracker) mean() float64 {
	if s.count == 0 {
		return 0
	}
	return s.avg
}

func (s statsTracker) variance() float64 {
	if s.count == 0 {
		return 0
	}
	variance := s.m2 / float64(s.count)
	if variance < 0 && variance > -1e-9 {
		return 0
	}
	return variance
}

func (s statsTracker) stdDev() float64 {
	variance := s.variance()
	if variance <= 0 {
		return 0
	}
	return math.Sqrt(variance)
}

func (s statsTracker) minValue() float64 {
	if s.count == 0 {
		return 0
	}
	return s.min
}

func (s statsTracker) maxValue() float64 {
	if s.count == 0 {
		return 0
	}
	return s.max
}

func ratio(numerator int, denominator int) float64 {
	if denominator == 0 {
		if numerator == 0 {
			return 0
		}
		return float64(numerator)
	}
	return float64(numerator) / float64(denominator)
}

func rate(total float64, durationMillis float64) float64 {
	if durationMillis <= 0 {
		return 0
	}
	return total / (durationMillis / 1000)
}

func sanitizeFeatureMap(features map[string]float64) {
	for key, value := range features {
		features[key] = sanitizeFloat(value)
	}
}

func sanitizeFloat(value float64) float64 {
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return 0
	}
	if value == 0 {
		return 0
	}
	return value
}

func protocolCode(protocol string) float64 {
	switch protocol {
	case "TCP":
		return 6
	case "UDP":
		return 17
	default:
		return 0
	}
}

func tcpFlags(tcp *layers.TCP) int {
	flags := 0
	if tcp.FIN {
		flags |= 1 << 0
	}
	if tcp.SYN {
		flags |= 1 << 1
	}
	if tcp.RST {
		flags |= 1 << 2
	}
	if tcp.PSH {
		flags |= 1 << 3
	}
	if tcp.ACK {
		flags |= 1 << 4
	}
	if tcp.URG {
		flags |= 1 << 5
	}
	if tcp.ECE {
		flags |= 1 << 6
	}
	if tcp.CWR {
		flags |= 1 << 7
	}
	return flags
}
