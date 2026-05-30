# Upgrade Source Files

Standalone, runnable Python modules for each hardware upgrade. Each can be run
on its own to test the device, and each plugs into the base brain via
`robot_upgrades.register(...)`.

| File | Device | Run standalone | Brain tools it adds |
|------|--------|----------------|---------------------|
| `zed_perception.py` | ZED 2i camera | prints live scene summary | `look` (+ motion safety gate) |
| `respeaker_doa.py` | ReSpeaker v2.0 | prints voice direction | `face_speaker` |
| `robot_limbs.py` | X08H servos / PCA9685 | sweeps neck + gripper | `look_direction`, `grip` |
| `drone_control.py` | PX4 X500 v2 | verifies MAVLink link (props off) | `take_off`, `fly_to`, `land` |
| `balance_base.py` | self-balancing base | nudges base (on a stand) | `move_forward`, `turn`, `stop` |
| `flight_authorization.py` | arm switch / RC channel | prints arm state | gates `drone_control.take_off` |
| `robot_upgrades.py` | — | smoke-tests registration | wires all of the above into the brain |

Also in this repo: [`requirements.txt`](requirements.txt) (Python deps),
[`../deploy/robot-brain-upgraded.service`](../deploy/robot-brain-upgraded.service)
(systemd unit with device groups + PYTHONPATH), and
[`../firmware/balance_mcu/`](../firmware/balance_mcu/) (balance-loop firmware).

> These map to the guides one folder up: [01](../01-vision-zed-2i.md) · [02](../02-audio-respeaker.md) · [03](../03-limbs-servos.md) · [04](../04-mobility-px4-x500.md) · [05](../05-self-balancing-base.md). Wiring/power: [../reference/power-tree.txt](../reference/power-tree.txt). Safety: [../reference/safety.md](../reference/safety.md).

---

## Install dependencies

```bash
# vision: install the ZED SDK for your JetPack, then:
python3 /usr/local/zed/get_python_api.py

# audio control (DOA/tuning):
pip3 install pyusb
#   + put tuning.py from github.com/respeaker/usb_4_mic_array on PYTHONPATH
#   + udev rule:  SUBSYSTEM=="usb", ATTRS{idVendor}=="2886", MODE="0666"

# servos:
sudo apt -y install i2c-tools
pip3 install adafruit-circuitpython-servokit

# drone:
pip3 install mavsdk

# balancing base:
pip3 install pyserial
```

You do **not** need all of these — install only for the hardware you have.
`robot_upgrades.py` skips any subsystem whose imports/devices are missing.

---

## Test each device on its own (recommended first)

Bisect the system: prove each device works in isolation before integrating.

```bash
python3 zed_perception.py      # see scene summaries
python3 respeaker_doa.py       # speak, watch the angle
python3 robot_limbs.py         # neck sweeps (servo power on, common ground!)
python3 drone_control.py       # PROPS OFF: confirms MAVLink + telemetry
python3 balance_base.py        # ON A STAND/TETHERED: gentle nudge
python3 robot_upgrades.py      # lists which tools registered on this machine
```

---

## Integrate into the brain

In the base orchestrator (`robot_brain.py` from the Jetson Thor guide), after
`robot_actions.py` defines `ACTIONS` and `TOOLS`:

```python
from robot_actions import ACTIONS, TOOLS
import robot_upgrades
robot_upgrades.register(ACTIONS, TOOLS)   # adds look / face_speaker / limbs / gate
```

Put these files on the brain's `PYTHONPATH` (e.g., alongside `robot_brain.py`
in `~/robot/`, per the base [repo layout](../../jetson-thor-robot-brain/reference/repo-layout.md)).

### What `register()` does
- Adds a **`look`** tool (ZED scene description).
- Adds a **`face_speaker`** tool (turns toward the ReSpeaker DOA angle).
- Adds **`look_direction`** and **`grip`** tools (servo neck + gripper).
- **Wraps `move_forward`** so it refuses to drive into an obstacle the ZED sees
  within 0.5 m, and refuses to move at all if vision is unhealthy (fail safe).
- Skips, with a log line, any subsystem whose hardware/SDK isn't present.

---

## Safety reminders baked into the code

- **Servos:** angle clamps in `robot_limbs.LIMITS`; separate power + common
  ground (the code can't enforce wiring — see the power tree).
- **Drone:** `flight_authorized()` defaults to **False** so software alone can
  never arm/launch; wire it to a physical arm switch. RC override must stay live.
- **Balancing base:** velocity/turn clamps; setpoints are streamed at 50 Hz so
  the MCU's watchdog stops the wheels if the brain goes silent.
- **Vision gate:** `move_forward` is overridden to obey the camera, not just
  the model.

None of this replaces the **hardware e-stop** ([../reference/safety.md](../reference/safety.md)).
