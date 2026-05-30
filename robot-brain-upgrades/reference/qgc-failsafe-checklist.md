# QGroundControl Failsafe & Setup Checklist — PX4 X500 v2

Complete **every** item in QGroundControl (QGC) before any autonomous or
companion-computer (Offboard) flight with the [PX4 X500 v2](../04-mobility-px4-x500.md).
A misconfigured failsafe is how development drones get destroyed or hurt people.

> Do all of this **props OFF** except the final tethered hover. The Jetson Thor
> issues *intents*; PX4 enforces these safeties regardless of what the brain asks.

---

## A. Firmware & airframe
- [ ] Flash the current **stable PX4** firmware via QGC (Vehicle Setup → Firmware).
- [ ] Select the correct **airframe**: Quadrotor X → the X500 profile.
- [ ] Confirm the flight controller and GPS are detected.

## B. Sensor calibration (props OFF)
- [ ] **Compass** calibration (away from metal/magnets; redo if you move electronics).
- [ ] **Gyroscope** calibration (vehicle still).
- [ ] **Accelerometer** calibration (all 6 orientations).
- [ ] **Level horizon** calibration (vehicle on a flat surface, as it sits in hover).
- [ ] (If used) **Airspeed** / **optical-flow** / **distance sensor** calibrated.

## C. Radio / RC (the human override — mandatory)
- [ ] **Radio calibration** complete; all sticks/switches move correct directions.
- [ ] A **manual flight mode** (Stabilized/Altitude/Position) on a switch.
- [ ] A **kill switch** mapped (instant motor cut) — test it spins down motors.
- [ ] An **arm/disarm switch** mapped.
- [ ] **RC Loss failsafe** configured (see E). The transmitter must stay bound and
      powered for the entire flight, even when the Thor is "flying" in Offboard.

## D. Battery & power
- [ ] **Battery parameters** set: cell count (6S etc.), capacity, full/empty voltages.
- [ ] Voltage reading in QGC matches a meter (calibrate the divider if not).
- [ ] **Low battery failsafe** thresholds set (warn → return → land), e.g.:
      - Warning at ~30%
      - **Return-to-Launch (RTL)** at ~20%
      - **Land** at ~10%
- [ ] Verified the Jetson Thor's power rail does **not** sag the FC supply under
      LLM/GPU load (measure during inference).

## E. Failsafes (Vehicle Setup → Safety)
- [ ] **RC Loss:** action = RTL or Land (never "Disabled"). Set the timeout.
- [ ] **Data Link / GCS Loss:** action set (RTL/Land) with timeout.
- [ ] **Low Battery:** actions per section D.
- [ ] **Geofence:** enable; set **max altitude** and **max horizontal distance**;
      breach action = RTL or Loiter. Use conservative values for testing
      (e.g., 3 m alt, 5 m radius indoors/early).
- [ ] **RTL settings:** sane return altitude and a valid home/launch point.
- [ ] **Offboard Loss failsafe:** action when the companion (Thor) setpoint
      stream stops — set to **Hold/Loiter** or **Land**. This is the safety net
      if the brain crashes mid-flight.
- [ ] **Position-loss / EKF failsafe** behavior reviewed (what it does without GPS).

## F. Companion-computer link (Jetson Thor)
- [ ] **TELEM2** (or USB) configured for MAVLink to the Thor at the right baud
      (e.g., 921600); `MAV_1_CONFIG` / serial params set.
- [ ] (If using ROS 2) **uXRCE-DDS / microRTPS** bridge running and topics visible.
- [ ] From the Thor, `python3 src/drone_control.py` connects and streams telemetry
      (**props off**).
- [ ] Confirm the **`flight_authorized()` interlock** (arm switch / RC channel) reads
      correctly — software alone must NOT be able to arm.

## G. Bench tests (props OFF)
- [ ] Arm/disarm from the RC switch.
- [ ] **Motor test** in QGC (Vehicle Setup → Motors): each motor spins, correct
      position, correct direction; props mounted correct orientation afterward.
- [ ] ESC calibration if motors don't start smoothly.
- [ ] Trigger each failsafe deliberately (turn off TX, pull the data link) and
      confirm PX4 reacts as configured.

## H. First flights (props ON)
- [ ] Open area, away from people; obey local regulations / registration.
- [ ] **Manual hover** on the RC transmitter first — confirm stable, trims good.
- [ ] Only then test **Offboard** setpoints from the Thor, low and slow, with a
      finger on the **kill switch** and the geofence tight.
- [ ] Verify Offboard-loss failsafe live: stop the Thor's setpoint stream and
      confirm the drone holds/lands instead of flying away.

---

## Conservative starting parameters (tighten or loosen with experience)

| Setting | Test value | Notes |
|---------|-----------|-------|
| Geofence max altitude | 3 m | matches `MAX_ALT_M` in `drone_control.py` |
| Geofence max distance | 5 m | matches `MAX_RANGE_M` |
| Low-batt RTL | ~20% | land by ~10% |
| RC loss action | RTL | Land if no reliable home/GPS |
| Offboard loss action | Hold/Land | the brain-crash safety net |
| RTL return altitude | clear of obstacles | site-dependent |

---

## Golden rules (repeat of [safety.md](safety.md))
- The **LLM never flies the drone** — it sends intents; PX4 flies.
- A **human-held RC transmitter** with a kill switch is live for every flight.
- **`flight_authorized()`** (physical interlock) gates takeoff; default-deny.
- All new code/configs are validated **props off** first.
