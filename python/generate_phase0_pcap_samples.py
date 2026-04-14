from __future__ import annotations

import argparse
import struct
from pathlib import Path


PCAP_GLOBAL_HEADER = struct.pack(
    "<IHHIIII",
    0xA1B2C3D4,
    2,
    4,
    0,
    0,
    65535,
    1,
)


def checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total = 0
    for index in range(0, len(data), 2):
        total += (data[index] << 8) + data[index + 1]
        total = (total & 0xFFFF) + (total >> 16)
    return (~total) & 0xFFFF


def mac_bytes(value: str) -> bytes:
    return bytes(int(part, 16) for part in value.split(":"))


def ip_bytes(value: str) -> bytes:
    return bytes(int(part) for part in value.split("."))


def ethernet_frame(src_mac: str, dst_mac: str, payload: bytes, ether_type: int = 0x0800) -> bytes:
    return mac_bytes(dst_mac) + mac_bytes(src_mac) + struct.pack("!H", ether_type) + payload


def ipv4_packet(src_ip: str, dst_ip: str, protocol: int, payload: bytes, identification: int, ttl: int = 64) -> bytes:
    version_ihl = 0x45
    total_length = 20 + len(payload)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        version_ihl,
        0,
        total_length,
        identification,
        0,
        ttl,
        protocol,
        0,
        ip_bytes(src_ip),
        ip_bytes(dst_ip),
    )
    header_checksum = checksum(header)
    return struct.pack(
        "!BBHHHBBH4s4s",
        version_ihl,
        0,
        total_length,
        identification,
        0,
        ttl,
        protocol,
        header_checksum,
        ip_bytes(src_ip),
        ip_bytes(dst_ip),
    ) + payload


def tcp_segment(
    src_ip: str,
    dst_ip: str,
    src_port: int,
    dst_port: int,
    seq: int,
    ack: int,
    flags: int,
    payload: bytes = b"",
    window: int = 64240,
) -> bytes:
    offset_reserved = 5 << 4
    header = struct.pack(
        "!HHLLBBHHH",
        src_port,
        dst_port,
        seq,
        ack,
        offset_reserved,
        flags,
        window,
        0,
        0,
    )
    pseudo = struct.pack(
        "!4s4sBBH",
        ip_bytes(src_ip),
        ip_bytes(dst_ip),
        0,
        6,
        len(header) + len(payload),
    )
    tcp_checksum = checksum(pseudo + header + payload)
    return struct.pack(
        "!HHLLBBHHH",
        src_port,
        dst_port,
        seq,
        ack,
        offset_reserved,
        flags,
        window,
        tcp_checksum,
        0,
    ) + payload


def write_pcap(path: Path, packets: list[tuple[int, int, bytes]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(PCAP_GLOBAL_HEADER)
        for ts_sec, ts_usec, packet in packets:
            handle.write(struct.pack("<IIII", ts_sec, ts_usec, len(packet), len(packet)))
            handle.write(packet)


def benign_packets() -> list[tuple[int, int, bytes]]:
    src_mac = "02:00:00:00:00:01"
    dst_mac = "02:00:00:00:00:02"
    client_ip = "192.168.10.10"
    server_ip = "93.184.216.34"
    client_port = 51514
    server_port = 80

    packets: list[tuple[int, int, bytes]] = []
    base_sec = 1_710_000_000
    seq_client = 1000
    seq_server = 9000

    syn = tcp_segment(client_ip, server_ip, client_port, server_port, seq_client, 0, 0x02)
    packets.append((base_sec, 0, ethernet_frame(src_mac, dst_mac, ipv4_packet(client_ip, server_ip, 6, syn, 1))))

    syn_ack = tcp_segment(server_ip, client_ip, server_port, client_port, seq_server, seq_client + 1, 0x12)
    packets.append((base_sec, 50_000, ethernet_frame(dst_mac, src_mac, ipv4_packet(server_ip, client_ip, 6, syn_ack, 2))))

    ack = tcp_segment(client_ip, server_ip, client_port, server_port, seq_client + 1, seq_server + 1, 0x10)
    packets.append((base_sec, 100_000, ethernet_frame(src_mac, dst_mac, ipv4_packet(client_ip, server_ip, 6, ack, 3))))

    http_payload = b"GET / HTTP/1.1\r\nHost: example.com\r\n\r\n"
    push_ack = tcp_segment(
        client_ip,
        server_ip,
        client_port,
        server_port,
        seq_client + 1,
        seq_server + 1,
        0x18,
        payload=http_payload,
    )
    packets.append((base_sec, 150_000, ethernet_frame(src_mac, dst_mac, ipv4_packet(client_ip, server_ip, 6, push_ack, 4))))

    response_payload = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK"
    server_push = tcp_segment(
        server_ip,
        client_ip,
        server_port,
        client_port,
        seq_server + 1,
        seq_client + 1 + len(http_payload),
        0x18,
        payload=response_payload,
    )
    packets.append((base_sec, 220_000, ethernet_frame(dst_mac, src_mac, ipv4_packet(server_ip, client_ip, 6, server_push, 5))))
    return packets


def syn_flood_packets() -> list[tuple[int, int, bytes]]:
    dst_mac = "02:00:00:00:00:AA"
    src_prefix = "02:00:00:00:01:"
    target_ip = "10.10.10.20"
    target_port = 443
    base_sec = 1_710_000_100

    packets: list[tuple[int, int, bytes]] = []
    for index in range(64):
        src_mac = f"{src_prefix}{index:02x}"
        src_ip = f"172.16.0.{(index % 250) + 1}"
        src_port = 40000 + index
        seq = 10_000 + index * 100
        syn = tcp_segment(src_ip, target_ip, src_port, target_port, seq, 0, 0x02, window=1024)
        frame = ethernet_frame(src_mac, dst_mac, ipv4_packet(src_ip, target_ip, 6, syn, 100 + index, ttl=32))
        packets.append((base_sec, index * 1_000, frame))
    return packets


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate local PCAP samples for Phase 0.4 validation")
    parser.add_argument("--output-dir", default="testdata/pcap", help="Directory for generated PCAP files")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    benign_path = output_dir / "benign_http_sample.pcap"
    attack_path = output_dir / "malicious_syn_flood_sample.pcap"

    write_pcap(benign_path, benign_packets())
    write_pcap(attack_path, syn_flood_packets())


if __name__ == "__main__":
    main()
