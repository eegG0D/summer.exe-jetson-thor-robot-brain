#!/usr/bin/env python3
"""ReSpeaker Mic Array v2.0 (XMOS XVF-3000) DSP interface.

Reads direction-of-arrival (DOA), voice activity, and lets you tune the
on-board DSP (AEC, noise suppression, AGC) over the USB control interface.

Audio capture itself is plain ALSA (the array is a UAC device) -- point your
STT (robot_ears.py) at it as a normal microphone. This module is only for the
*control* features (DOA / VAD / tuning).

Setup:
    pip3 install pyusb
    git clone https://github.com/respeaker/usb_4_mic_array   # provides tuning.py
    Add a udev rule for vendor 2886 so non-root code can read the device:
        SUBSYSTEM=="usb", ATTRS{idVendor}=="2886", MODE="0666"

Run standalone to watch the speaker direction live:
    python3 respeaker_doa.py
"""
import sys
import time

try:
    import usb.core
    import usb.util
    from tuning import Tuning  # from the usb_4_mic_array repo (put it on PYTHONPATH)
except ImportError as e:  # pragma: no cover - hardware/dep dependent
    raise SystemExit(
        "Missing deps. `pip3 install pyusb` and make tuning.py from "
        "respeaker/usb_4_mic_array importable."
    ) from e

_VENDOR_ID = 0x2886
_PRODUCT_ID = 0x0018  # ReSpeaker Mic Array v2.0


class ReSpeaker:
    def __init__(self):
        dev = usb.core.find(idVendor=_VENDOR_ID, idProduct=_PRODUCT_ID)
        if dev is None:
            raise RuntimeError(
                "ReSpeaker Mic Array v2.0 not found (check USB / udev rule)."
            )
        self._mic = Tuning(dev)

    def direction(self) -> int:
        """Angle (0-359 deg) the most recent voice arrived from. 0 = front."""
        return self._mic.direction

    def direction_relative(self) -> float:
        """DOA mapped to [-180, 180]: negative = right, positive = left."""
        a = self.direction()
        return a if a <= 180 else a - 360

    def voice_detected(self) -> bool:
        """True if the DSP currently detects speech (for barge-in / wake)."""
        return bool(self._mic.is_voice())

    # --- DSP tuning helpers (optional) ------------------------------- #
    def enable_aec(self, on: bool = True):
        self._mic.write("AECNORM", 0)            # ensure normal AEC path
        self._mic.write("AECFREEZEONOFF", 0 if on else 1)

    def aggressive_noise_suppression(self):
        self._mic.write("STATNOISEONOFF", 1)     # stationary noise suppression
        self._mic.write("NONSTATNOISEONOFF", 1)  # non-stationary too
        self._mic.write("AGCONOFF", 1)           # auto gain control

    def close(self):
        # Tuning holds a USB handle; release it politely.
        try:
            usb.util.dispose_resources(self._mic.dev)
        except Exception:
            pass


if __name__ == "__main__":
    mic = ReSpeaker()
    print("ReSpeaker DOA running. Speak to see the angle. Ctrl+C to quit.")
    try:
        while True:
            if mic.voice_detected():
                print(f"voice @ {mic.direction():3d} deg "
                      f"(relative {mic.direction_relative():+.0f})")
            time.sleep(0.2)
    except KeyboardInterrupt:
        mic.close()
        print("\nStopped.")
        sys.exit(0)
