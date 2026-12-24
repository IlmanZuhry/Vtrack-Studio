from PySide6.QtCore import QThread, Signal
import cv2
import numpy as np

from camera import Camera
from tracker import FaceTracker
from metrics import Metrics
from avatar import AvatarRenderer
from smoothing import ParameterProcessor


class TrackingWorker(QThread):
    """Thread terpisah untuk kamera, inferensi MediaPipe, smoothing, dan render avatar."""
    frame_ready = Signal(object, object, dict, bool)  # cam_frame, avatar_frame, stats, face_detected
    error_occurred = Signal(str)

    def __init__(self, camera_index: int = 0):
        super().__init__()
        self.camera_index = camera_index
        self._running = False
        self.smooth_enabled = True
        self.mouth_gain = 1.6
        self._calibrate_requested = False

    def request_calibration(self):
        self._calibrate_requested = True

    def stop(self):
        self._running = False
        self.wait(2000)

    def run(self):
        cam = Camera(index=self.camera_index, width=640, height=480)
        tracker = FaceTracker(max_num_faces=1)
        metrics = Metrics()
        avatar = AvatarRenderer(width=520, height=520)
        processor = ParameterProcessor()

        self._running = True
        try:
            while self._running:
                t0 = metrics.start_frame()
                ok, frame = cam.read()
                if not ok:
                    self.error_occurred.emit("Gagal membaca frame dari webcam.")
                    break

                frame = cv2.flip(frame, 1)
                results = tracker.process(frame)
                face_detected = bool(results.face_landmarks)

                if face_detected:
                    tracker.draw_landmarks(frame, results)
                    raw_params = tracker.extract_parameters(results, mouth_gain=self.mouth_gain)
                else:
                    raw_params = None

                if self._calibrate_requested:
                    processor.calibrate_neutral()
                    self._calibrate_requested = False

                params = processor.process(raw_params, smooth_enabled=self.smooth_enabled)

                show_avatar = face_detected or any(abs(params[k]) > 0.01 for k in ("yaw", "pitch", "roll"))
                avatar_frame = avatar.render(params if show_avatar else None)

                metrics.end_frame(t0)

                stats = {
                    "fps": metrics.fps,
                    "latency_ms": metrics.latency_ms,
                    "cpu_percent": metrics.cpu_percent,
                    "eye_l": params["eye_open_left"],
                    "eye_r": params["eye_open_right"],
                    "mouth": params["mouth_open"],
                    "yaw": params["yaw"],
                    "pitch": params["pitch"],
                    "roll": params["roll"],
                }

                # Konversi BGR (OpenCV) ke RGB (Qt)
                cam_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                avatar_rgb = cv2.cvtColor(avatar_frame, cv2.COLOR_BGR2RGB)
                self.frame_ready.emit(cam_rgb, avatar_rgb, stats, face_detected)
        finally:
            cam.release()
            tracker.close()
