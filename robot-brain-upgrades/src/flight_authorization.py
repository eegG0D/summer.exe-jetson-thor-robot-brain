#!/usr/bin/env python3
"""Physical flight-authorization interlock for drone_control.py.

The LLM can REQUEST takeoff, but only a human-controlled physical signal may
PERMIT it. This module reads that signal so software alone can never arm the
drone. Replace drone_control.flight_authorized with read_authorized().

Two independent sources are supported (require BOTH if you want belt-and-braces):
  1. A hardware arm switch wired to a Jetson GPIO pin.
  2. An RC transmitter channel relayed by the flight controller over MAVLink.

SAFETY (see ../reference/safety.md):
  * Default-deny: any error, missing library, or unread signal -> NOT authorized.
  * This is an interlock, NOT an e-stop. You still need a hardware kill that
    cuts motor power and a live RC override transmitter.

Wiring (GPIO option):
  arm switch -> Jetson header pin (BCM/board number set below) with a pull-down,
  so an OPEN switch reads LOW (disarmed) and a CLOSED switch reads HIGH (armed).
"""
import os

# ----------------------------------------------------------------------- #
# Option 1: hardware arm switch on a Jetson GPIO pin
# ----------------------------------------------------------------------- #
_ARM_PIN = int(os.environ.get("ROBOT_ARM_GPIO", "15"))  # board-numbering pin
_gpio = None


def _init_gpio():
    """Lazy-init the GPIO library. Tries Jetson.GPIO, then libgpiod."""
    global _gpio
    if _gpio is not None:
        return _gpio
    # Prefer Jetson.GPIO (RPi.GPIO-compatible) if installed.
    try:
        import Jetson.GPIO as GPIO  # type: ignore
        GPIO.setmode(GPIO.BOARD)
        GPIO.setup(_ARM_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
        _gpio = ("jetson", GPIO)
        return _gpio
    except Exception:
        pass
    # Fall back to libgpiod.
    try:
        import gpiod  # type: ignore
        chip = gpiod.Chip("gpiochip0")
        line = chip.get_line(_ARM_PIN)
        line.request(consumer="flight_auth", type=gpiod.LINE_REQ_DIR_IN)
        _gpio = ("gpiod", line)
        return _gpio
    except Exception:
        _gpio = ("none", None)
        return _gpio


def gpio_armed() -> bool:
    """True only if the physical arm switch reads HIGH. Default-deny on error."""
    try:
        kind, handle = _init_gpio()
        if kind == "jetson":
            return bool(handle.input(_ARM_PIN))
        if kind == "gpiod":
            return bool(handle.get_value())
        return False  # no GPIO library available -> deny
    except Exception:
        return False  # any failure -> deny


# ----------------------------------------------------------------------- #
# Option 2: RC transmitter channel via MAVLink (read from the flight ctrl)
# ----------------------------------------------------------------------- #
# A 2- or 3-position switch on the RC transmitter mapped to an RC channel.
# Authorized only when that channel is above a threshold (switch flipped up).
_RC_CHANNEL_INDEX = int(os.environ.get("ROBOT_ARM_RC_CHANNEL", "6"))  # 0-based
_RC_THRESHOLD_US = 1700  # PWM microseconds; >1700 = armed position

_last_rc_authorized = {"value": False}


async def watch_rc_channel(mav_system):
    """Background task: keep _last_rc_authorized in sync with an RC channel.

    Pass the MAVSDK System from drone_control (mav_system = drone.sys).
    Start with: asyncio.ensure_future(watch_rc_channel(drone.sys))
    """
    async for rc in mav_system.telemetry.rc_status():
        if not rc.is_available:
            _last_rc_authorized["value"] = False
    # NOTE: raw channel values require the rc_channels stream; depending on
    # MAVSDK version use the appropriate telemetry call. Keep default-deny
    # if the channel can't be read.


def rc_armed() -> bool:
    return _last_rc_authorized["value"]


# ----------------------------------------------------------------------- #
# Combined interlock -- this is what drone_control should call
# ----------------------------------------------------------------------- #
def read_authorized() -> bool:
    """Authorized only when the physical arm switch is engaged.

    Switch to `gpio_armed() and rc_armed()` if you want BOTH the hardware
    switch AND the RC transmitter to agree before any takeoff.
    """
    return gpio_armed()


if __name__ == "__main__":
    import time
    print(f"Watching arm switch on GPIO board pin {_ARM_PIN}. Ctrl+C to quit.")
    print("Flip the switch and watch the state change.")
    try:
        while True:
            print("AUTHORIZED" if read_authorized() else "disarmed")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopped.")
