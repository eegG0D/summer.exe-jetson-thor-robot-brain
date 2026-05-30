#!/usr/bin/env python3
"""Servo limb control via a PCA9685 16-channel driver over I2C.

Drives X08H V6.0 (or similar) micro servos for a pan/tilt neck, gripper, etc.
ALL mechanical safety limits live here in LIMITS -- never trust a caller's
(or the LLM's) raw angle.

WIRING (see ../reference/power-tree.txt):
    Thor 3.3V -> PCA9685 VCC (logic)
    Thor I2C  -> PCA9685 SDA/SCL
    Common GND across Thor, PCA9685, and the servo supply
    Separate 5-6V supply -> PCA9685 V+  (NEVER power servos from the Thor!)

Setup:
    sudo apt -y install i2c-tools
    sudo i2cdetect -y -r 1            # expect the PCA9685 at 0x40
    pip3 install adafruit-circuitpython-servokit

Run standalone to sweep the neck and exercise the gripper:
    python3 robot_limbs.py
"""
import time

try:
    from adafruit_servokit import ServoKit
except ImportError as e:  # pragma: no cover - hardware/dep dependent
    raise SystemExit(
        "Missing dep. `pip3 install adafruit-circuitpython-servokit`."
    ) from e


# PCA9685 channel each joint is wired to.
CHANNEL = {
    "neck_pan": 0,
    "neck_tilt": 1,
    "gripper": 2,
}

# Per-joint safe angle range (degrees). Tighten these to your mechanics.
LIMITS = {
    "neck_pan": (0, 180),
    "neck_tilt": (45, 135),   # keep the head from hitting the body
    "gripper": (10, 80),      # 10 = closed, 80 = open (calibrate to yours)
}

# Optional per-servo pulse-width calibration (microseconds), if a servo
# doesn't reach full travel or buzzes at the endpoints.
PULSE_US = {
    # "neck_pan": (500, 2500),
}

_kit = ServoKit(channels=16)  # PCA9685 at default address 0x40
for _name, _ch in CHANNEL.items():
    if _name in PULSE_US:
        _kit.servo[_ch].set_pulse_width_range(*PULSE_US[_name])


def set_joint(name: str, angle: float) -> str:
    """Move a joint to an angle, clamped to its safe range."""
    if name not in CHANNEL:
        return f"unknown joint {name!r}"
    lo, hi = LIMITS[name]
    angle = max(lo, min(hi, float(angle)))
    _kit.servo[CHANNEL[name]].angle = angle
    return f"{name} -> {angle:.0f} deg"


def set_joint_smooth(name: str, angle: float, step: float = 3.0,
                     delay: float = 0.02) -> str:
    """Move gradually to avoid slamming heavier limbs."""
    if name not in CHANNEL:
        return f"unknown joint {name!r}"
    lo, hi = LIMITS[name]
    target = max(lo, min(hi, float(angle)))
    current = _kit.servo[CHANNEL[name]].angle or (lo + hi) / 2
    direction = 1 if target >= current else -1
    while abs(current - target) > step:
        current += direction * step
        _kit.servo[CHANNEL[name]].angle = current
        time.sleep(delay)
    _kit.servo[CHANNEL[name]].angle = target
    return f"{name} -> {target:.0f} deg (smooth)"


def center_all() -> str:
    for name in CHANNEL:
        lo, hi = LIMITS[name]
        set_joint(name, (lo + hi) / 2)
    return "all joints centered"


def relax(name: str):
    """Release a servo (stop holding torque) by setting angle to None."""
    if name in CHANNEL:
        _kit.servo[CHANNEL[name]].angle = None


if __name__ == "__main__":
    print("Centering...")
    center_all()
    time.sleep(0.5)

    print("Panning left/right...")
    for a in (0, 180, 90):
        print(set_joint_smooth("neck_pan", a))
        time.sleep(0.4)

    print("Tilting up/down...")
    for a in (45, 135, 90):
        print(set_joint_smooth("neck_tilt", a))
        time.sleep(0.4)

    print("Gripper close/open...")
    print(set_joint("gripper", 10)); time.sleep(0.6)
    print(set_joint("gripper", 80))
    print("Done.")
