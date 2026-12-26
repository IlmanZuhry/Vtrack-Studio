import os
from PySide6.QtCore import Qt, QTimer
from PySide6.QtOpenGLWidgets import QOpenGLWidget
import OpenGL.GL as gl
import live2d  # type: ignore


class Live2DWidget(QOpenGLWidget):
    """Viewport OpenGL untuk merender model Live2D Cubism (.model3.json) dengan Zoom, Drag, Physics & Breath."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.model = None
        self._pending_model_path = None
        self._gl_ready = False
        self._latest_params = None

        # State kamera (Zoom & Drag)
        self._scale = 1.0
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._dragging = False
        self._last_mouse_pos = None

        # Timer dibuat dulu, baru aktif setelah model dimuat
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)

        self.setMinimumSize(400, 400)
        self.setCursor(Qt.OpenHandCursor)

    def initializeGL(self):
        try:
            live2d.init()
            live2d.glInit()
            self._gl_ready = True
            print("[Live2D] OpenGL initialized.")
        except Exception as e:
            print(f"[Live2D] Gagal init OpenGL: {e}")

    def resizeGL(self, w: int, h: int):
        gl.glViewport(0, 0, w, h)
        if self.model is not None:
            self.model.Resize(w, h)

    def load_model(self, model3_json_path: str):
        self._pending_model_path = os.path.abspath(model3_json_path)
        print(f"[Live2D] Menjadwalkan load model: {self._pending_model_path}")
        if not self._timer.isActive():
            self._timer.start(33)  # ~30 FPS ringan
        self.update()

    def _load_pending_model(self):
        path = self._pending_model_path
        self._pending_model_path = None
        if not path:
            return

        try:
            print("[Live2D] Memuat file model & tekstur...")
            if self.model is not None:
                self.model = None
            model = live2d.Model()
            model.LoadModelJson(path)
            model.Resize(self.width(), self.height())

            # Aktifkan napas otomatis bawaan (jika didukung model)
            if hasattr(model, "SetAutoBreath"):
                model.SetAutoBreath(True)

            self.model = model

            # Posisi awal sedikit di-zoom agar fokus ke wajah/half-body
            self._scale = 1.6
            self._offset_x = 0.0
            self._offset_y = -0.35
            self._apply_transform()

            print("[Live2D] Model berhasil dimuat!")
        except Exception as e:
            print(f"[Live2D] ERROR saat LoadModelJson: {e}")
            self._timer.stop()

    def _apply_transform(self):
        if self.model is None:
            return
        self.model.SetScale(self._scale)
        self.model.SetOffset(self._offset_x, self._offset_y)

    def set_tracking_params(self, params: dict):
        self._latest_params = params

    # --- Kontrol Mouse: Zoom, Drag, Reset ---
    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        zoom_factor = 1.1 if delta > 0 else 0.9
        self._scale = max(0.3, min(5.0, self._scale * zoom_factor))
        self._apply_transform()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._last_mouse_pos = event.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self._dragging and self._last_mouse_pos is not None:
            pos = event.position()
            dx = pos.x() - self._last_mouse_pos.x()
            dy = pos.y() - self._last_mouse_pos.y()
            self._last_mouse_pos = pos

            # Konversi piksel layar ke koordinat OpenGL (-1 s/d 1)
            w = max(1, self.width())
            h = max(1, self.height())
            self._offset_x += (dx / w) * 2.0
            self._offset_y -= (dy / h) * 2.0
            self._apply_transform()
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = False
            self._last_mouse_pos = None
            self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._scale = 1.6
            self._offset_x = 0.0
            self._offset_y = -0.35
            self._apply_transform()
            self.update()

    def paintGL(self):
        gl.glClearColor(0.11, 0.11, 0.14, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

        if not self._gl_ready:
            return

        if self._pending_model_path is not None:
            self._load_pending_model()

        if self.model is None:
            return

        try:
            self.model.Update()

            if self._latest_params:
                p = self._latest_params
                yaw = float(p.get("yaw", 0.0))
                pitch = float(p.get("pitch", 0.0))
                roll = float(p.get("roll", 0.0))

                self.model.SetParamById("ParamAngleX", yaw, 1.0)
                self.model.SetParamById("ParamAngleY", pitch, 1.0)
                self.model.SetParamById("ParamAngleZ", roll, 1.0)

                # Gerakan kecil ikut ke badan supaya lebih hidup
                self.model.SetParamById("ParamBodyAngleX", yaw * 0.3, 1.0)
                self.model.SetParamById("ParamBodyAngleZ", roll * 0.25, 1.0)

                self.model.SetParamById("ParamEyeLOpen", float(p.get("eye_l", 1.0)), 1.0)
                self.model.SetParamById("ParamEyeROpen", float(p.get("eye_r", 1.0)), 1.0)
                self.model.SetParamById("ParamMouthOpenY", float(p.get("mouth", 0.0)), 1.0)

            self.model.Draw()
        except Exception as e:
            print(f"[Live2D] ERROR saat render: {e}")
            self._timer.stop()

    def cleanup(self):
        self._timer.stop()
        if self._gl_ready:
            self.model = None
            try:
                live2d.glRelease()
                live2d.dispose()
            except Exception:
                pass
