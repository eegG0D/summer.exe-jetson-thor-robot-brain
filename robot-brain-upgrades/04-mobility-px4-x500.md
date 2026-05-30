# 04 — Air Mobility: PX4 Development Kit (X500 v2)

**Part:** Holybro PX4 Development Kit — X500 v2 quadcopter · $532.99
**Adds:** an autonomous flying platform. The Thor becomes the high‑level brain; PX4 on a flight controller handles real‑time stabilization and flight.

> **This is the highest‑risk upgrade in the set.** A quadcopter has spinning propellers and can fall from height. Read [reference/safety.md](reference/safety.md) and follow your local drone regulations before powering motors. Do all early testing **props‑off**.

---

## What it is and why it

The X500 v2 is a development quadcopter kit: frame, motors, ESCs, propellers, a **Pixhawk‑class flight controller** running **PX4** autopilot firmware, GPS, and a power module. It's the reference platform for PX4 + companion‑computer development.

The key architecture idea: **two computers, two jobs.**

```
┌─────────────────────────┐         ┌──────────────────────────────┐
│  Jetson Thor             │ MAVLink │  Flight Controller (PX4)      │
│  "the brain"             │◀───────▶│  "the reflexes"               │
│  - perception (ZED)      │ (UART/  │  - 1 kHz attitude stabilization│
│  - LLM reasoning         │  USB/   │  - motor mixing, ESC control   │
│  - mission decisions     │  UDP)   │  - failsafes, EKF state est.   │
└─────────────────────────┘         └──────────────────────────────┘
```

PX4 does the hard real‑time control (keeping it in the air). The Thor does the slow, smart part (where to go, what it sees, what the human said). The brain **never** directly drives motors — it sends *intentions* (go here, take off, land) that PX4 executes safely. This separation is non‑negotiable: an LLM is not a flight controller.

---

## Connection — the companion computer link

The Thor talks to PX4 over **MAVLink** (the drone messaging protocol). Physical link options:

- **TELEM2 UART** ↔ a Thor serial port (classic, reliable). Wire FC TX↔Thor RX, RX↔TX, GND↔GND, at 921600 baud.
- **USB** from FC to Thor (simple for bench work).
- **Ethernet/UDP** on newer FCs.

The recommended software bridge is **MAVSDK** (clean Python API) or **MAVROS** (ROS 2). On the FC side, run the **microRTPS/uXRCE‑DDS** bridge if you want PX4 topics directly in ROS 2.

```bash
# MAVSDK Python on the Thor
pip3 install mavsdk
# (optionally) the micro-XRCE DDS agent for ROS 2 <-> PX4
```

---

## A safe high‑level flight node

Use **Offboard mode**: the Thor streams setpoints (positions/velocities) and PX4 flies to them, with all its failsafes intact. Here's a minimal MAVSDK node exposing safe, high‑level intents.

`drone_control.py`:

```python
"""High-level drone intents over MAVLink (MAVSDK). PX4 does the flying."""
import asyncio
from mavsdk import System
from mavsdk.offboard import PositionNedYaw, OffboardError

MAX_ALT = 3.0          # m, hard ceiling for indoor/test
MAX_RANGE = 5.0        # m from takeoff point

class Drone:
    def __init__(self, url="serial:///dev/ttyTHS1:921600"):
        self.url = url
        self.sys = System()
        self.loop = asyncio.get_event_loop()

    async def connect(self):
        await self.sys.connect(system_address=self.url)
        async for s in self.sys.core.connection_state():
            if s.is_connected:
                break
        # require GPS/health before arming
        async for h in self.sys.telemetry.health():
            if h.is_armable:
                break

    async def takeoff(self, alt=1.5):
        alt = min(alt, MAX_ALT)
        await self.sys.action.set_takeoff_altitude(alt)
        await self.sys.action.arm()
        await self.sys.action.takeoff()

    async def goto_local(self, north, east, down, yaw=0.0):
        north = max(-MAX_RANGE, min(MAX_RANGE, north))
        east  = max(-MAX_RANGE, min(MAX_RANGE, east))
        down  = max(-MAX_ALT, min(0.0, down))         # down is negative up
        await self.sys.offboard.set_position_ned(
            PositionNedYaw(north, east, down, yaw))
        try:
            await self.sys.offboard.start()
        except OffboardError:
            await self.sys.action.land()

    async def land(self):
        await self.sys.action.land()
```

These map cleanly to brain tools (`take_off`, `fly_to`, `land`) — each clamped to a safe envelope.

---

## Wiring it into the brain

Expose **bounded** flight intents as tools. Note the heavy safety framing — air actions deserve the strictest clamps in the whole system.

```python
# robot_actions.py  (async bridged to the sync orchestrator)
import asyncio
from drone_control import Drone
_drone = Drone(); asyncio.get_event_loop().run_until_complete(_drone.connect())

def take_off(altitude_m: float = 1.5):
    if not flight_authorized():               # external arm switch / operator OK
        return "refused: flight not authorized by operator"
    asyncio.get_event_loop().run_until_complete(_drone.takeoff(altitude_m))
    return f"took off to {min(altitude_m,3.0)} m"

def land():
    asyncio.get_event_loop().run_until_complete(_drone.land())
    return "landing"

ACTIONS.update({"take_off": take_off, "land": land})
```

- **`flight_authorized()`** ties to a **physical arm switch / RC transmitter** the human controls. The LLM can *request* takeoff; only the operator's switch *permits* it. This is the most important safety interlock in this guide.
- Keep an **RC transmitter bound** as the override at all times — the pilot can take manual control or hit failsafe instantly, regardless of what the brain does.
- Use PX4's built‑in **geofence, low‑battery RTL (return‑to‑launch), and link‑loss failsafes** — configure them in QGroundControl before any autonomous flight.

**Perception combo:** mount the [ZED 2i](01-vision-zed-2i.md) downward/forward for visual positioning and obstacle awareness; feed its detections to the brain for "fly toward / avoid" reasoning. (Indoors without GPS, you'll rely on visual‑inertial odometry — verify position hold is solid before trusting Offboard.)

---

## Bring‑up order (do not skip)

1. **QGroundControl** on a laptop: update PX4 firmware, calibrate sensors/ESCs, set failsafes + geofence.
2. **Props OFF.** Verify MAVLink link from the Thor (`mavsdk` connects, telemetry streams).
3. **Props OFF.** Test arm/disarm and motor spin commands; confirm the brain's tools reach PX4.
4. **Tethered / open field, props ON:** manual hover on the RC transmitter first.
5. Only then test **Offboard** setpoints, low and slow, with finger on the kill switch.

---

## Gotchas

- **Never let the LLM be the flight controller.** It issues intents; PX4 flies. Latency and hallucination make direct motor control via an LLM dangerous.
- **GPS indoors won't work** — use visual/optical‑flow positioning or don't fly autonomously indoors.
- **Weight & power:** the Thor + ZED add significant payload; check the X500's thrust margin and flight time, and that your battery/power module supports the draw. The Thor is typically powered from a regulated rail off the main battery — size the BEC accordingly.
- **Vibration** degrades the FC IMU and the ZED — mount both on damped platforms.
- **Regulations:** registration, line‑of‑sight, no‑fly zones. Comply before flying.

Next: [05 — Ground mobility (self‑balancing base)](05-self-balancing-base.md).
