import time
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
        self.adaptive_enabled = False
        self.mouth_gain = 1.6
        self._calibrate_requested = False

        # Parameter Optimasi Performa (S-14)
        self.process_every_n = 1
        self.inference_scale = 1.0
        self.target_fps = 30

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
        frame_count = 0
        last_results = None
        last_raw_params = None
        last_face_detected = False

        try:
            while self._running:
                t0 = metrics.start_frame()
                ok, frame = cam.read()
                if not ok:
                    self.error_occurred.emit("Gagal membaca frame dari webcam.")
                    break

                frame = cv2.flip(frame, 1)
                frame_count += 1

                # Hitung rata-rata kecerahan gambar (0-255) secara ringan (sampling cepat)
                gray_small = cv2.cvtColor(frame[::8, ::8], cv2.COLOR_BGR2GRAY)
                brightness = float(np.mean(gray_small))

                should_infer = (frame_count % max(1, self.process_every_n)) == 0
                if should_infer:
                    if self.inference_scale < 0.99:
                        small_w = max(160, int(frame.shape[1] * self.inference_scale))
                        small_h = max(120, int(frame.shape[0] * self.inference_scale))
                        infer_frame = cv2.resize(frame, (small_w, small_h), interpolation=cv2.INTER_LINEAR)
                    else:
                        infer_frame = frame

                    last_results = tracker.process(infer_frame)
                    last_face_detected = bool(last_results.face_landmarks)

                    if last_face_detected:
                        last_raw_params = tracker.extract_parameters(last_results, mouth_gain=self.mouth_gain)
                    else:
                        last_raw_params = None

                if last_face_detected and last_results is not None:
                    tracker.draw_landmarks(frame, last_results)

                if self._calibrate_requested:
                    processor.calibrate_neutral()
                    self._calibrate_requested = False

                params = processor.process(
                    last_raw_params,
                    smooth_enabled=self.smooth_enabled,
                    adaptive_enabled=self.adaptive_enabled,
                )

                show_avatar = last_face_detected or any(abs(params[k]) > 0.01 for k in ("yaw", "pitch", "roll"))
                avatar_frame = avatar.render(params if show_avatar else None)

                metrics.end_frame(t0)

                stats = {
                    "fps": metrics.fps,
                    "latency_ms": metrics.latency_ms,
                    "cpu_percent": metrics.cpu_percent,
                    "brightness": brightness,
                    "eye_l": params["eye_open_left"],
                    "eye_r": params["eye_open_right"],
                    "mouth": params["mouth_open"],
                    "yaw": params["yaw"],
                    "pitch": params["pitch"],
                    "roll": params["roll"],
                }

                cam_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                avatar_rgb = cv2.cvtColor(avatar_frame, cv2.COLOR_BGR2RGB)
                self.frame_ready.emit(cam_rgb, avatar_rgb, stats, last_face_detected)

                if self.target_fps > 0:
                    frame_budget = 1.0 / self.target_fps
                    elapsed = time.perf_counter() - t0
                    remaining = frame_budget - elapsed
                    if remaining > 0:
                        time.sleep(remaining)
        finally:
            cam.release()
            tracker.close()
    