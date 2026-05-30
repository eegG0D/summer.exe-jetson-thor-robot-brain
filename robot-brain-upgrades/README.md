# Robot Brain Upgrades

Hardware upgrades that give the [Jetson Thor robot brain](../jetson-thor-robot-brain/README.md) real senses and a real body: stereo vision, a far‑field microphone array, articulated limbs, an aerial platform, and a self‑balancing ground base.

Each guide explains **what the part is, why you'd pick it, how it wires to the Thor, the driver/SDK setup, and how it plugs into the brain's perceive‑think‑act loop** (the tool‑calling and ROS 2 patterns from the base guides).

---

## The upgrade set

| # | Upgrade | Part | ~Cost | Adds |
|---|---------|------|-------|------|
| 01 | [Vision](01-vision-zed-2i.md) | ZED 2i Stereo Camera | CA$724 | 3D depth, obstacle/people detection, visual SLAM |
| 02 | [Hearing](02-audio-respeaker.md) | ReSpeaker Mic Array v2.0 (XMOS XVF‑3000) | ~US$70 | Far‑field voice, beamforming, AEC, sound direction |
| 03 | [Limbs](03-limbs-servos.md) | X08H V6.0 Metal Gear Micro Servo (2.8 kgf·cm, 0.09 s) | ~US$10 each | Articulated joints, pan/tilt, grippers |
| 04 | [Air mobility](04-mobility-px4-x500.md) | PX4 Development Kit — X500 v2 | $532.99 | Autonomous flight, PX4 + MAVLink, aerial perception |
| 05 | [Ground mobility](05-self-balancing-base.md) | Self‑balancing base (built from parts) | varies | Two‑wheel balancing locomotion |

---

## How upgrades map to the brain

```
                 ┌──────────────── Jetson Thor (the brain) ───────────────┐
   SENSE         │                                                         │   ACT
                 │                                                         │
  ZED 2i ───USB3─┤ depth + detections ─▶ perception ─▶ prompt context     │
                 │                                          │              │
  ReSpeaker ─USB─┤ clean voice + DOA ─▶ STT ──────────────▶ LLM ──tool────┤── servos (limbs)
                 │                                          │   calls      │── PX4/MAVLink (flight)
                 │                       speech ◀── TTS ◀───┘              │── base controller (balance)
                 └─────────────────────────────────────────────────────────┘
```

- **Sensors** feed the brain's *perception* path: their output becomes either a tool the model can call (`look()`, `where_is_sound()`) or context injected into the prompt each turn. See base guide [08 — ROS 2 Integration](../jetson-thor-robot-brain/08-ros2-integration.md).
- **Actuators** are driven by the brain's *tool calls*, always behind code‑level safety clamps. See base guide [07 — Tool Calling & Motion](../jetson-thor-robot-brain/07-tool-calling-motion.md).

---

## Read this first

- [Planning & Bill of Materials](reference/planning-bom.md) — power budget, ports, weight, what to buy together
- [Safety across upgrades](reference/safety.md) — props, servos, balancing, and the e‑stop discipline that ties them together

> These guides assume you've built the base brain. If not, start at [../jetson-thor-robot-brain/README.md](../jetson-thor-robot-brain/README.md).

---

## Suggested order to add them

1. **ReSpeaker (02)** — biggest quality‑of‑life win; fixes far‑field voice and echo immediately.
2. **ZED 2i (01)** — gives the brain real spatial awareness; enables safe autonomy.
3. **Servos (03)** — add expressive/functional limbs once perception works.
4. **Mobility (04 air / 05 ground)** — the highest‑risk upgrades; do last, after sensing + safety are solid.

Each builds on the perception and safety foundations of the one before it.
