On the Lenovo Yoga Book 9i Gen 10, the ambient light sensor reads a constant 120 lux after a cold boot on my machine. It worked after a warm reboot from Windows, but not after a full power-off followed by a Linux boot. These notes are based on one device, so please treat them as findings to verify, not established facts.

From what I could tell, the sensor isn't on the Intel sensor hub. It appears to live in the Chicony/Realtek camera module (USB `04f2:b83c`, HID interface 4). `hid-sensor-hub` and `hid-sensor-als` bind to it, and the HID settings look the same in both states, so I don't think this is a driver misconfiguration. What differs is that the sensor reports a constant raw value of 1200 (0.1 scale, so 120 lux) when stuck, with feature report 3 `sensor_state` at 4 instead of 2:

|                               | working   | stuck             |
|-------------------------------|-----------|-------------------|
| feature report 3 sensor_state | 2         | 4                 |
| input report 4                | live lux  | constant `0x04b0` |

My working theory is that the firmware keeps sending a placeholder until the host enables the sensor, and that on Windows the Lenovo Sensor Fusion Service does this. That part is an inference from disassembling `SetALSOnOff` in Lenovo's `RtkAiCameraApi.dll`. I haven't captured the actual USB traffic from Windows, so I can't say for certain that Windows sends exactly this sequence. The disassembly suggests a UVC extension-unit mailbox write on the camera's vendor unit 4, which I replayed from Linux:

    SET_CUR unit 4 sel 10: ff 00 00 00 00 00 00 00   (abort/reset)
    SET_CUR unit 4 sel 10: f0 89 10 00 08 00 00 00   (command header)
    SET_CUR unit 4 sel 11: 03 01 00 00 00 00 00 00   (ALS on; "03 00" appears to turn it off)

On my machine, after sending this the sensor went from the constant 120 lux to readings that followed the room light. I can only speak for one unit, and I haven't tested whether other revisions behave the same way.

The repo is laid out as follows:

- `userspace/`: a workaround I'm using. A script that sends the command, a systemd oneshot, and a udev rule that runs it when the camera appears. Your user needs to be in the `video` group.
- `kernel/media-next/`: a draft `uvcvideo` quirk for `04f2:b83c`, based on the linuxtv `media/next` branch. It is meant as a starting point for upstream review, not a finished submission.
- `kernel/mainline/`: the same change against Linus's tree (v7.4-rc7+).
- `diagnostics/`: HID and extension-unit dumps in the working and stuck states, with the scripts that produced them.

To try the userspace workaround:

    sudo install -m755 userspace/yogabook-als-enable.py /usr/local/bin/yogabook-als-enable
    sudo install -m644 userspace/yogabook-als-enable.service /etc/systemd/system/
    sudo install -m644 userspace/99-yogabook-als.rules /etc/udev/rules.d/
    sudo systemctl daemon-reload && sudo udevadm control --reload

To try the kernel patch on a kernel tree:

    git am kernel/mainline/0001-*.patch      # mainline
    git am kernel/media-next/0001-*.patch    # linuxtv media/next

What I've checked so far: the command sequence from userspace after a cold boot, and suspend/resume (the sensor kept working with the userspace workaround). The patch compiles without warnings (`W=1`) and `checkpatch.pl --strict` reports nothing on the code.

What I haven't checked: a cold boot on a kernel with the patch and no udev rule, so the patch itself is untested at runtime. I also haven't captured Windows USB traffic, and I haven't tried the sibling IDs in the Lenovo INF (`04f2:b83d`, `b83e`, ...). I'd appreciate corrections from anyone who knows this hardware better.

To check whether you might be affected, run `monitor-sensor`, or read `in_illuminance_raw` and `in_illuminance_scale` under `/sys/bus/iio/devices/iio:device*/`. A constant 1200 with scale 0.1 after a full power-off looks like the same symptom.
