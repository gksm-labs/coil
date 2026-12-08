#!/usr/bin/env python3
#
"""Convert DATA lines from the supplied log to CSV."""

import csv
import re
import sys
from pathlib import Path

COLUMNS = [
    "timestamp",
    "seq",
    "speed_mps",
    "current_A",
    "battery_voltage_V",
    "lower_battery_voltage_V",
    "throttle_output_pct",
    "temp1_C",
    "temp2_C",
    "internal_temp_C",
    "adc_ref_voltage_V",
    "latitude",
    "longitude",
    "gps_speed_mps",
    "gps_satellites",
    "rssi_dBm",
]

FIELD_MAP = {
    "seq": "seq",
    "s": "speed_mps",
    "i": "current_A",
    "v": "battery_voltage_V",
    "w": "lower_battery_voltage_V",
    "d": "throttle_output_pct",
    "a": "temp1_C",
    "b": "temp2_C",
    "c": "internal_temp_C",
    "V": "adc_ref_voltage_V",
    "lat": "latitude",
    "lon": "longitude",
    "spd": "gps_speed_mps",
    "sat": "gps_satellites",
}

LINE_RE = re.compile(r"^(\S+) DATA: (.*) \| RSSI: (-?\d+)\s*$")


def convert(input_path: Path, output_path: Path) -> int:
    rows = []
    with input_path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            match = LINE_RE.match(line.rstrip("\r\n"))
            if not match:
                continue

            timestamp, payload, rssi = match.groups()
            row = dict.fromkeys(COLUMNS, "")
            row["timestamp"] = timestamp
            row["rssi_dBm"] = rssi

            for token in payload.split(","):
                key, value = token.split(":", 1)
                if key in FIELD_MAP:
                    row[FIELD_MAP[key]] = value
                elif key not in {"bid", "m", "r", "t", "T"}:
                    raise ValueError(
                        f"Unknown field {key!r} on line {line_number}: {token!r}"
                    )
            rows.append(row)

    with output_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main() -> None:
    input_path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path("meranie_2026-11-15_11-43-59.log")
    )
    output_path = (
        Path(sys.argv[2]) if len(sys.argv) > 2 else input_path.with_suffix(".csv")
    )
    count = convert(input_path, output_path)
    print(f"Wrote {count} records to {output_path}")


if __name__ == "__main__":
    main()
