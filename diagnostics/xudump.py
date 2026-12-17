#!/usr/bin/env python3
import ctypes
import fcntl
import glob
import os

UVC_GET_CUR = 0x81
UVC_GET_LEN = 0x85
UVC_GET_INFO = 0x86
UVC_GET_DEF = 0x87

UNITS = (4, 7, 8, 10, 11, 13, 14)
MAX_SELECTOR = 32


class XuQuery(ctypes.Structure):
    _fields_ = [
        ("unit", ctypes.c_uint8),
        ("selector", ctypes.c_uint8),
        ("query", ctypes.c_uint8),
        ("size", ctypes.c_uint16),
        ("data", ctypes.POINTER(ctypes.c_uint8)),
    ]


UVCIOC_CTRL_QUERY = (3 << 30) | (ctypes.sizeof(XuQuery) << 16) | (ord("u") << 8) | 0x21


def query(fd, unit, selector, code, size):
    buf = (ctypes.c_uint8 * size)()
    q = XuQuery(unit, selector, code, size, buf)
    fcntl.ioctl(fd, UVCIOC_CTRL_QUERY, q)
    return bytes(buf)


def dump(dev):
    fd = os.open(dev, os.O_RDWR)
    print(f"== {dev}")
    for unit in UNITS:
        for sel in range(1, MAX_SELECTOR + 1):
            try:
                length = int.from_bytes(query(fd, unit, sel, UVC_GET_LEN, 2), "little")
                info = query(fd, unit, sel, UVC_GET_INFO, 1)[0]
            except OSError:
                continue
            line = f"unit {unit:2} sel {sel:2} len {length:3} info {info:#04x}"
            for name, code in (("cur", UVC_GET_CUR), ("def", UVC_GET_DEF)):
                try:
                    line += f"\n    {name}: {query(fd, unit, sel, code, length).hex(' ')}"
                except OSError as e:
                    line += f"\n    {name}: {e.strerror}"
            print(line)
    os.close(fd)


def main():
    for path in sorted(glob.glob("/sys/class/video4linux/video*")):
        if os.path.realpath(f"{path}/device").endswith(("1.0", "1.2")):
            name = os.path.basename(path)
            if os.path.exists(f"{path}/index") and open(f"{path}/index").read().strip() == "0":
                dump(f"/dev/{name}")


if __name__ == "__main__":
    main()
