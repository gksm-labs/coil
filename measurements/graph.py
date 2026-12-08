#!/usr/bin/env python3
"""Nacita log subor, vytiahne napatie (v) a vykon (w) z riadkov 'DATA:' a nakresli graf."""

import re
import sys
from datetime import datetime

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

# Cesta k logu: prvy argument z prikazoveho riadka, inak predvolena
LOG_FILE = sys.argv[1] if len(sys.argv) > 1 else "logs/meranie_2026-11-15_11-43-59.log"

# Riadok typu: 2026-11-15T11:44:42.705960 DATA: bid:4352,seq:0,...,w:13.62,...,v:27.60,...
LINE_RE = re.compile(r"^(\S+)\s+DATA:\s+(.*?)(?:\s+\|\s+RSSI:\s*(-?\d+))?\s*$")


def parse_log(path):
    times, volts, watts = [], [], []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = LINE_RE.match(line.strip())
            if not m:
                continue  # preskoc riadky bez DATA: (None, bytearray(...))
            ts_str, payload = m.group(1), m.group(2)

            # rozparsuj pary kluc:hodnota (posledny vyskyt kluca vyhra)
            fields = {}
            for part in payload.split(","):
                if ":" in part:
                    k, val = part.split(":", 1)
                    fields[k.strip()] = val.strip()

            try:
                v = float(fields["v"])
                w = float(fields["w"])
                t = datetime.fromisoformat(ts_str)
            except (KeyError, ValueError):
                continue  # chybajuce alebo nevalidne data

            times.append(t)
            volts.append(v)
            watts.append(w)
    return times, volts, watts


def main():
    times, volts, watts = parse_log(LOG_FILE)
    if not times:
        print(f"V subore '{LOG_FILE}' som nenasiel ziadne DATA riadky s v a w.")
        sys.exit(1)

    print(f"Nacitanych {len(times)} meraní z '{LOG_FILE}'.")

    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(11, 7))

    ax1.plot(times, volts, color="tab:blue", marker="o", markersize=3)
    ax1.set_ylabel("Napätie [V]")
    ax1.set_title("Meranie – napätie a výkon")
    ax1.grid(True, alpha=0.3)

    ax2.plot(times, watts, color="tab:red", marker="o", markersize=3)
    ax2.set_ylabel("Výkon [W]")
    ax2.set_xlabel("Čas")
    ax2.grid(True, alpha=0.3)

    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    fig.autofmt_xdate()
    plt.tight_layout()

    out = "graf_meranie.png"
    plt.savefig(out, dpi=150)
    print(f"Graf uložený do '{out}'.")
    plt.show()


if __name__ == "__main__":
    main()
