#!/usr/bin/env python3
from __future__ import annotations

import argparse
import errno
import json
import socket
import struct
import time
from datetime import datetime, timezone

IPPROTO_MPTCP = getattr(socket, "IPPROTO_MPTCP", 262)
TCP_IS_MPTCP = 43
SO_PROTOCOL = getattr(socket, "SO_PROTOCOL", 38)
BUFFER_SIZE = 64 * 1024


def verify_mptcp_socket(sock: socket.socket) -> str:
    protocol = sock.getsockopt(socket.SOL_SOCKET, SO_PROTOCOL)
    if protocol != IPPROTO_MPTCP:
        raise RuntimeError(f"Socket protocol is {protocol}; expected MPTCP ({IPPROTO_MPTCP}).")
    try:
        active = sock.getsockopt(socket.IPPROTO_TCP, TCP_IS_MPTCP)
    except OSError as error:
        if error.errno not in (errno.EOPNOTSUPP, errno.ENOPROTOOPT):
            raise
        return "SO_PROTOCOL"
    if active != 1:
        raise RuntimeError("TCP_IS_MPTCP reports that the socket is not using MPTCP.")
    return "TCP_IS_MPTCP"


def serve(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM, IPPROTO_MPTCP) as listener:
        listener.settimeout(240)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(1)
        connection, address = listener.accept()
        with connection:
            verification_method = verify_mptcp_socket(connection)
            started = time.monotonic()
            received = 0
            while chunk := connection.recv(BUFFER_SIZE):
                received += len(chunk)
            elapsed = time.monotonic() - started
            connection.sendall(struct.pack("!Q", received))
            print(
                json.dumps(
                    {
                        "role": "server",
                        "peer": f"{address[0]}:{address[1]}",
                        "socket_protocol": IPPROTO_MPTCP,
                        "verification_method": verification_method,
                        "bytes_received": received,
                        "elapsed_seconds": elapsed,
                    },
                    sort_keys=True,
                ),
                flush=True,
            )


def transfer(host: str, port: int, byte_count: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM, IPPROTO_MPTCP) as connection:
        connection.settimeout(180)
        connection.connect((host, port))
        verification_method = verify_mptcp_socket(connection)
        payload = bytes(BUFFER_SIZE)
        remaining = byte_count
        started = time.monotonic()
        while remaining:
            amount = min(remaining, BUFFER_SIZE)
            connection.sendall(payload[:amount])
            remaining -= amount
        connection.shutdown(socket.SHUT_WR)
        acknowledgment = bytearray()
        while len(acknowledgment) < 8:
            chunk = connection.recv(8 - len(acknowledgment))
            if not chunk:
                raise RuntimeError("Server closed before acknowledging the byte count.")
            acknowledgment.extend(chunk)
        elapsed = time.monotonic() - started
        received = struct.unpack("!Q", acknowledgment)[0]
        if received != byte_count:
            raise RuntimeError(f"Server received {received} bytes; expected {byte_count}.")
        print(
            json.dumps(
                {
                    "role": "client",
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "socket_protocol": IPPROTO_MPTCP,
                    "verification_method": verification_method,
                    "bytes_sent": byte_count,
                    "server_bytes_received": received,
                    "elapsed_seconds": elapsed,
                    "goodput_mbps": byte_count * 8 / elapsed / 1_000_000,
                },
                sort_keys=True,
            ),
            flush=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a verified MPTCP socket transfer.")
    subparsers = parser.add_subparsers(dest="role", required=True)

    server_parser = subparsers.add_parser("server")
    server_parser.add_argument("--host", default="0.0.0.0")
    server_parser.add_argument("--port", type=int, default=5201)

    client_parser = subparsers.add_parser("client")
    client_parser.add_argument("--host", required=True)
    client_parser.add_argument("--port", type=int, default=5201)
    client_parser.add_argument("--bytes", type=int, required=True)

    args = parser.parse_args()
    if args.role == "server":
        serve(args.host, args.port)
    else:
        if args.bytes <= 0:
            parser.error("--bytes must be positive")
        transfer(args.host, args.port, args.bytes)


if __name__ == "__main__":
    main()
