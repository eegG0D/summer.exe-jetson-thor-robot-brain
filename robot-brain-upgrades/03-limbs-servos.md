# 03 — Limbs: X08H V6.0 Metal Gear Micro Servos

**Part:** X08H V6.0 Metal Gear Digital Micro Servo · 2.8 kgf·cm torque · 0.09 s/60° speed · ~US$10 each
**Adds:** articulated joints — pan/tilt camera "neck," arms, grippers, expressive gestures.

---

## What it is and why it

A **servo** is a small motor with built‑in position control: you command an angle and it holds it. The X08H V6.0 is a **micro digital servo with metal gears** — the metal gearing is the reason to pick it over cheap plastic‑gear servos: it survives the load and shock of a moving robot limb instead of stripping.

Its spec sheet, decoded:
- **2.8 kgf·cm torque** — it can hold ~2.8 kg at 1 cm from the shaft (or ~0.28 kg at 10 cm). That sizes what limb it can move. Good for a camera neck, light arms, grippers; **not** for driving wheels or heavy joints.
- **0.09 s/60°** — fast: it sweeps 60° in 90 ms. Snappy enough for lifelike gestures and quick tracking.
- **Digital** — finer, more stable holding than analog servos.
- Designed for **RC gliders** → it's lightweight, which matters if you also fly ([04 — PX4 X500](04-mobility-px4-x500.md)) or balance ([05](05-self-balancing-base.md)).

Use several together: 2 for a pan/tilt neck (so the ZED can look around / toward a speaker), 3–5 for a small arm, 1 for a gripper.

---

## How servos are controlled

A hobby servo takes a **PWM** signal: a pulse every ~20 ms whose **width** (≈1.0–2.0 ms) sets the angle (1.5 ms ≈ center). The Thor's GPIO can't cleanly generate many jitter‑free PWM channels while also running an LLM, so use a **dedicated servo driver board**:

- **PCA9685** (16‑channel, I²C) — the standard. One small board drives up to 16 servos over two I²C wires from the Thor. Cheap, well‑supported.

```
Thor ──I²C (SDA/SCL)──▶ PCA9685 ──PWM──▶ servo 0
                                  ├─PWM─▶ servo 1
                                  └─ ... up to 16
                          ▲
                   external 5–6 V servo power supply (NOT the Thor's 5V)
```

---

## Power — read this before wiring

**Never power servos from the Thor's 5 V rail.** Servos draw large, spiky stall currents that will brown out and can damage the computer.

- Use a **separate 5–6 V supply** (BEC or dedicated regulator) rated for the **sum of stall currents** of all servos (assume ~0.5–1 A *each* under load; size with margin).
- Connect **grounds together**: Thor GND ↔ PCA9685 GND ↔ servo‑supply GND (common ground is required for the signal to be understood).
- The PCA9685's `V+` terminal takes the servo supply; its logic `VCC` takes 3.3 V from the Thor.

```
Thor 3.3V ─▶ PCA9685 VCC (logic)
Thor GND  ─┬▶ PCA9685 GND ─┬▶ servo supply (–)
           └───────────────┘   (common ground)
5–6V PSU + ─▶ PCA9685 V+ ─▶ servos (power)
```

---

## Driver setup on the Thor

Enable I²C and install libraries:

```bash
sudo apt -y install python3-pip i2c-tools
sudo i2cdetect -y -r 1            # find the PCA9685 (usually 0x40)
pip3 install adafruit-circuitpython-servokit
```

`robot_limbs.py`:

```python
"""Servo limb control via PCA9685, with per-joint angle clamps."""
from adafruit_servokit import ServoKit

kit = ServoKit(channels=16)       # PCA9685 at default 0x40

# Per-joint safe ranges (degrees). Mechanical limits live HERE, in code.
LIMITS = {
    "neck_pan":  (0, 180),
    "neck_tilt": (45, 135),       # don't let the head smash into the body
    "gripper":   (10, 80),
}
CHANNEL = {"neck_pan": 0, "neck_tilt": 1, "gripper": 2}

def set_joint(name: str, angle: float):
    lo, hi = LIMITS[name]
    angle = max(lo, min(hi, angle))          # clamp to mechanical safe range
    kit.servo[CHANNEL[name]].angle = angle
    return f"{name} -> {angle:.0f}°"

def center_all():
    for n in CHANNEL:
        lo, hi = LIMITS[n]
        set_joint(n, (lo + hi) / 2)
```

> **Calibrate pulse range** if a servo doesn't reach full travel or buzzes at the ends: `kit.servo[ch].set_pulse_width_range(min_us, max_us)` (e.g., 500–2500). Buzzing at an endpoint means you're commanding past its mechanical limit — tighten the clamp.

---

## Wiring it into the brain

Expose joints as tools so the model can gesture, look around, or grasp — all behind the clamps in `LIMITS`:

```python
# robot_actions.py
from robot_limbs import set_joint, center_all

def look_direction(pan: float, tilt: float = 90):
    """Point the camera/head. pan 0-180, tilt 45-135."""
    set_joint("neck_pan", pan)
    set_joint("neck_tilt", tilt)
    return f"looking at pan {pan:.0f}, tilt {tilt:.0f}"

def grip(close: bool):
    return set_joint("gripper", 10 if close else 80)

ACTIONS.update({"look_direction": look_direction, "grip": grip})
TOOLS += [
  {"type":"function","function":{"name":"look_direction",
    "description":"Aim the head/camera. pan 0=right..180=left, tilt 45=down..135=up.",
    "parameters":{"type":"object","properties":{
        "pan":{"type":"number"},"tilt":{"type":"number"}},"required":["pan"]}}},
  {"type":"function","function":{"name":"grip",
    "description":"Open or close the gripper.",
    "parameters":{"type":"object","properties":{
        "close":{"type":"boolean"}},"required":["close"]}}},
]
```

**Great combos:**
- **Neck + ZED:** the brain turns the head to scan, then `look()` ([01](01-vision-zed-2i.md)) describes what's there.
- **Neck + ReSpeaker DOA:** `face_speaker()` ([02](02-audio-respeaker.md)) drives `neck_pan` toward the voice angle — the robot turns to look at whoever's talking.
- **Expressive gestures:** small neck moves while speaking make the robot feel alive.

---

## Safety

Servos are low‑power but can still pinch and self‑destruct:
- **Clamp every joint** in code (`LIMITS`) to its mechanical range — never trust the model's angle.
- **Smooth/limit speed** for heavier limbs (step the angle in small increments) to avoid slamming.
- **Independent power kill** for the servo rail (part of the robot's e‑stop, see [reference/safety.md](reference/safety.md)).
- **Watch current/heat:** a servo straining against a limit overheats — fix the clamp, don't let it stall.

---

## Gotchas

- **Powering servos from the Thor** → brownouts/crashes. Always a separate supply + common ground.
- **No common ground** → servos twitch or ignore commands.
- **Torque math:** 2.8 kgf·cm at the shaft drops fast with lever length. Keep limbs short/light or gear down; for wheels/heavy joints use a proper geared motor, not this servo.
- **Jitter** under CPU/GPU load is why we offload PWM to the PCA9685 rather than bit‑banging GPIO.

Next: [04 — Air mobility (PX4 X500)](04-mobility-px4-x500.md).
