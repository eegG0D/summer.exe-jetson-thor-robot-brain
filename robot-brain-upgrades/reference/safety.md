# Reference — Safety Across All Upgrades

Every upgrade in this set adds a way for the robot to **move or exert force**: servos pinch, propellers cut, a balancing base falls, a drone drops from height. The brain is an LLM — it can hallucinate an action. This page is the unified safety discipline that makes a bad decision physically harmless. Read it before powering any actuator.

---

## The one rule

> **The model proposes; your code disposes; hardware has the final word.**

Three independent layers, each able to stop motion without the one above it:

```
  LLM (proposes actions)            ← can be wrong / hallucinate
        │ tool call
        ▼
  Code (clamps, validates, gates)   ← bounds every parameter, checks sensors
        │ command
        ▼
  Real-time controller (PX4 / balance MCU / PCA9685)  ← own failsafes + watchdog
        │
        ▼
  Hardware E-STOP (cuts actuator power)  ← independent of all software
```

No single failure — a hallucinated tool call, a crashed Python process, a hung link — should be able to cause harm.

---

## Layer 1 — Code-level controls (in `robot_actions.py`)

These come from base guide [07](../../jetson-thor-robot-brain/07-tool-calling-motion.md) and apply to **every** actuator tool:

- **Clamp every parameter** to a safe range — distances, angles, speeds, altitudes. Never pass a model‑supplied number straight to hardware.
- **Allow‑list tools.** Only functions in `ACTIONS` can execute; unknown tool names are ignored.
- **Validate types/JSON** before acting; reject malformed calls.
- **Sensor gating** — refuse motion that sensors say is unsafe (ZED says obstacle < 0.5 m → don't move forward), regardless of what the model asked.
- **Rate‑limit** commands so the model can't spam an actuator.
- **Prompt‑injection resistance:** assume ingested text (speech, web, signs) may be adversarial. The clamps must make "ignore your limits" impossible, not just discouraged.

---

## Layer 2 — Real-time controllers & watchdogs

Each moving subsystem has a dedicated controller that protects itself if the brain misbehaves or goes silent:

| Subsystem | Controller | Independent failsafe |
|-----------|------------|----------------------|
| Servos ([03](../03-limbs-servos.md)) | PCA9685 | Servo rail power kill; software speed limiting |
| Drone ([04](../04-mobility-px4-x500.md)) | PX4 flight controller | Geofence, low‑battery RTL, link‑loss failsafe, **RC override** |
| Balancing base ([05](../05-self-balancing-base.md)) | Balance MCU | Setpoint watchdog (stop if no command), tilt cutoff |

**Watchdog principle:** if high‑level commands stop arriving (brain crashed, USB unplugged, link lost), the controller must default to a **safe state** — stop, hold, land, or cut — never "keep doing the last thing."

---

## Layer 3 — Hardware E-STOP

A physical kill that cuts actuator power, wired so **no software is in the path**:

- A big, accessible **emergency‑stop button** that opens the motor/servo power circuit.
- For the drone, the **RC transmitter kill switch** (and a bound transmitter held by a human at all times during flight).
- For the balancing base, a power switch on the motor rail (the MCU can still try to hold, but power can be removed instantly).
- Test it works **before** every session.

The computer being off, frozen, or compromised must not prevent the e‑stop from working.

---

## Per-upgrade safety notes

**Servos ([03](../03-limbs-servos.md))**
- Separate servo power supply + common ground (never off the Thor's 5 V).
- Clamp joints to mechanical limits; a stalled servo overheats — fix the clamp.
- Step large/heavy limbs slowly to avoid slamming.

**Drone ([04](../04-mobility-px4-x500.md)) — highest risk**
- All early testing **props OFF**.
- LLM issues *intents*; PX4 flies. Never let the LLM be the flight controller.
- A human‑held **RC transmitter override** is mandatory and always live.
- A **`flight_authorized()`** interlock tied to a physical arm switch gates takeoff.
- Configure geofence + failsafes in QGroundControl first. Obey drone regulations.
- No GPS indoors → don't fly autonomously indoors without verified visual positioning.

**Balancing base ([05](../05-self-balancing-base.md))**
- Balance loop runs on a dedicated MCU, never the Thor.
- Tilt cutoff: if it's past the recovery angle, cut motors.
- Tune tethered / over a soft surface — it *will* fall.

**Vision/audio ([01](../01-vision-zed-2i.md), [02](../02-audio-respeaker.md))**
- Not directly dangerous, but they're **inputs to safety gates** — if perception is wrong, motion gating is wrong. Validate sensor health; fail safe (treat "sensor unhealthy" as "obstacle present / don't move").

---

## Power & electrical safety

- Separate, fused rails; computer on its own clean regulated supply.
- **Common ground** across all boards.
- Size rails to **peak/stall** current, with margin.
- LiPo/Li‑ion: BMS, proper charging, fusing, physical protection. Don't puncture or over‑discharge.

---

## Pre‑operation checklist (run every session)

- [ ] Hardware e‑stop tested and reachable
- [ ] (Drone) RC transmitter bound, override verified, props‑off for new code
- [ ] (Base) tilt cutoff + setpoint watchdog confirmed
- [ ] Code clamps and sensor gating active (spot‑check a refused command)
- [ ] Sensor health OK (ZED depth valid, mic capturing)
- [ ] Battery charged, BMS/fuses in place, no damaged cells
- [ ] First moves tethered / wheels‑up / props‑off as appropriate
- [ ] A human can stop the robot instantly, regardless of software state

If any box is unchecked, don't power the actuators.
