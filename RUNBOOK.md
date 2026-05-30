# First Power-On Runbook

One page to bring the robot up safely from cold. Print it. Work top to bottom.
Don't skip the safety gate. Full detail is in the guides; this is the checklist.

> Legend:  ☐ do it   ⚠ stop if this fails   🔌 power/wiring   🧠 brain   🤖 motion

---

## 0. Before applying power  🔌
- ☐ Battery charged; BMS + main fuse in place; no damaged cells.
- ☐ Common ground verified across Thor, PCA9685, motor driver, MCU.
- ⚠ Servos/motors on their **own** rails — NOT the Thor's 5 V.
- ☐ **Hardware E-STOP** wired to cut motor/servo power; test it physically.
- ☐ (Drone) props **OFF**; RC transmitter charged and bound.
- ☐ Cables strain-relieved; nothing can snag when it moves.

## 1. Power on the computer  🧠
- ☐ Power the Thor's clean rail. Wait for boot.
- ☐ `nvpmodel -m 0 && sudo jetson_clocks` (or confirm `jetson-perf.service` ran).
- ☐ Open `jtop` in a spare terminal — watch temp/GPU/RAM.

## 2. Bring up the brain  🧠
- ☐ `systemctl status robot-llm.service` → active. (Else `journalctl -u robot-llm -f`.)
- ☐ Auth check (expect 401 then JSON):
  ```
  curl -s localhost:8000/v1/models                                   # 401
  curl -s localhost:8000/v1/models -H "Authorization: Bearer $ROBOT_LLM_KEY"
  ```
- ☐ `systemctl status robot-brain.service` (or `-upgraded`) → active.
- ⚠ If it crash-loops: the LLM wasn't ready — confirm the readiness probe.

## 3. Verify the senses (no motion yet)  🧠
- ☐ Speaker: robot greets you / `echo hi | piper ... | aplay`.
- ☐ Mic: speak — transcript appears (voice mode) or `python3 robot_ears.py`.
- ☐ ZED: `python3 src/zed_perception.py` → scene summary, `lsusb -t` shows 5000M.
- ☐ ReSpeaker: `python3 src/respeaker_doa.py` → angle changes when you move.
- ☐ `python3 src/robot_upgrades.py` → lists which tools registered.

## 4. Safety gate — DO NOT pass until all true  ⚠🤖
- ☐ E-STOP tested and within reach.
- ☐ Code clamps active (spot-check: ask the robot to move 99 m → it refuses/clamps).
- ☐ Vision gate live (block the camera → `move_forward` refuses).
- ☐ (Base) tilt cutoff + command watchdog confirmed on a stand.
- ☐ (Drone) `flight_authorized()` reads **disarmed** by default; RC override live;
      QGC failsafes set (see `reference/qgc-failsafe-checklist.md`).
- ☐ First motion will be **tethered / wheels-up / props-off**.

## 5. First motion (low and slow)  🤖
- ☐ Servos: `python3 src/robot_limbs.py` (neck sweep) — power on, watch for buzz.
- ☐ Base (on a stand): `python3 src/balance_base.py` — gentle nudge; verify stop.
- ☐ Drone (props OFF): `python3 src/drone_control.py` — MAVLink link + telemetry.
- ☐ Then let the brain drive it: give a spoken command, watch it act safely.

## 6. Live conversation loop  🧠🤖
- ☐ Talk to it; confirm it starts speaking the first sentence fast (<~0.7 s).
- ☐ Ask it to look / face you / move a little — confirm tools fire and clamp.
- ☐ Watch `jtop`: if vision starves the LLM, drop ZED depth mode/FPS.

---

## Shutdown  🔌
- ☐ E-STOP or stop command first (motion halted).
- ☐ `sudo systemctl stop robot-brain robot-llm` (graceful).
- ☐ Power down motor/servo rails, then the Thor.
- ☐ (Drone) disarm, power off FC, then the companion computer.

## If something's wrong
- Bisect: `curl` the LLM → Piper alone → `robot_ears.py` alone → text mode → add motion.
- See `jetson-thor-robot-brain/12-troubleshooting.md`.

## Emergency
- **Hit the hardware E-STOP.** It cuts actuator power with no software in the path.
- (Drone) **RC kill switch** — always live in a human's hands during flight.
