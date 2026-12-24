import time
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


class FaceTracker:
    def __init__(self, model_path: str = "assets/face_landmarker.task", max_num_faces: int = 1):
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.FaceLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_faces=max_num_faces,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
        self._start_time_ms = int(time.perf_counter() * 1000)

    def process(self, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = int(time.perf_counter() * 1000) - self._start_time_ms
        return self.landmarker.detect_for_video(mp_image, timestamp_ms)

    def extract_parameters(self, results, mouth_gain: float = 1.6, mouth_deadzone: float = 0.03):
        """Mengambil parameter mata, mulut, dan rotasi kepala (yaw, pitch, roll)."""
        if not results.face_blendshapes or not results.facial_transformation_matrixes:
            return None

        # 1. Blendshapes untuk mata & mulut
        blendshapes = {b.category_name: b.score for b in results.face_blendshapes[0]}
        eye_open_l = 1.0 - blendshapes.get("eyeBlinkLeft", 0.0)
        eye_open_r = 1.0 - blendshapes.get("eyeBlinkRight", 0.0)
        raw_jaw = blendshapes.get("jawOpen", 0.0)

        # 2. Tambahan rasio bukaan bibir dari landmark (bibir atas 13 & bibir bawah 14)
        lip_ratio = 0.0
        if results.face_landmarks:
            lm = results.face_landmarks[0]
            # Jarak vertikal bibir dalam (13 & 14) dibagi tinggi wajah (dahi 10 & dagu 152)
            lip_dist = abs(lm[14].y - lm[13].y)
            face_height = max(1e-6, abs(lm[152].y - lm[10].y))
            lip_ratio = (lip_dist / face_height) * 4.5  # Skala mendekati 0.0 - 1.0

        # Ambil nilai terbesar antara jawOpen dan rasio bibir, lalu terapkan deadzone & kurva responsif
        raw_mouth = max(raw_jaw, lip_ratio)
        adjusted = max(0.0, raw_mouth - mouth_deadzone) / (1.0 - mouth_deadzone)
        mouth_open = float(np.clip((adjusted ** 0.65) * mouth_gain, 0.0, 1.0))

        # 3. Matriks transformasi 4x4 untuk rotasi kepala (dalam derajat)
        mat = np.array(results.facial_transformation_matrixes[0], dtype=np.float64).reshape(4, 4)
        rot = mat[:3, :3]
        pitch = np.degrees(np.arcsin(np.clip(-rot[2, 1], -1.0, 1.0)))
        yaw = np.degrees(np.arctan2(rot[2, 0], rot[2, 2]))
        roll = np.degrees(np.arctan2(rot[0, 1], rot[1, 1]))

        return {
            "eye_open_left": eye_open_l,
            "eye_open_right": eye_open_r,
            "mouth_open": mouth_open,
            "yaw": yaw,
            "pitch": pitch,
            "roll": roll,
        }


    def draw_landmarks(self, frame_bgr, results):
        if results.face_landmarks:
            h, w, _ = frame_bgr.shape
            for face in results.face_landmarks:
                for lm in face:
                    x, y = int(lm.x * w), int(lm.y * h)
                    cv2.circle(frame_bgr, (x, y), 1, (0, 255, 0), -1)
        return frame_bgr

    def close(self):
        self.landmarker.close()
