#!/usr/bin/env python3
"""Send high-level velocity/heading setpoints to a self-balancing base MCU.

The Jetson Thor is the BRAIN (decides where to go); a dedicated microcontroller
runs the real-time balance loop (the REFLEXES) and keeps the robot upright.
This module is just the link between them -- it never tries to balance.

PROTOCOL (matches the example firmware contract):
    Thor -> MCU :  'V' <float linear m/s> <float angular rad/s>   (little-endian)
                   'E'                                              (e-stop)
    MCU  -> Thor:  telemetry lines "tilt=.. batt=.. fault=.."      (optional)

The brain must stream setpoints continuously; if they stop, the MCU's own
watchdog stops the wheels (it does NOT keep driving blind).

Setup:
    pip3 install pyserial
    Connect the balance MCU over USB/serial (default /dev/ttyUSB0).

Run standalone to nudge the base forward then turn (ON A STAND / TETHERED):
    python3 balance_base.py
"""
import struct
import time

try:
    import serial
except ImportError as e:  # pragma: no cover
    raise SystemExit("Missing dep. `pip3 install pyserial`.") from e


class BalanceBase:
    # hard limits -- the MCU should also enforce its own, this is defense-in-depth
    MAX_SPEED = 0.6    # m/s
    MAX_TURN = 1.5     # rad/s
    SETPOINT_HZ = 50   # streaming rate; doubles as the brain-side heartbeat

    def __init__(self, port="/dev/ttyUSB0", baud=115200):
        self.ser = serial.Serial(port, baud, timeout=0.1)
        time.sleep(2.0)  # allow MCU reset-on-connect to settle

    def _send_velocity(self, linear: float, angular: float):
        linear = max(-self.MAX_SPEED, min(self.MAX_SPEED, linear))
        angular = max(-self.MAX_TURN, min(self.MAX_TURN, angular))
        self.ser.write(struct.pack("<cff", b"V", linear, angular))

    def drive(self, linear: float, angular: float, duration: float) -> str:
        """Stream a velocity setpoint for `duration` seconds, then stop."""
        period = 1.0 / self.SETPOINT_HZ
        end = time.time() + duration
        while time.time() < end:
            self._send_velocity(linear, angular)
            time.sleep(period)
        self._send_velocity(0.0, 0.0)  # explicit stop
        return f"drove linear={linear:.2f} angular={angular:.2f} for {duration:.1f}s"

    def stop(self) -> str:
        self._send_velocity(0.0, 0.0)
        return "stopped"

    def estop(self) -> str:
        """Request the MCU cut drive (it may still hold balance if able)."""
        self.ser.write(b"E")
        return "e-stop sent"

    def read_telemetry(self) -> str:
        """Return one line of MCU telemetry if available, else ''. """
        line = self.ser.readline().decode(errors="ignore").strip()
        return line

    def close(self):
        try:
            self.stop()
        finally:
            self.ser.close()


# --- convenience: distance/angle helpers mirroring the brain's motion tools ---
def make_motion_tools(base: BalanceBase):
    """Return move_forward/turn/stop bound to a BalanceBase instance, with the
    same signatures the orchestrator's ACTIONS dict expects."""
    import math

    def move_forward(distance_m: float, speed: float = 0.2) -> str:
        speed = max(0.05, min(base.MAX_SPEED, speed))
        distance_m = max(0.0, min(2.0, distance_m))
        return base.drive(linear=speed, angular=0.0, duration=distance_m / speed)

    def turn(degrees: float) -> str:
        degrees = max(-180.0, min(180.0, degrees))
        rate = 0.8  # rad/s
        rad = math.radians(degrees)
        return base.drive(linear=0.0,
                          angular=math.copysign(rate, rad),
                          duration=abs(rad) / rate)

    def stop() -> str:
        return base.stop()

    return {"move_forward": move_forward, "turn": turn, "stop": stop}


if __name__ == "__main__":
    print("Connecting to balance MCU. KEEP THE ROBOT ON A STAND / TETHERED.")
    base = BalanceBase()
    try:
        print(base.drive(linear=0.15, angular=0.0, duration=1.0))  # gentle fwd
        time.sleep(0.3)
        print(base.drive(linear=0.0, angular=0.6, duration=1.0))   # turn
        print(base.stop())
    finally:
        base.close()
        print("Closed.")
