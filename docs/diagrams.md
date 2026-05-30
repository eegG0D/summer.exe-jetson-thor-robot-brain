# Diagrams (Mermaid)

GitHub renders Mermaid in Markdown automatically. These mirror the ASCII
diagrams in the guides, in a form you can render, edit, and embed.

---

## System architecture

```mermaid
flowchart LR
    subgraph THOR["NVIDIA Jetson AGX Thor"]
        direction LR
        subgraph SENSE["Sense"]
            MIC["ReSpeaker mic array\nbeamforming + AEC + DOA"]
            CAM["ZED 2i stereo camera\ndepth + objects"]
        end
        STT["STT\nfaster-whisper + VAD"]
        LLM["LLM server\nvLLM / TensorRT-LLM\nAPI-key secured"]
        ORCH["Orchestrator\nstream + sentence chunk"]
        TTS["TTS\nPiper / Riva"]
        subgraph ACT["Act (tool calls, clamped)"]
            SERVO["Servos / limbs\nPCA9685"]
            FLIGHT["PX4 flight\nMAVLink"]
            BASE["Self-balancing base\nMCU"]
        end
    end
    SPK(["Speaker"])

    MIC --> STT --> ORCH
    CAM --> ORCH
    ORCH --> LLM
    LLM -- tokens --> ORCH
    ORCH --> TTS --> SPK
    LLM -- tool calls --> SERVO
    LLM -- tool calls --> FLIGHT
    LLM -- tool calls --> BASE
```

---

## Live streaming pipeline (why it feels instant)

```mermaid
sequenceDiagram
    participant U as User
    participant E as Ears (STT)
    participant B as Brain (LLM)
    participant C as Chunker
    participant M as Mouth (TTS)
    U->>E: speaks
    E->>B: transcript
    loop token stream
        B->>C: token delta
        C->>M: full sentence
        M-->>U: speaks sentence (while B keeps generating)
    end
    Note over U,M: First spoken word in well under a second
```

---

## Safety: three independent layers

```mermaid
flowchart TD
    LLM["LLM proposes an action\n(can hallucinate)"]
    CODE["Code layer\nclamps · validates · sensor gating · allow-list"]
    RT["Real-time controller\nPX4 / balance MCU / PCA9685\n+ watchdog + tilt/geofence"]
    HW["Hardware E-STOP\ncuts actuator power, no software in path"]
    ACT(["Actuator moves"])

    LLM -->|tool call| CODE
    CODE -->|bounded command| RT
    RT -->|drive| ACT
    HW -. cuts power .-> ACT

    CODE -. refuse .-> X1["blocked"]
    RT -. watchdog stop .-> X2["safe state"]
```

---

## Power tree

```mermaid
flowchart TD
    BATT["Main battery\n+ BMS + main fuse + E-STOP"]
    THOR_R["DC-DC 19V\nclean rail"]
    SERVO_R["BEC 5-6V\nservo rail"]
    DRIVE_R["motor voltage\ndrive rail"]
    MCU_R["DC-DC 5V\nMCU rail"]
    FC_R["FC power module"]

    BATT --> THOR_R --> THOR["Jetson Thor"]
    BATT --> SERVO_R --> PCA["PCA9685 V+"] --> SV["X08H servos"]
    BATT --> DRIVE_R --> MD["motor driver / ESC"] --> MOT["drive motors"]
    BATT --> MCU_R --> MCU["balance MCU"]
    BATT --> FC_R --> FC["PX4 flight controller"]

    THOR -. USB3 .-> ZED["ZED 2i"]
    THOR -. USB .-> RSP["ReSpeaker"]
    THOR -. I2C+3V3 .-> PCA
    THOR -. UART .-> FC
    THOR -. serial .-> MCU

    GND{{"COMMON GROUND\nall boards tied together"}}
    THOR --- GND
    PCA --- GND
    MD --- GND
    MCU --- GND
```

---

## Build / dependency order

```mermaid
flowchart LR
    A["Brain text mode\nLLM + TTS + orchestrator"] --> B["Voice mode\n+ STT"]
    B --> C["ReSpeaker\nfar-field + AEC"]
    C --> D["ZED 2i\nspatial awareness + gating"]
    D --> E["Servos\nneck / gripper"]
    E --> F["TensorRT-LLM\nlatency"]
    F --> G{"Mobility\n(highest risk, last)"}
    G --> H["Drone (PX4)"]
    G --> I["Self-balancing base"]
```
