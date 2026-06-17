import struct

import config
import ubinascii
from adafruit_mcp2515.canio import Message


def parse_packet(packet):
    ident = chr(packet[1])
    b1 = packet[2]
    b2 = packet[3]

    if b1 <= 127:
        value = b1 + (b2 / 100.0)
    else:
        value = ((b1 - 128) * 100) + b2

    return ident, value


def send_to_can(mcp, ident, value):
    try:
        payload = struct.pack("<Bf", ord(ident), float(value))
        mcp.send(Message(id=0x100, data=payload))
    except Exception as e:
        pass


def compute_mac(payload_str, secret):
    data = (secret + payload_str + secret).encode("utf-8")
    crc = ubinascii.crc32(data) & 0xFFFFFFFF
    return f"{crc:08x}"


def send_lora(rfm, echook_data, gps=None, boot_id=0, seq=0):
    parts = [f"bid:{boot_id}", f"seq:{seq}"]

    for k, v in echook_data.items():
        parts.append(f"{k}:{v:.2f}")

    if gps is not None and gps.has_fix:
        if gps.latitude is not None:
            parts.append(f"lat:{gps.latitude:.5f}")
        if gps.longitude is not None:
            parts.append(f"lon:{gps.longitude:.5f}")
        if gps.speed_knots is not None:
            parts.append(f"spd:{gps.speed_knots:.5f}")
        if gps.satellites is not None:
            parts.append(f"sat:{gps.satellites}")

    if len(parts) <= 2:
        return

    payload_str = ",".join(parts)

    mac_hex = compute_mac(payload_str, config.LORA_SECRET)
    final_payload = f"{payload_str},m:{mac_hex}".encode("utf-8")

    try:
        rfm.send(final_payload)
    except Exception as e:
        if config.DEBUG:
            print(f"lora tx error: {e}")
