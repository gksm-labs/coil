import binascii

import config

seen_sessions = {}


def compute_mac(payload_str, secret):
    data = (secret + payload_str + secret).encode("utf-8")
    crc = binascii.crc32(data) & 0xFFFFFFFF
    return f"{crc:08x}"


def process_and_send(requests_session, data_str, rssi):
    if not requests_session:
        return

    if ",m:" not in data_str:
        if config.DEBUG:
            print("missing MAC signature in message")
        return

    payload_str, mac_str = data_str.rsplit(",m:", 1)
    mac_str = mac_str.strip("\x00\r\n ")

    expected_mac = compute_mac(payload_str, config.LORA_SECRET)
    if expected_mac != mac_str:
        if config.DEBUG:
            print(f"MAC mismatch: expected {expected_mac}, got {mac_str}")
        return

    parts = payload_str.split(",")
    fields_line_protocol = []
    payload_json = {}

    boot_id = None
    seq = None

    for part in parts:
        if ":" in part:
            k, v = part.split(":", 1)

            if k == "bid":
                try:
                    boot_id = int(v)
                except ValueError:
                    pass
            elif k == "seq":
                try:
                    seq = int(v)
                except ValueError:
                    pass
            else:
                fields_line_protocol.append(f"{k}={v}")
                try:
                    payload_json[k] = float(v)
                except ValueError:
                    payload_json[k] = v

    if boot_id is None or seq is None:
        if config.DEBUG:
            print("missing boot_id or seq in message")
        return

    if boot_id in seen_sessions:
        if seq <= seen_sessions[boot_id]:
            if config.DEBUG:
                print(
                    f"replay: boot={boot_id}, seq={seq} <= max_seen={seen_sessions[boot_id]}"
                )
            return

    seen_sessions[boot_id] = seq

    if len(seen_sessions) > 10:
        oldest_key = next(iter(seen_sessions))
        del seen_sessions[oldest_key]

    if not fields_line_protocol:
        return

    fields_line_protocol.append(f"rssi={rssi}")
    payload_json["rssi"] = rssi

    field_str = ",".join(fields_line_protocol)
    line_protocol = f"{config.INFLUX_MEASUREMENT} {field_str}"

    influx_url = f"{config.INFLUX_URL}/api/v2/write?org={config.INFLUX_ORG}&bucket={config.INFLUX_BUCKET}&precision=s"
    influx_headers = {
        "Authorization": f"Token {config.INFLUX_TOKEN}",
        "Content-Type": "text/plain; charset=utf-8",
    }

    try:
        resp_influx = requests_session.post(
            influx_url, headers=influx_headers, data=line_protocol
        )
        if config.DEBUG:
            print(f"influx: {resp_influx.status_code}")
        resp_influx.close()
    except Exception as e:
        if config.DEBUG:
            print(f"influx: {e}")

    gw_headers = {
        "Authorization": f"Bearer {config.GATEWAY_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        resp_gw = requests_session.post(
            config.GATEWAY_URL, headers=gw_headers, json=payload_json
        )
        if config.DEBUG:
            print(f"gateway: {resp_gw.status_code}")
        resp_gw.close()
    except Exception as e:
        if config.DEBUG:
            print(f"gateway: {e}")
