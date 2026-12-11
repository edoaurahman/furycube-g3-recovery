#!/usr/bin/env python3
"""Kick a Furycube G3 (Beken BK3633) out of its USB HID bootloader (a745:0033).

Read-only: sends link-check and CRC commands only. Never erases or writes flash.
usage: sudo python3 g3_recover.py [/dev/hidrawN]   (auto-detects a745:0033 if omitted)
"""
import glob, os, select, sys

HDR = bytes([0x01, 0xE0, 0xFC])
LINK_OK = bytes.fromhex("040e0501e0fc0100")


def cmd(op, payload=b""):
    return HDR + bytes([1 + len(payload), op]) + payload


assert cmd(0x00) == bytes.fromhex("01e0fc0100")
assert cmd(0x10, bytes(8)) == bytes.fromhex("01e0fc0910") + bytes(8)


def find_node():
    for d in glob.glob("/sys/class/hidraw/hidraw*"):
        with open(f"{d}/device/uevent") as f:
            if "0000A745:00000033" in f.read():
                return "/dev/" + os.path.basename(d)
    sys.exit("a745:0033 tidak ditemukan (mouse sudah normal, atau kabel belum dicolok)")


def tx(fd, pkt, timeout=2.0):
    os.write(fd, b"\x00" + pkt.ljust(64, b"\x00"))  # report id 0 + 64-byte frame
    r, _, _ = select.select([fd], [], [], timeout)
    return os.read(fd, 64) if r else b""


def main():
    node = sys.argv[1] if len(sys.argv) > 1 else find_node()
    fd = os.open(node, os.O_RDWR)
    r = tx(fd, cmd(0x00))
    print("link:", r[:8].hex(" "))
    if r[:8] != LINK_OK:
        sys.exit("bootloader tidak menjawab handshake, berhenti")
    # CRC over 0x0..0xfff: read-only; on the G3 this made the ROM jump back to firmware.
    try:
        r = tx(fd, cmd(0x10, (0).to_bytes(4, "little") + (0xFFF).to_bytes(4, "little")), 5)
        print("crc :", r[:12].hex(" "))
        tx(fd, cmd(0x00), 2)  # second read; device usually drops off USB here
    except OSError:
        pass  # EIO = device re-enumerated, expected
    print("selesai. cek: lsusb | grep -iE '1d57|a745'  (harus 1d57:2266)")


if __name__ == "__main__":
    main()
