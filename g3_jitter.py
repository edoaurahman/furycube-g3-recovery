#!/usr/bin/env python3
"""Measure mouse report timing on a hidraw node. Move the mouse in circles while it runs.
usage: g3_jitter.py [/dev/hidraw1] [seconds]"""
import os, select, sys, time


def stats(ts):
    gaps = sorted((b - a) * 1000 for a, b in zip(ts, ts[1:]))
    if not gaps:
        return None
    pct = lambda p: gaps[min(len(gaps) - 1, int(p * len(gaps)))]
    return {"n": len(ts), "hz": (len(ts) - 1) / (ts[-1] - ts[0]), "median": pct(0.5),
            "p99": pct(0.99), "max": gaps[-1], "stalls": sum(g > 20 for g in gaps)}


s = stats([0, 0.001, 0.002, 0.030])
assert round(s["hz"]) == 100 and s["stalls"] == 1


def main():
    node = sys.argv[1] if len(sys.argv) > 1 else "/dev/hidraw1"
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 10
    fd = os.open(node, os.O_RDONLY)
    print(f"gerakkan mouse memutar terus selama {secs:.0f} detik...")
    ts, end = [], time.monotonic() + secs
    while time.monotonic() < end:
        if select.select([fd], [], [], 0.2)[0]:
            os.read(fd, 64)
            ts.append(time.monotonic())
    s = stats(ts)
    if not s:
        sys.exit("tidak ada laporan, mouse tidak digerakkan?")
    print("laporan {n}  rate {hz:.0f} Hz  jeda median {median:.2f} ms  p99 {p99:.2f} ms  "
          "max {max:.1f} ms  macet(>20ms) {stalls}x".format(**s))


if __name__ == "__main__":
    main()
