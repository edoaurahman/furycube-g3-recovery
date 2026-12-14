#!/usr/bin/env python3
"""Furycube G3 polling rate over hidraw (dongle 1d57:fa60 or cable 1d57:2266).

Only touches the reports the official web driver uses for this: 0xA0 (read
handshake) and 0x06 (polling rate). Never 0x07/0x0C (0x07 bricked one into the bootloader).
usage: g3_poll.py [--usb|--dongle]          show current rate (default: dongle first)
       g3_poll.py [--usb|--dongle] 1000     set 125|250|500|1000
"""
import fcntl, glob, os, sys, time

CODES = {125: 8, 250: 4, 500: 2, 1000: 1}  # from inputdrv.com supportedReportRate
RATE = {v: k for k, v in CODES.items()}
CFG_MAGIC = b"\x05\x0b\x09\x00\xa1\x01"  # vendor config collection, usage page 0x0B


def ioc(nr, n):
    return (3 << 30) | (n << 16) | (ord("H") << 8) | nr


def poll_report(code, profile):
    return bytes([0x06, 0x09, profile, code, ~code & 0xFF, 0, 0, 0, 0])


assert poll_report(1, 1).hex() == "06090101fe00000000"


def find(mode):
    pids = {"dongle": ["0000FA60"], "usb": ["00002266"], "auto": ["0000FA60", "00002266"]}[mode]
    hits = []
    for d in glob.glob("/sys/class/hidraw/hidraw*"):
        uev = open(f"{d}/device/uevent").read()
        for rank, pid in enumerate(pids):
            if f"00001D57:{pid}" in uev and CFG_MAGIC in open(f"{d}/device/report_descriptor", "rb").read():
                hits.append((rank, "/dev/" + os.path.basename(d)))
    if not hits:
        sys.exit(f"G3 ({mode}) tidak ditemukan")
    return sorted(hits)[0][1]


class G3:
    def __init__(self, node):
        self.fd = os.open(node, os.O_RDWR)

    def set(self, buf):
        for _ in range(6):  # Beken stalls (EPIPE) now and then; vendor retries too
            try:
                return fcntl.ioctl(self.fd, ioc(0x06, len(buf)), bytearray(buf))
            except OSError:
                time.sleep(0.15)
        raise OSError("feature write gagal")

    def get(self, rid, n):
        b = bytearray(n)
        b[0] = rid
        fcntl.ioctl(self.fd, ioc(0x07, n), b, True)
        return bytes(b)

    def read(self, rid, n, profile=1):
        self.set(bytes([0xA0, rid, n & 0xFF, n >> 8, profile, 0, 0, 0]))
        for _ in range(8):
            time.sleep(0.16)
            try:
                if self.get(0xA0, 8)[1] == 1:
                    time.sleep(0.12)
                    return self.get(rid, n)
            except OSError:
                pass
        sys.exit("mouse tidak menjawab (bangunkan mouse / cek switch 2.4G)")


def decode(d):
    # web driver reads d[3]; cable firmware was seen answering without the profile byte.
    for i in (3, 2):
        if d[i] in RATE and d[i + 1] == ~d[i] & 0xFF:
            return RATE[d[i]]
    return "?(" + d.hex(" ") + ")"


assert decode(bytes.fromhex("06090101fe000000")) == 1000
assert decode(bytes.fromhex("060904fb00000000")) == 250


def main():
    args = sys.argv[1:]
    mode = "auto"
    for m in ("usb", "dongle"):
        if f"--{m}" in args:
            mode = m
            args.remove(f"--{m}")
    node = find(mode)
    g = G3(node)
    profile = 1  # ponytail: G3 has one onboard profile; web driver defaults to 1 too
    cur = decode(g.read(0x06, 9, profile))
    if not args:
        print(f"{node} ({mode}) profil {profile}: {cur} Hz")
        return
    want = int(args[0])
    if want not in CODES:
        sys.exit("pilih 125 / 250 / 500 / 1000")
    g.set(poll_report(CODES[want], profile))
    time.sleep(0.4)  # readback is stale if read immediately
    now = decode(g.read(0x06, 9, profile))
    print(f"{node} profil {profile}: {cur} -> {now} Hz")
    if now != want:
        sys.exit("tidak tersimpan")


if __name__ == "__main__":
    main()
