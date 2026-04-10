package capture

import (
	"context"
	"errors"
	"fmt"
	"log"
	"time"

	"github.com/google/gopacket"
	"github.com/google/gopacket/layers"
	"github.com/google/gopacket/pcap"

	"github.com/GreatstarWorker/GuardFlow/internal/model"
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
	device    string
	publisher Publisher
	control   *Controller
	capture   PacketCapture
}

func NewCollector(device string, publisher Publisher, control *Controller, capture PacketCapture) *Collector {
	if capture == nil {
		capture = NewPcapCapture()
	}
	return &Collector{device: device, publisher: publisher, control: control, capture: capture}
}

type pcapCapture struct{}

type pcapHandle struct {
	handle *pcap.Handle
	source *gopacket.PacketSource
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

	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case packet, ok := <-handle.Packets():
			if !ok {
				return errors.New("packet source closed")
			}
			if c.control != nil && c.control.IsPaused() {
				continue
			}
			raw, flow := buildRecords(packet)
			if raw != nil {
				if err := c.publisher.PublishRaw(*raw); err != nil {
					return fmt.Errorf("publish raw packet: %w", err)
				}
			}
			if flow != nil {
				if err := c.publisher.PublishParsed(*flow); err != nil {
					return fmt.Errorf("publish parsed flow: %w", err)
				}
			}
		}
	}
}

func buildRecords(packet gopacket.Packet) (*model.RawPacket, *model.FlowRecord) {
	var ip *layers.IPv4
	if v4Layer := packet.Layer(layers.LayerTypeIPv4); v4Layer != nil {
		ip, _ = v4Layer.(*layers.IPv4)
	} else if v6Layer := packet.Layer(layers.LayerTypeIPv6); v6Layer != nil {
		// Convert IPv6 to IPv4-like representation for downstream compatibility
		v6, _ := v6Layer.(*layers.IPv6)
		srcIP := v6.SrcIP.String()
		dstIP := v6.DstIP.String()
		// Map IPv6 extension headers (TCP/UDP over IPv6)
		protocol := "UNKNOWN"
		size := len(packet.Data())
		srcPort := float64(0)
		dstPort := float64(0)
		windowSize := float64(0)
		flagValue := float64(0)
		if tcpLayer := packet.Layer(layers.LayerTypeTCP); tcpLayer != nil {
			protocol = "TCP"
			tcp, _ := tcpLayer.(*layers.TCP)
			srcPort = float64(tcp.SrcPort)
			dstPort = float64(tcp.DstPort)
			windowSize = float64(tcp.Window)
			flagValue = float64(tcpFlags(tcp))
		} else if udpLayer := packet.Layer(layers.LayerTypeUDP); udpLayer != nil {
			protocol = "UDP"
			udp, _ := udpLayer.(*layers.UDP)
			srcPort = float64(udp.SrcPort)
			dstPort = float64(udp.DstPort)
		}
		payloadLen := 0
		if appLayer := packet.ApplicationLayer(); appLayer != nil {
			payloadLen = len(appLayer.Payload())
		}
		features := map[string]float64{
			"packet_size": float64(size),
			"protocol":    protocolCode(protocol),
			"ttl":         float64(v6.HopLimit),
			"payload_len": float64(payloadLen),
			"src_port":    srcPort,
			"dst_port":    dstPort,
			"window_size": windowSize,
			"flags":       flagValue,
		}
		flowFeatures := make(map[string]float64, len(features))
		for key, value := range features {
			flowFeatures[key] = value
		}
		ts := time.Now().UTC()
		raw := &model.RawPacket{
			Timestamp: ts,
			SrcIP:     srcIP,
			DstIP:     dstIP,
			Protocol:  protocol,
			Size:      size,
			Features:  features,
		}
		flow := &model.FlowRecord{
			Timestamp: ts,
			SrcIP:     srcIP,
			DstIP:     dstIP,
			Protocol:  protocol,
			Size:      size,
			Features:  flowFeatures,
		}
		return raw, flow
	}
	ip, _ = packet.Layer(layers.LayerTypeIPv4).(*layers.IPv4)

	protocol := "UNKNOWN"
	size := len(packet.Data())
	srcPort := float64(0)
	dstPort := float64(0)
	windowSize := float64(0)
	flagValue := float64(0)
	if tcpLayer := packet.Layer(layers.LayerTypeTCP); tcpLayer != nil {
		protocol = "TCP"
		tcp, _ := tcpLayer.(*layers.TCP)
		srcPort = float64(tcp.SrcPort)
		dstPort = float64(tcp.DstPort)
		windowSize = float64(tcp.Window)
		flagValue = float64(tcpFlags(tcp))
	} else if udpLayer := packet.Layer(layers.LayerTypeUDP); udpLayer != nil {
		protocol = "UDP"
		udp, _ := udpLayer.(*layers.UDP)
		srcPort = float64(udp.SrcPort)
		dstPort = float64(udp.DstPort)
	}

	payloadLen := 0
	if appLayer := packet.ApplicationLayer(); appLayer != nil {
		payloadLen = len(appLayer.Payload())
	}

	features := map[string]float64{
		"packet_size": float64(size),
		"protocol":    protocolCode(protocol),
		"ttl":         float64(ip.TTL),
		"payload_len": float64(payloadLen),
		"src_port":    srcPort,
		"dst_port":    dstPort,
		"window_size": windowSize,
		"flags":       flagValue,
	}
	flowFeatures := make(map[string]float64, len(features))
	for key, value := range features {
		flowFeatures[key] = value
	}
	srcIP := ip.SrcIP.String()
	dstIP := ip.DstIP.String()
	ts := time.Now().UTC()

	raw := &model.RawPacket{
		Timestamp: ts,
		SrcIP:     srcIP,
		DstIP:     dstIP,
		Protocol:  protocol,
		Size:      size,
		Features:  features,
	}

	flow := &model.FlowRecord{
		Timestamp: ts,
		SrcIP:     srcIP,
		DstIP:     dstIP,
		Protocol:  protocol,
		Size:      size,
		Features:  flowFeatures,
	}

	return raw, flow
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
