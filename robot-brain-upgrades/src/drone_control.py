#!/usr/bin/env python3
"""High-level drone intents over MAVLink (MAVSDK) for the PX4 X500 v2.

The Jetson Thor is the BRAIN; PX4 on the flight controller is the REFLEXES.
This module sends *intentions* (take off, go here, land) that PX4 executes
with all its own failsafes intact. The brain NEVER drives motors directly.

SAFETY -- read ../reference/safety.md before powering motors:
  * All early testing PROPS OFF.
  * A human-held RC transmitter override must be bound and live at all times.
  * take_off() is gated by an external flight-authorization interlock.
  * Configure geofence + failsafes in QGroundControl first.
  * Obey local drone regulations.

Setup:
    pip3 install mavsdk
    Connect FC TELEM2 UART (or USB) to the Thor. Default below is serial.

Run standalone (PROPS OFF) to verify the MAVLink link and telemetry:
    python3 drone_control.py
"""
import asyncio

try:
    from mavsdk import System
    from mavsdk.offboard import PositionNedYaw, OffboardError
except ImportError as e:  # pragma: no cover
    raise SystemExit("Missing dep. `pip3 install mavsdk`.") from e


# --- hard flight envelope (clamped regardless of what the brain asks) ----
MAX_ALT_M = 3.0       # ceiling for indoor / early testing
MAX_RANGE_M = 5.0     # max horizontal offset per goto


# --- external safety interlock -------------------------------------------
# True only when a human has physically authorized flight. If the real
# interlock module (flight_authorization.py, reads a GPIO arm switch / RC
# channel) is importable, use it; otherwise DEFAULT-DENY so the drone can
# never be launched by software alone.
try:
    from flight_authorization import read_authorized as flight_authorized
except Exception:  # module/hardware absent -> deny
    def flight_authorized() -> bool:
        return False


class Drone:
    def __init__(self, address="serial:///dev/ttyTHS1:921600"):
        self.address = address
        self.sys = System()
        self._connected = False

    async def connect(self, require_armable=True, timeout=30.0):
        await self.sys.connect(system_address=self.address)
        async for state in self.sys.core.connection_state():
            if state.is_connected:
                self._connected = True
                break
        if require_armable:
            async for health in self.sys.telemetry.health():
                if health.is_armable:
                    break

    async def takeoff(self, alt_m=1.5):
        if not flight_authorized():
            raise PermissionError("flight not authorized by operator")
        alt_m = min(alt_m, MAX_ALT_M)
        await self.sys.action.set_takeoff_altitude(alt_m)
        await self.sys.action.arm()
        await self.sys.action.takeoff()
        return alt_m

    async def goto_local(self, north_m, east_m, down_m, yaw_deg=0.0):
        """Move to an offset in the local NED frame (down is negative up)."""
        north_m = max(-MAX_RANGE_M, min(MAX_RANGE_M, north_m))
        east_m = max(-MAX_RANGE_M, min(MAX_RANGE_M, east_m))
        down_m = max(-MAX_ALT_M, min(0.0, down_m))
        await self.sys.offboard.set_position_ned(
            PositionNedYaw(north_m, east_m, down_m, yaw_deg)
        )
        try:
            await self.sys.offboard.start()
        except OffboardError:
            # If offboard refuses to start, fail safe: land.
            await self.sys.action.land()

    async def land(self):
        await self.sys.action.land()

    async def hold(self):
        await self.sys.action.hold()


# --- sync wrappers so the (sync) orchestrator can call these -------------
_loop = asyncio.new_event_loop()
_drone: "Drone | None" = None


def init(address="serial:///dev/ttyTHS1:921600"):
    global _drone
    _drone = Drone(address)
    _loop.run_until_complete(_drone.connect())
    return _drone


def take_off(altitude_m: float = 1.5) -> str:
    if not flight_authorized():
        return "refused: flight not authorized by operator"
    try:
        alt = _loop.run_until_complete(_drone.takeoff(altitude_m))
        return f"took off to {alt:.1f} m"
    except Exception as e:
        return f"takeoff failed: {e}"


def fly_to(north_m: float, east_m: float, altitude_m: float = 1.5) -> str:
    try:
        _loop.run_until_complete(
            _drone.goto_local(north_m, east_m, -abs(altitude_m))
        )
        return f"flying to N{north_m:.1f} E{east_m:.1f} @ {altitude_m:.1f} m"
    except Exception as e:
        return f"goto failed: {e}"


def land() -> str:
    _loop.run_until_complete(_drone.land())
    return "landing"


if __name__ == "__main__":
    print("Connecting to flight controller (PROPS OFF, please)...")
    init()
    print("Connected. Reading telemetry for 5 s...")

    async def _watch():
        i = 0
        async for pos in _drone.sys.telemetry.position():
            print(f"  alt {pos.relative_altitude_m:.2f} m  "
                  f"lat {pos.latitude_deg:.6f} lon {pos.longitude_deg:.6f}")
            i += 1
            if i >= 5:
                break

    _loop.run_until_complete(_watch())
    print(f"flight_authorized() = {flight_authorized()}  "
          "(wire this to a real arm switch before flying)")
