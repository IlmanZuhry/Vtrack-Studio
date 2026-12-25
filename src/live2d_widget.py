import os
from PySide6.QtCore import QTimer
from PySide6.QtOpenGLWidgets import QOpenGLWidget
import OpenGL.GL as gl
import live2d  # type: ignore


class Live2DWidget(QOpenGLWidget):
    """Viewport OpenGL untuk merender model Live2D Cubism (.model3.json) menggunakan live2d-py 1.1.1."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.model = None
        self._pending_model_path = None
        self._gl_ready = False
        self._latest_params = None

        # Timer dibuat dulu, tapi JANGAN langsung dijalankan sebelum model dimuat
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)

        self.setMinimumSize(400, 400)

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
        """Simpan path model; pemuatan sebenarnya dilakukan di paintGL saat konteks GL aktif."""
        self._pending_model_path = os.path.abspath(model3_json_path)
        print(f"[Live2D] Menjadwalkan load model: {self._pending_model_path}")
        if not self._timer.isActive():
            self._timer.start(33)  # ~30 FPS agar ringan dan tidak freeze UI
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
            self.model = model
            print("[Live2D] Model berhasil dimuat!")
        except Exception as e:
            print(f"[Live2D] ERROR saat LoadModelJson: {e}")
            self._timer.stop()

    def set_tracking_params(self, params: dict):
        self._latest_params = params

    def paintGL(self):
        gl.glClearColor(0.11, 0.11, 0.14, 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

        if not self._gl_ready:
            return

        # Muat model di dalam siklus render GL resmi (menghindari deadlock makeCurrent)
        if self._pending_model_path is not None:
            self._load_pending_model()

        if self.model is None:
            return

        try:
            self.model.Update()

            if self._latest_params:
                p = self._latest_params
                self.model.SetParamById("ParamAngleX", float(p.get("yaw", 0.0)), 1.0)
                self.model.SetParamById("ParamAngleY", float(p.get("pitch", 0.0)), 1.0)
                self.model.SetParamById("ParamAngleZ", float(p.get("roll", 0.0)), 1.0)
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
