#!/usr/bin/env python3
import fcntl
import glob
import os
import struct
import sys


def find_hidraw():
    for path in glob.glob("/sys/bus/hid/devices/0003:04F2:B83C.*/hidraw/hidraw*"):
        return "/dev/" + os.path.basename(path)
    sys.exit("camera HID sensor hub not found")


def ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("H") << 8) | nr


def get_feature(fd, rid, size=256):
    buf = bytearray(size)
    buf[0] = rid
    n = fcntl.ioctl(fd, ioc(3, 0x07, size), buf, True)
    return bytes(buf[:n])


def get_input(fd, rid, size=256):
    buf = bytearray(size)
    buf[0] = rid
    n = fcntl.ioctl(fd, ioc(3, 0x0A, size), buf, True)
    return bytes(buf[:n])


def decode_als_feature(b):
    conn, rep, pwr, state = b[1:5]
    interval, = struct.unpack_from("<I", b, 5)
    sens, mx, mn = struct.unpack_from("<HHH", b, 9)
    curve = struct.unpack_from("<24h", b, 15)
    name = b[63:89].decode("utf-16le", "replace").rstrip("\0")
    print(f"  connection={conn} reporting_state={rep} power_state={pwr} sensor_state={state}")
    print(f"  report_interval={interval}ms sensitivity={sens} max={mx} min={mn}")
    print(f"  response_curve={curve}")
    print(f"  friendly_name={name!r}")


def main():
    dev = sys.argv[1] if len(sys.argv) > 1 else find_hidraw()
    print(f"device: {dev}")
    fd = os.open(dev, os.O_RDWR)
    for rid in (1, 3, 0x11, 0x13):
        try:
            data = get_feature(fd, rid)
            print(f"feature {rid:#04x} ({len(data)}B): {data.hex(' ')}")
            if rid == 3:
                decode_als_feature(data)
        except OSError as e:
            print(f"feature {rid:#04x}: {e}")
    for rid in (2, 4, 0x12):
        try:
            data = get_input(fd, rid)
            print(f"input   {rid:#04x} ({len(data)}B): {data.hex(' ')}")
        except OSError as e:
            print(f"input   {rid:#04x}: {e}")
    os.close(fd)


if __name__ == "__main__":
    main()
