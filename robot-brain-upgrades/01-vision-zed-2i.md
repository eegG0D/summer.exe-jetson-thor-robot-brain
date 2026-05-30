# 01 — Vision: ZED 2i Stereo Camera

**Part:** Stereolabs ZED 2i Stereo Camera · ~CA$724
**Adds:** 3D depth perception, spatial mapping, object/person detection, visual‑inertial odometry (the robot knows where things are *and* where it is).

---

## What it is and why it

The ZED 2i is a **stereo camera**: two lenses a fixed distance apart, like eyes. By comparing the two images, its SDK computes a **depth map** — distance to every pixel — entirely on the Jetson's GPU. It also has a built‑in **IMU, barometer, and magnetometer**, so it does visual‑inertial odometry (tracks its own motion) and can build a 3D map.

For a robot brain this is the difference between "I see a blurry shape" and "there is a person 1.4 m ahead, slightly left, and a wall 0.6 m to my right." That spatial grounding is what makes autonomy and natural conversation about the environment possible.

Why the 2i specifically:
- **Depth without extra sensors** — no separate LIDAR needed for many tasks.
- **IP66‑rated, sealed** — suitable for a real robot, not just a desk.
- **Polarizing/wide lens options**, good outdoor range (up to ~20 m).
- **Native Jetson support** — the SDK is built for and GPU‑accelerated on Jetson/Thor.

Alternatives worth knowing: ZED Mini (smaller, shorter baseline = closer range), Intel RealSense (cheaper, shorter range, different SDK), a 2D camera + monocular depth model (cheapest, least accurate).

---

## Connection & power

- **Interface:** USB 3.0 (Type‑C on the camera). Use the supplied USB 3 cable — a USB 2 port or cable kills depth performance.
- Plug into a **USB 3.x port on the Thor**. Confirm the port is blue/SS (SuperSpeed).
- Powered over USB; no separate supply.
- Mount it rigidly at "head" height, lenses level. The IMU calibration assumes a stable mount — a wobbly mount degrades tracking.

```bash
lsusb | grep -i stereolabs        # confirm enumeration
# verify it negotiated USB3, not USB2:
lsusb -t                          # look for 5000M next to the ZED
```

---

## Install the ZED SDK

Install the ZED SDK build that matches your JetPack/CUDA. From the Stereolabs site, download the Jetson installer for your JetPack version, then:

```bash
chmod +x ZED_SDK_Tegra_*.run
./ZED_SDK_Tegra_*.run            # follow prompts; installs CUDA-accelerated libs + tools

# Python bindings
python3 -m pip install cython numpy
python3 /usr/local/zed/get_python_api.py
```

Verify with the bundled tools:

```bash
/usr/local/zed/tools/ZED_Explorer        # live video + depth
/usr/local/zed/tools/ZED_Depth_Viewer    # depth map / point cloud
```

---

## Minimal depth + detection node

The brain doesn't need raw images — it needs a **text summary** of what's around. This node turns the ZED's depth + object detection into a compact description the LLM can reason about.

`zed_perception.py`:

```python
"""ZED 2i -> structured scene summary for the robot brain."""
import math
import threading
import pyzed.sl as sl

class ZedPerception:
    def __init__(self):
        self.zed = sl.Camera()
        init = sl.InitParameters(
            depth_mode=sl.DEPTH_MODE.NEURAL,        # GPU neural depth, accurate
            coordinate_units=sl.UNIT.METER,
            camera_resolution=sl.RESOLUTION.HD720,  # 720p is plenty + fast
        )
        if self.zed.open(init) != sl.ERROR_CODE.SUCCESS:
            raise RuntimeError("ZED open failed")

        # enable object detection (people, vehicles, etc.)
        self.zed.enable_positional_tracking(sl.PositionalTrackingParameters())
        od = sl.ObjectDetectionParameters()
        od.enable_tracking = True
        self.zed.enable_object_detection(od)

        self._objects = sl.Objects()
        self._lock = threading.Lock()
        self._latest = "scene not yet analyzed"
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        rt = sl.RuntimeParameters()
        while True:
            if self.zed.grab(rt) != sl.ERROR_CODE.SUCCESS:
                continue
            self.zed.retrieve_objects(self._objects,
                                      sl.ObjectDetectionRuntimeParameters())
            with self._lock:
                self._latest = self._summarize(self._objects)

    def _summarize(self, objects):
        if not objects.object_list:
            return "no objects detected; path appears clear"
        parts = []
        for o in objects.object_list:
            x, y, z = o.position                    # meters, camera frame
            dist = math.sqrt(x*x + z*z)
            side = "left" if x < -0.2 else "right" if x > 0.2 else "ahead"
            parts.append(f"{o.label} {dist:.1f} m {side}")
        return "; ".join(parts)

    def describe(self) -> str:
        with self._lock:
            return self._latest

    def nearest_distance(self) -> float:
        with self._lock:
            ds = [math.hypot(o.position[0], o.position[2])
                  for o in self._objects.object_list]
            return min(ds) if ds else float("inf")
```

---

## Wiring it into the brain

Two integration patterns (from base guide 07/08):

**(a) As a tool the model can call** — add to `robot_actions.py`:

```python
from zed_perception import ZedPerception
_vision = ZedPerception()

def look():
    """Describe what the robot currently sees."""
    return _vision.describe()

ACTIONS["look"] = look
TOOLS.append({"type": "function", "function": {
    "name": "look",
    "description": "Look around and describe nearby objects and distances.",
    "parameters": {"type": "object", "properties": {}}}})
```

Now the model can decide to "look" when a user asks "what's in front of you?"

**(b) Proactively in the prompt** — inject the scene each turn so the brain always reasons with current surroundings:

```python
history.append({"role": "system",
                "content": f"[vision] {_vision.describe()}"})
```

**(c) As a safety gate** — block motion toward obstacles regardless of what the model wants:

```python
def move_forward(distance_m, speed=0.2):
    if _vision.nearest_distance() < 0.5:
        return "blocked: obstacle within 0.5 m"
    ...
```

---

## Going further

- **Spatial mapping / SLAM:** enable `enable_spatial_mapping` to build a 3D mesh the robot can navigate and remember.
- **Body tracking:** the SDK can track human skeletons — useful for following/interacting with people.
- **Feed images to a VLM:** for richer understanding, send a frame to a vision‑language model and let it caption the scene in natural language (more flexible than fixed object classes, slower).
- **Fuse with ROS 2:** Stereolabs ships a `zed_ros2_wrapper` that publishes depth, point clouds, odometry, and detections as ROS topics — drop‑in for the [ROS bridge](../jetson-thor-robot-brain/08-ros2-integration.md).

---

## Gotchas

- **USB2 = no depth.** Always confirm USB3 negotiation (`lsusb -t` → 5000M).
- **Depth modes trade speed for accuracy:** `NEURAL` is best/heaviest, `PERFORMANCE` is fastest. Pick per your latency budget — depth runs on the same GPU as the LLM, so watch `jtop`.
- **Minimum range** ~0.3 m; very close objects read as no‑depth. Mount with that in mind.
- **GPU contention:** ZED neural depth + an LLM both want the GPU. Use HD720, `PERFORMANCE`/`NEURAL_LIGHT` depth, or run perception at a lower frame rate if the LLM slows down.

Next: [02 — Hearing (ReSpeaker)](02-audio-respeaker.md).
