import cv2
import numpy as np


class AvatarRenderer:
    def __init__(self, width: int = 480, height: int = 480):
        self.width = width
        self.height = height
        self.cx = width // 2
        self.cy = height // 2

    def render(self, params: dict | None):
        # Background gelap polos agar kontras dan ringan
        canvas = np.full((self.height, self.width, 3), (28, 28, 34), dtype=np.uint8)

        # Nilai default (netral) jika wajah tidak terdeteksi
        if params is None:
            eye_l, eye_r = 1.0, 1.0
            mouth = 0.0
            yaw, pitch, roll = 0.0, 0.0, 0.0
            status = "NO FACE (Neutral)"
        else:
            eye_l = np.clip(params["eye_open_left"], 0.0, 1.0)
            eye_r = np.clip(params["eye_open_right"], 0.0, 1.0)
            mouth = np.clip(params["mouth_open"], 0.0, 1.0)
            yaw = np.clip(params["yaw"], -35.0, 35.0)
            pitch = np.clip(params["pitch"], -25.0, 25.0)
            roll = np.clip(params["roll"], -30.0, 30.0)
            status = "TRACKING"

        # Geser posisi wajah berdasarkan yaw (kiri/kanan) dan pitch (atas/bawah)
        offset_x = int(yaw * 1.4)
        offset_y = int(pitch * 1.4)

        # Layer kepala (akan dirotasi dengan roll)
        head_layer = canvas.copy()
        hx, hy = self.cx + offset_x, self.cy + offset_y

        # Wajah (lingkaran)
        cv2.circle(head_layer, (hx, hy), 115, (235, 215, 200), -1)
        cv2.circle(head_layer, (hx, hy), 115, (180, 155, 140), 3)

        # Mata kiri & kanan (tinggi elips mengikuti eye_open)
        eye_w = 22
        eye_h_max = 18
        eye_y = hy - 22

        lh = max(2, int(eye_h_max * eye_l))
        rh = max(2, int(eye_h_max * eye_r))

        cv2.ellipse(head_layer, (hx - 42, eye_y), (eye_w, lh), 0, 0, 360, (40, 40, 50), -1)
        cv2.ellipse(head_layer, (hx + 42, eye_y), (eye_w, rh), 0, 0, 360, (40, 40, 50), -1)

        # Mulut (tinggi elips mengikuti mouth_open)
        mouth_y = hy + 46
        mouth_w = int(20 + 18 * mouth)
        mouth_h = max(3, int(3 + 32 * mouth))
        cv2.ellipse(head_layer, (hx, mouth_y), (mouth_w, mouth_h), 0, 0, 360, (120, 60, 70), -1)

        # Terapkan rotasi roll di sekitar pusat kepala
        rot_matrix = cv2.getRotationMatrix2D((hx, hy), -roll, 1.0)
        canvas = cv2.warpAffine(
            head_layer,
            rot_matrix,
            (self.width, self.height),
            borderValue=(28, 28, 34),
        )

        # Label status kecil di pojok kiri atas
        cv2.putText(canvas, f"PoC Avatar | {status}", (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 210), 1)
        return canvas
