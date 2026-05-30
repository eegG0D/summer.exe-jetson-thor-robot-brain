# 05 — Ground Mobility: Self‑Balancing Base from Parts

**Approach:** build a two‑wheel self‑balancing mobile base from components rather than hacking a consumer hoverboard.
**Adds:** an agile, upright ground platform for the robot brain — small footprint, expressive, human‑height‑friendly.

---

## Why build from parts (vs. modifying a hoverboard)

A hoverboard is a tempting donor: it already balances and has motors. But for a small robot it's usually the worse choice:

| Factor | Hoverboard hack | Built from parts |
|--------|-----------------|------------------|
| Size/weight | Big, heavy 6.5–10" wheels; oversized for a small bot | Choose motor/wheel size to fit your robot |
| Control access | Locked firmware; must reflash the mainboard or splice motor wires | You own the full control loop from day one |
| Sensors | Hidden/unknown IMU, hard to read cleanly | Pick a known IMU you can read at high rate |
| Tuning | Fighting someone else's hardware assumptions | Tune the balance controller to *your* mass/geometry |
| Voltage | 36 V hoverboard ecosystem; awkward to power 5 V electronics | Design the power tree around the Thor from the start |
| Repair/iterate | One blown board = scavenge another hoverboard | Swap an individual part |

**Rule of thumb:** for a small robot, build from parts — you get a platform sized to the job and full control of the balance loop. A hoverboard only wins when you specifically want its large wheels and weight (a big, human‑scale chassis) and are willing to reverse‑engineer its board.

---

## How self‑balancing works (the concept)

A two‑wheel robot is an **inverted pendulum** — inherently unstable, like balancing a broom on your palm. It stays up only by constantly driving the wheels under its falling center of mass.

```
        tilt angle θ (from IMU)
            │
            ▼
   ┌──────────────────┐   wheel command
   │ balance controller│ ───────────────▶ motors
   │ (PID / LQR @ ~200Hz)│◀── wheel encoders (speed/position)
   └──────────────────┘
            ▲
            └── IMU (gyro + accel, fused) reports θ and θ̇
```

A fast loop (≈100–500 Hz) reads tilt from the IMU, and commands wheel torque to keep tilt ≈ 0 while also tracking a desired velocity. This **must run on a dedicated real‑time microcontroller**, not the Thor — just like PX4 for the drone, the balance loop is the "reflexes," the Thor is the "brain."

---

## Parts list (typical small base)

| Part | Purpose | Notes |
|------|---------|-------|
| **2× brushless or geared DC motors w/ encoders** | drive + balance | encoders are required for velocity control |
| **Motor driver / ESC** (e.g., ODrive, VESC, or dual H‑bridge) | power the motors | size to motor voltage/current |
| **IMU** (e.g., BMI088, MPU‑6050/9250, ICM‑20948) | measure tilt | higher rate + low noise = easier balancing |
| **Microcontroller** (Teensy 4.x, STM32, ESP32, or an ODrive's onboard MCU) | runs the balance loop | real‑time, deterministic |
| **Battery** (Li‑ion/LiPo, e.g., 6S) + **regulators/BEC** | power tree | separate clean 5 V/19 V rail for the Thor |
| **Wheels + tires** | traction | larger = more stable, less agile |
| **Chassis** | mounts everything | keep mass low and centered over the axle... see below |

> **Center of mass placement is the single biggest factor in how easy it is to balance.** Counter‑intuitively, mass *higher up* (longer pendulum) is *easier* to control (slower to fall) but tips further; very low mass is twitchy. Mount the heavy battery near the wheel axle and iterate.

---

## Control architecture (two computers again)

```
┌───────────────────────────┐   serial/CAN/UDP   ┌────────────────────────────┐
│  Jetson Thor (brain)        │◀──────────────────▶│  Balance MCU (reflexes)     │
│  - LLM, ZED, ReSpeaker      │  high-level cmds:   │  - 200 Hz IMU read + fuse   │
│  - decides WHERE to go      │  velocity + heading │  - PID/LQR balance loop      │
│  - never touches the loop   │  telemetry back     │  - motor driver control      │
└───────────────────────────┘                     └────────────────────────────┘
```

The Thor sends **velocity + turn‑rate setpoints** (just like `/cmd_vel` in [base guide 08](../jetson-thor-robot-brain/08-ros2-integration.md)). The MCU keeps the robot upright while obeying those setpoints, and reports back tilt, battery, and fault state. If the link drops, the MCU **stops and holds balance** on its own (watchdog).

This is the same brain/reflexes split as the drone — and for the same reason: a balance loop that misses its deadline falls over, so it can't live on a general‑purpose OS running an LLM.

---

## Brain integration

Reuse the motion tools from [base guide 07](../jetson-thor-robot-brain/07-tool-calling-motion.md); only the transport changes — instead of ROS `/cmd_vel` you send setpoints to the balance MCU over serial/CAN.

`balance_base.py`:

```python
"""Send high-level velocity/heading setpoints to the balance MCU."""
import serial, struct, time

class BalanceBase:
    MAX_SPEED = 0.6        # m/s
    MAX_TURN  = 1.5        # rad/s
    def __init__(self, port="/dev/ttyUSB0", baud=115200):
        self.ser = serial.Serial(port, baud, timeout=0.1)

    def drive(self, linear, angular, duration):
        linear  = max(-self.MAX_SPEED, min(self.MAX_SPEED, linear))
        angular = max(-self.MAX_TURN,  min(self.MAX_TURN,  angular))
        end = time.time() + duration
        while time.time() < end:
            # simple framed setpoint; MCU echoes telemetry
            self.ser.write(struct.pack("<cff", b"V", linear, angular))
            time.sleep(0.02)            # 50 Hz setpoint stream = brain watchdog
        self.ser.write(struct.pack("<cff", b"V", 0.0, 0.0))   # stop

    def estop(self):
        self.ser.write(b"E")            # MCU cuts motors but keeps holding if it can
```

Then `move_forward`/`turn`/`stop` call `BalanceBase.drive(...)` exactly as in the ROS bridge — the brain doesn't know or care that it's balancing.

---

## Bring‑up order

1. **Motors + encoders + driver** alone: command open‑loop speed, confirm direction and encoder counts.
2. **IMU**: read tilt at your loop rate; verify it's clean and fast.
3. **Balance loop, robot held / on a stand:** tune PID (or LQR) until it resists being pushed.
4. **Free balance, no translation:** let it stand on its own; refine gains.
5. **Add velocity tracking:** make it move while staying up.
6. **Connect the Thor:** stream setpoints; verify the brain's tools move it and that link‑loss stops it.

---

## Safety

- **Balance MCU watchdog:** if Thor setpoints stop arriving, hold position / stop — never keep driving blind.
- **Tilt cutoff:** if tilt exceeds a recovery angle (it's falling), cut motors so it doesn't lurch dangerously.
- **Physical e‑stop** on the motor power, independent of both MCU and Thor ([reference/safety.md](reference/safety.md)).
- **Test tethered / over a soft surface;** a balancing robot *will* fall during tuning.
- **Battery safety:** LiPo/Li‑ion need proper charging, fusing, and a BMS.

---

## Gotchas

- **Running the balance loop on the Thor** → jitter from the OS/LLM makes it fall. Use a dedicated MCU.
- **Cheap noisy IMU / low loop rate** → unstable, un‑tunable. Spend here.
- **No encoders** → you can balance but can't control velocity well (drifts). Get encoders.
- **Center of mass too low or off‑axis** → twitchy or biased; relocate the battery.
- **Shared, sagging power rail** → motor current spikes brown out the Thor; give the computer its own regulated rail.

---

That completes the upgrade set. See [reference/planning-bom.md](reference/planning-bom.md) for the combined power/port/weight budget and [reference/safety.md](reference/safety.md) for the unified e‑stop discipline across all moving parts.
