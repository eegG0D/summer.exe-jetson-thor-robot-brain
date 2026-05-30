# Reference — Planning & Bill of Materials

Plan the whole robot before buying: ports, power, and weight are where integrations fail.

---

## Bill of materials (the upgrade set)

| Item | Part | ~Cost | Interface to Thor |
|------|------|-------|-------------------|
| Brain | Jetson AGX Thor (from base guide) | — | — |
| Vision | ZED 2i Stereo Camera | CA$724 | USB 3.x |
| Hearing | ReSpeaker Mic Array v2.0 (XVF‑3000) | ~US$70 | USB (UAC + control) |
| Limbs | X08H V6.0 micro servos ×N | ~US$10 ea | via PCA9685 over I²C |
| Servo driver | PCA9685 16‑ch board | ~US$5 | I²C |
| Air base | PX4 Dev Kit X500 v2 | $532.99 | UART/USB/UDP (MAVLink) |
| Ground base | Self‑balancing base (parts) | varies | serial/CAN to balance MCU |
| Speaker | Wired/USB speaker (for TTS) | ~US$15 | USB / 3.5 mm |

Buy together with the rest of the robot: a servo power supply/BEC, regulators for the Thor rail, a battery + BMS, and connectors/fuses.

---

## Port budget (Thor I/O)

Count your ports before committing:

| Peripheral | Needs |
|------------|-------|
| ZED 2i | 1× **USB 3** port (SuperSpeed — verify with `lsusb -t`) |
| ReSpeaker | 1× USB (2.0 fine) |
| Speaker | 1× USB or 3.5 mm |
| PCA9685 (servos) | I²C bus (SDA/SCL pins) — many servos share one |
| Flight controller | 1× UART **or** USB **or** Ethernet |
| Balance MCU | 1× UART/USB **or** CAN |

If you run out of USB, add a **powered USB 3 hub** — but keep the ZED on a direct USB 3 port for full depth bandwidth.

---

## Power tree (the part people get wrong)

Each subsystem wants different voltage and current, and motors/servos create spikes that crash computers if they share a rail. Design separate, regulated rails from one battery:

```
        Battery (e.g., 6S LiPo / Li-ion pack) + BMS + main fuse
           │
   ┌───────┼─────────────┬──────────────────┬───────────────┐
   ▼       ▼             ▼                  ▼               ▼
 Thor    Servo PSU    Drive motors /     Balance MCU      USB peripherals
 rail    5–6V BEC     ESCs (motor V)     5V                (from Thor)
(clean,  (per servo                                        ZED/ReSpeaker
 regulated) stall sum)                                     /speaker
   │
   └─ ZED + ReSpeaker draw from Thor's USB (within hub/host limits)
```

Rules:
- **Computer gets its own clean, regulated rail.** Never share with motors/servos.
- **Common ground** across everything, or signals won't be understood.
- **Size each rail to peak (stall) current**, not average — add margin.
- **Fuse** each branch; add a **BMS** for Li‑ion/LiPo.
- **Main power kill / e‑stop** that cuts motor power (see [safety.md](safety.md)).

### Rough current planning
- **Thor:** budget generously (tens of watts under full GPU+inference load) — its regulator must hold up during LLM bursts.
- **Servos:** ~0.5–1 A each under load; sum them for the BEC rating.
- **Drive motors:** the biggest draw; per ESC/motor spec, can be many amps.
- **ZED + ReSpeaker:** standard USB budgets (~0.5–0.9 A each).

---

## Weight & placement

Weight matters most for the **air** and **balancing** bases.

- **Drone (X500):** Thor + ZED are heavy payload. Check thrust margin and resulting flight time; mount heavy items near the center, on vibration dampers.
- **Balancing base:** mount the battery (heaviest item) near the wheel axle; tune center‑of‑mass height (see [05](../05-self-balancing-base.md)).
- **Cameras/mics:** ZED at "head" height, level; ReSpeaker flat and unobstructed.
- **Cable strain relief:** moving robots flex cables — secure USB/serial so they don't unseat mid‑operation.

---

## Compute/thermal budget

The Thor's GPU is shared by everything heavy:

- **LLM** (inference) — the big consumer.
- **ZED neural depth** — also GPU‑hungry; competes with the LLM.
- **STT (whisper)** — GPU.

Plan for contention: run ZED depth at HD720 / a lighter depth mode or reduced FPS, keep the LLM small (FP8), and **watch `jtop`**. If perception starves the LLM (or vice versa), lower the perception load first. See base guide [11 — Latency Tuning](../../jetson-thor-robot-brain/11-latency-tuning.md).

---

## Build order recommendation

1. Brain + ReSpeaker + speaker (talks and hears well).
2. + ZED (sees and is spatially aware).
3. + servos (a neck to look around / face the speaker).
4. + ground base **or** air base (mobility — highest risk, last).

Get sensing and safety solid before anything moves under its own power.
