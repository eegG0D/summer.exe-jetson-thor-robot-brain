# Firmware

Real-time controller code that runs **off** the Jetson Thor. The brain/reflexes
split (see [reference/safety.md](../reference/safety.md)) means time-critical
control loops live on dedicated microcontrollers, not the LLM computer.

| Folder | Target | Purpose |
|--------|--------|---------|
| `balance_mcu/` | Teensy 4.x / STM32 / ESP32 | Self-balancing base loop (matches `src/balance_base.py`) |

> The drone has no firmware here — it runs **PX4** on its flight controller
> (flash/configure with QGroundControl, see [04](../04-mobility-px4-x500.md)).

---

## `balance_mcu/balance_mcu.ino`

A reference Arduino-style sketch for the self-balancing base. It:

- Runs a cascaded **velocity → angle PID** balance loop at 200 Hz.
- Parses the same serial protocol `src/balance_base.py` sends
  (`'V' <float linear> <float angular>` and `'E'` for e-stop).
- Streams telemetry (`tilt`, `linvel`, `batt`, `fault`) back at ~10 Hz.
- Enforces two safety behaviors independent of the brain:
  - **Command watchdog** — stops driving if no setpoint arrives within 300 ms.
  - **Tilt cutoff** — cuts motors if the robot exceeds the recovery angle.

### You must implement (hardware-specific)
- `readTilt()` — fuse gyro + accel into a tilt angle (complementary/Kalman).
- `readVelocity()` — differentiate wheel-encoder counts.
- `setMotors(base, turn)` — write to your motor driver (PWM/dir, VESC, ODrive…).
- `readBatteryVolts()` — ADC on a voltage divider.

### Build & flash
- **Teensy:** Arduino IDE + Teensyduino, or PlatformIO (`board = teensy41`).
- **ESP32/STM32:** Arduino core or PlatformIO for your board.
- Set the serial baud to **115200** to match `balance_base.py`.

### Tuning order (on a stand / tethered — it WILL fall)
1. Verify `readTilt()` sign: leaning forward should read positive.
2. Confirm `setMotors()` direction: positive `base` drives wheels to catch a
   forward fall.
3. Raise `Kp_angle` until it resists a push; add a little `Kd_angle` to damp.
4. Add `Kp_vel`/`Ki_vel` so it tracks commanded speed without drifting.
5. Test the watchdog (stop sending setpoints → wheels stop) and tilt cutoff
   (tip it past the limit → motors cut) **before** free balancing.

See guide [05 — Self-Balancing Base](../05-self-balancing-base.md) for the full
build and the parts list.
