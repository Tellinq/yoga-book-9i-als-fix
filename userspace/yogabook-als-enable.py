#!/usr/bin/env python3
"""Enable the ambient light sensor in the Realtek/Chicony camera (04f2:b83c).

The ALS stays stuck at 120 lux until the host sends the vendor "ALS on" command
over the camera's UVC extension unit {1229a78c-47b4-4094-b0ce-db07386fb938}.
On Windows, the Lenovo Sensor Fusion Service does this via RtkAiCameraApi.dll.

Mailbox protocol (unit 4): write an 8-byte header to selector 10, then the
payload to selector 11. Header: f0 89 <cmd u16 LE> <len u16 LE> 00 00.
Writing ff 00.. to selector 10 aborts a stuck transaction.
"""
import ctypes
import fcntl
import os
import sys

UVC_SET_CUR = 0x01
XU_UNIT = 4
HEADER_SELECTOR = 10
DATA_SELECTOR = 11
CMD_SET = 0x0010
SUBCMD_ALS = 0x03
ABORT = bytes([0xFF]) + bytes(7)


class XuQuery(ctypes.Structure):
    _fields_ = [
        ("unit", ctypes.c_uint8),
        ("selector", ctypes.c_uint8),
        ("query", ctypes.c_uint8),
        ("size", ctypes.c_uint16),
        ("data", ctypes.POINTER(ctypes.c_uint8)),
    ]


UVCIOC_CTRL_QUERY = (3 << 30) | (ctypes.sizeof(XuQuery) << 16) | (ord("u") << 8) | 0x21


def set_cur(fd, selector, data):
    raw = bytearray(data)
    buf = (ctypes.c_uint8 * len(raw)).from_buffer(raw)
    fcntl.ioctl(fd, UVCIOC_CTRL_QUERY, XuQuery(XU_UNIT, selector, UVC_SET_CUR, len(raw), buf))


def send_command(fd, cmd, payload):
    header = bytes([0xF0, 0x89]) + cmd.to_bytes(2, "little") + len(payload).to_bytes(2, "little") + bytes(2)
    set_cur(fd, HEADER_SELECTOR, ABORT)
    set_cur(fd, HEADER_SELECTOR, header)
    set_cur(fd, DATA_SELECTOR, payload)


def find_video_node():
    for name in sorted(os.listdir("/sys/class/video4linux")):
        base = f"/sys/class/video4linux/{name}"
        iface = os.path.realpath(f"{base}/device")
        usb = os.path.dirname(iface)
        try:
            vid = open(f"{usb}/idVendor").read().strip()
            pid = open(f"{usb}/idProduct").read().strip()
            ifnum = open(f"{iface}/bInterfaceNumber").read().strip()
            index = open(f"{base}/index").read().strip()
        except OSError:
            continue
        if (vid, pid, ifnum, index) == ("04f2", "b83c", "00", "0"):
            return f"/dev/{name}"
    return None


def main():
    on = 0 if len(sys.argv) > 1 and sys.argv[1] == "off" else 1
    dev = find_video_node()
    if dev is None:
        sys.exit("camera not found")
    fd = os.open(dev, os.O_RDWR)
    try:
        send_command(fd, CMD_SET, bytes([SUBCMD_ALS, on]) + bytes(6))
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
