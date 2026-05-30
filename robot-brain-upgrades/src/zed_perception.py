#!/usr/bin/env python3
"""ZED 2i stereo camera -> structured scene summary for the robot brain.

Turns depth + object detection into a compact text description the LLM can
reason about, plus a nearest-distance query for motion safety gating.

Setup:
    Install the ZED SDK matching your JetPack, then the Python API:
        python3 /usr/local/zed/get_python_api.py
    Connect the camera to a USB 3.x port (verify with `lsusb -t` -> 5000M).

Run standalone to print a live scene summary:
    python3 zed_perception.py
"""
import math
import threading
import time

try:
    import pyzed.sl as sl
except ImportError as e:  # pragma: no cover - hardware/SDK dependent
    raise SystemExit(
        "pyzed not found. Install the ZED SDK and run "
        "`python3 /usr/local/zed/get_python_api.py`."
    ) from e


class ZedPerception:
    """Background-threaded ZED perception with a text-summary interface."""

    def __init__(self, resolution="HD720", depth_mode="NEURAL"):
        self.zed = sl.Camera()

        init = sl.InitParameters(
            depth_mode=getattr(sl.DEPTH_MODE, depth_mode),
            coordinate_units=sl.UNIT.METER,
            camera_resolution=getattr(sl.RESOLUTION, resolution),
            coordinate_system=sl.COORDINATE_SYSTEM.RIGHT_HANDED_Z_UP_X_FWD,
        )
        status = self.zed.open(init)
        if status != sl.ERROR_CODE.SUCCESS:
            raise RuntimeError(f"ZED open failed: {status}")

        # Positional tracking is required for object detection.
        self.zed.enable_positional_tracking(sl.PositionalTrackingParameters())

        od_params = sl.ObjectDetectionParameters()
        od_params.enable_tracking = True
        od_params.detection_model = (
            sl.OBJECT_DETECTION_MODEL.MULTI_CLASS_BOX_FAST
        )
        if self.zed.enable_object_detection(od_params) != sl.ERROR_CODE.SUCCESS:
            raise RuntimeError("ZED object detection failed to enable")

        self._objects = sl.Objects()
        self._lock = threading.Lock()
        self._latest = "scene not yet analyzed"
        self._healthy = True

        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ #
    def _loop(self):
        runtime = sl.RuntimeParameters()
        od_runtime = sl.ObjectDetectionRuntimeParameters()
        od_runtime.detection_confidence_threshold = 40

        while not self._stop.is_set():
            if self.zed.grab(runtime) != sl.ERROR_CODE.SUCCESS:
                with self._lock:
                    self._healthy = False
                time.sleep(0.05)
                continue
            self.zed.retrieve_objects(self._objects, od_runtime)
            summary = self._summarize(self._objects)
            with self._lock:
                self._latest = summary
                self._healthy = True

    @staticmethod
    def _summarize(objects) -> str:
        if not objects.object_list:
            return "no objects detected; path appears clear"
        parts = []
        for o in objects.object_list:
            # Z_UP_X_FWD frame: x = forward, y = left, z = up.
            x, y, _z = o.position
            dist = math.hypot(x, y)
            if y > 0.2:
                side = "to the left"
            elif y < -0.2:
                side = "to the right"
            else:
                side = "ahead"
            parts.append(f"{o.label} {dist:.1f} m {side}")
        return "; ".join(parts)

    # ------------------------------------------------------------------ #
    def describe(self) -> str:
        """Human-readable summary of the current scene."""
        with self._lock:
            return self._latest

    def nearest_distance(self) -> float:
        """Distance (m) to the closest detected object; inf if none."""
        with self._lock:
            dists = [
                math.hypot(o.position[0], o.position[1])
                for o in self._objects.object_list
            ]
        return min(dists) if dists else float("inf")

    def is_healthy(self) -> bool:
        """False if the camera is failing to grab frames (fail safe!)."""
        with self._lock:
            return self._healthy

    def close(self):
        self._stop.set()
        self._thread.join(timeout=2.0)
        self.zed.close()


if __name__ == "__main__":
    vision = ZedPerception()
    print("ZED perception running. Ctrl+C to quit.")
    try:
        while True:
            print(f"[{vision.nearest_distance():.2f} m] {vision.describe()}")
            time.sleep(1.0)
    except KeyboardInterrupt:
        vision.close()
        print("\nStopped.")
