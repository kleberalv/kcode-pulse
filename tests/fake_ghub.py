"""Um "G HUB de mentira" (servidor WebSocket mínimo, só biblioteca padrão) para testes."""

from __future__ import annotations

import base64
import hashlib
import json
import socket
import struct
import threading

_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

DEVICES = {
    "deviceInfos": [
        {
            "id": "dev1",
            "extendedDisplayName": "G915 X",
            "deviceType": "keyboard",
            "capabilities": {"hasBatteryStatus": True},
        },
        {
            "id": "dev2",
            "extendedDisplayName": "G502 X PLUS",
            "deviceType": "mouse",
            "capabilities": {"hasBatteryStatus": True},
        },
        {
            "id": "dev3",
            "extendedDisplayName": "G522",
            "deviceType": "headset",
            "capabilities": {"hasBatteryStatus": True},
        },
    ]
}
BATTERY = {"dev1": (81, False), "dev2": (49, False), "dev3": (60, True)}


def _recv_frame(conn: socket.socket) -> str | None:
    head = conn.recv(2)
    if len(head) < 2:
        return None
    opcode = head[0] & 0x0F
    length = head[1] & 0x7F
    if length == 126:
        length = struct.unpack(">H", conn.recv(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", conn.recv(8))[0]
    mask = conn.recv(4) if head[1] & 0x80 else b"\0\0\0\0"
    data = b""
    while len(data) < length:
        chunk = conn.recv(length - len(data))
        if not chunk:
            return None
        data += chunk
    data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    if opcode == 8:
        return None
    if opcode != 1:
        return ""
    return data.decode()


def _send_frame(conn: socket.socket, text: str) -> None:
    data = text.encode()
    header = bytes([0x81])
    if len(data) < 126:
        header += bytes([len(data)])
    elif len(data) < 65536:
        header += bytes([126]) + struct.pack(">H", len(data))
    else:
        header += bytes([127]) + struct.pack(">Q", len(data))
    conn.sendall(header + data)


class FakeGHub:
    def __init__(self) -> None:
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.received: list[dict] = []
        self.headers = ""
        self.conn: socket.socket | None = None
        threading.Thread(target=self._serve, daemon=True).start()

    @property
    def url(self) -> str:
        return f"ws://127.0.0.1:{self.port}"

    def push_battery(self, device_id: str, pct: int, charging: bool = False) -> None:
        msg = {
            "path": "/battery/state/changed",
            "verb": "BROADCAST",
            "payload": {"deviceId": device_id, "percentage": pct, "charging": charging},
        }
        _send_frame(self.conn, json.dumps(msg))

    def close(self) -> None:
        try:
            if self.conn:
                self.conn.close()
        finally:
            self.sock.close()

    def _serve(self) -> None:
        try:
            conn, _ = self.sock.accept()
        except OSError:
            return
        self.conn = conn
        request = b""
        while b"\r\n\r\n" not in request:
            request += conn.recv(1024)
        self.headers = request.decode(errors="replace")
        key = next(
            line.split(":", 1)[1].strip()
            for line in self.headers.split("\r\n")
            if line.lower().startswith("sec-websocket-key")
        )
        origins = [line for line in self.headers.split("\r\n") if line.lower().startswith("origin:")]
        if [o.split(":", 1)[1].strip() for o in origins] != ["file://"]:
            # o G HUB de verdade recusa qualquer outro Origin (inclusive dois cabeçalhos Origin)
            conn.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            conn.close()
            return
        accept = base64.b64encode(hashlib.sha1((key + _GUID).encode()).digest()).decode()
        conn.sendall(
            (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\nSec-WebSocket-Protocol: json\r\n\r\n"
            ).encode()
        )
        while True:
            try:
                text = _recv_frame(conn)
            except OSError:
                return
            if text is None:
                return
            if not text:
                continue
            msg = json.loads(text)
            self.received.append(msg)
            path = msg.get("path", "")
            if msg.get("verb") == "GET" and path == "/devices/list":
                _send_frame(
                    conn,
                    json.dumps(
                        {"msgId": "", "verb": "GET", "path": path, "result": {"code": "SUCCESS"}, "payload": DEVICES}
                    ),
                )
            elif msg.get("verb") == "GET" and path.startswith("/battery/"):
                device_id = path.split("/")[2]
                pct, chg = BATTERY[device_id]
                _send_frame(
                    conn,
                    json.dumps(
                        {
                            "msgId": "",
                            "verb": "GET",
                            "path": path,
                            "payload": {"deviceId": device_id, "percentage": pct, "charging": chg},
                        }
                    ),
                )
