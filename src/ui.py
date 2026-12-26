import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QSlider,
    QComboBox,
    QGroupBox,
    QFileDialog,
    QMessageBox,
    QSizePolicy,
    QStackedWidget,
)

from worker import TrackingWorker
from live2d_widget import Live2DWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VTrack Studio - Face Tracking & VTuber")
        self.resize(1200, 680)
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #18181f;
                color: #e6e6ee;
                font-family: "Segoe UI", sans-serif;
                font-size: 13px;
            }
            QGroupBox {
                border: 1px solid #2e2e3d;
                border-radius: 8px;
                margin-top: 10px;
                padding: 12px 10px 10px 10px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
                color: #9aa0b8;
            }
            QPushButton {
                background-color: #2d2d3d;
                border: 1px solid #3f3f54;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #3a3a4f;
            }
            QPushButton#primaryBtn {
                background-color: #4f6ef7;
                border: none;
                color: white;
            }
            QPushButton#primaryBtn:hover {
                background-color: #607df9;
            }
            QComboBox {
                background-color: #242430;
                border: 1px solid #3f3f54;
                border-radius: 5px;
                padding: 4px 8px;
            }
        """)

        self.use_live2d = False
        self.worker = TrackingWorker(camera_index=0)
        self.worker.frame_ready.connect(self.update_frames)
        self.worker.error_occurred.connect(self.show_error)

        self._build_ui()
        self.worker.start()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(14)

        # --- PANEL KIRI: KONTROL ---
        left_panel = QVBoxLayout()
        left_panel.setSpacing(12)

        model_group = QGroupBox("Model Avatar")
        model_layout = QVBoxLayout(model_group)
        self.model_label = QLabel("Aktif: PoC Avatar 2D")
        self.model_label.setStyleSheet("color: #b4b9d1;")
        self.model_label.setWordWrap(True)
        self.import_btn = QPushButton("Import Model (Live2D / PNG)")
        self.import_btn.setObjectName("primaryBtn")
        self.import_btn.clicked.connect(self.on_import_model)
        model_layout.addWidget(self.model_label)
        model_layout.addWidget(self.import_btn)

        ctrl_group = QGroupBox("Kontrol Tracking")
        ctrl_layout = QVBoxLayout(ctrl_group)
        self.calibrate_btn = QPushButton("Kalibrasi Posisi Netral")
        self.calibrate_btn.clicked.connect(self.worker.request_calibration)

        self.smooth_checkbox = QCheckBox("One Euro Filter (Smoothing)")
        self.smooth_checkbox.setChecked(True)
        self.smooth_checkbox.toggled.connect(self.on_toggle_smooth)

        self.adaptive_checkbox = QCheckBox("Kalibrasi Adaptif Otomatis")
        self.adaptive_checkbox.setChecked(False)
        self.adaptive_checkbox.toggled.connect(self.on_toggle_adaptive)

        self.mouth_label = QLabel("Sensitivitas Mulut: 1.6")
        self.mouth_slider = QSlider(Qt.Horizontal)
        self.mouth_slider.setRange(8, 30)
        self.mouth_slider.setValue(16)
        self.mouth_slider.valueChanged.connect(self.on_mouth_gain_changed)

        ctrl_layout.addWidget(self.calibrate_btn)
        ctrl_layout.addWidget(self.smooth_checkbox)
        ctrl_layout.addWidget(self.adaptive_checkbox)
        ctrl_layout.addSpacing(6)
        ctrl_layout.addWidget(self.mouth_label)
        ctrl_layout.addWidget(self.mouth_slider)

        # --- GRUP OPTIMASI PERFORMA (S-14) ---
        opt_group = QGroupBox("Optimasi Performa")
        opt_layout = QVBoxLayout(opt_group)

        opt_layout.addWidget(QLabel("Target FPS:"))
        self.fps_combo = QComboBox()
        self.fps_combo.addItems(["15 FPS", "24 FPS", "30 FPS", "60 FPS"])
        self.fps_combo.setCurrentText("30 FPS")
        self.fps_combo.currentTextChanged.connect(self.on_fps_changed)
        opt_layout.addWidget(self.fps_combo)

        opt_layout.addWidget(QLabel("Frame Skip (Inferensi):"))
        self.skip_combo = QComboBox()
        self.skip_combo.addItems(["Tiap 1 frame (Normal)", "Tiap 2 frame (Hemat)", "Tiap 3 frame (Ultra Hemat)"])
        self.skip_combo.currentIndexChanged.connect(self.on_skip_changed)
        opt_layout.addWidget(self.skip_combo)

        opt_layout.addWidget(QLabel("Resolusi Inferensi:"))
        self.res_combo = QComboBox()
        self.res_combo.addItems(["100% (640x480)", "75% (480x360)", "50% (320x240)"])
        self.res_combo.currentIndexChanged.connect(self.on_res_changed)
        opt_layout.addWidget(self.res_combo)

        left_panel.addWidget(model_group)
        left_panel.addWidget(ctrl_group)
        left_panel.addWidget(opt_group)
        left_panel.addStretch()

        left_container = QWidget()
        left_container.setFixedWidth(250)
        left_container.setLayout(left_panel)

        # --- PANEL TENGAH: VIEWPORT (STACKED: PoC 2D / LIVE2D) ---
        self.viewport_stack = QStackedWidget()

        self.avatar_view = QLabel("Memuat avatar...")
        self.avatar_view.setAlignment(Qt.AlignCenter)
        self.avatar_view.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.avatar_view.setMinimumSize(400, 400)
        self.avatar_view.setStyleSheet(
            "background-color: #1c1c24; border: 1px solid #2e2e3d; border-radius: 10px;"
        )

        self.live2d_view = Live2DWidget()

        self.viewport_stack.addWidget(self.avatar_view)   # index 0: PoC 2D
        self.viewport_stack.addWidget(self.live2d_view)   # index 1: Live2D OpenGL

        # --- PANEL KANAN: WEBCAM & METRIK ---
        right_panel = QVBoxLayout()
        right_panel.setSpacing(12)

        cam_group = QGroupBox("Kamera")
        cam_layout = QVBoxLayout(cam_group)
        self.cam_view = QLabel("Membuka webcam...")
        self.cam_view.setAlignment(Qt.AlignCenter)
        self.cam_view.setFixedSize(280, 210)
        self.cam_view.setStyleSheet("background-color: #111116; border-radius: 6px;")
        self.status_badge = QLabel("Status: Menunggu...")
        self.status_badge.setStyleSheet("color: #f0ad4e; font-weight: bold;")
        self.light_badge = QLabel("Pencahayaan: -")
        self.light_badge.setStyleSheet("color: #9aa0b8;")
        cam_layout.addWidget(self.cam_view)
        cam_layout.addWidget(self.status_badge)
        cam_layout.addWidget(self.light_badge)

        perf_group = QGroupBox("Performa & Parameter")
        perf_layout = QVBoxLayout(perf_group)
        self.lbl_perf = QLabel("FPS: 0.0\nLatensi: 0.0 ms\nCPU: 0.0%")
        self.lbl_params = QLabel("Eye L/R: 0.00 / 0.00\nMouth: 0.00\nYaw: 0.0° | Pitch: 0.0° | Roll: 0.0°")
        self.lbl_params.setStyleSheet("color: #9aa0b8;")
        perf_layout.addWidget(self.lbl_perf)
        perf_layout.addSpacing(8)
        perf_layout.addWidget(self.lbl_params)

        right_panel.addWidget(cam_group)
        right_panel.addWidget(perf_group)
        right_panel.addStretch()

        right_container = QWidget()
        right_container.setFixedWidth(310)
        right_container.setLayout(right_panel)

        main_layout.addWidget(left_container)
        main_layout.addWidget(self.viewport_stack, stretch=1)
        main_layout.addWidget(right_container)

    def _to_pixmap(self, rgb_frame, target_w: int, target_h: int) -> QPixmap:
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb_frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        return QPixmap.fromImage(qimg).scaled(
            target_w, target_h, Qt.KeepAspectRatio, Qt.FastTransformation
        )

    def update_frames(self, cam_rgb, avatar_rgb, stats: dict, face_detected: bool):
        self.cam_view.setPixmap(self._to_pixmap(cam_rgb, self.cam_view.width(), self.cam_view.height()))

        if self.use_live2d:
            self.live2d_view.set_tracking_params(stats)
        else:
            self.avatar_view.setPixmap(
                self._to_pixmap(avatar_rgb, self.avatar_view.width(), self.avatar_view.height())
            )

        if face_detected:
            self.status_badge.setText("Status: Wajah TERDETEKSI")
            self.status_badge.setStyleSheet("color: #4ade80; font-weight: bold;")
        else:
            self.status_badge.setText("Status: Wajah TIDAK ADA (Fallback)")
            self.status_badge.setStyleSheet("color: #fbbf24; font-weight: bold;")

        b = stats["brightness"]
        if b < 60:
            self.light_badge.setText(f"Pencahayaan: GELAP ({b:.0f}/255)")
            self.light_badge.setStyleSheet("color: #f87171; font-weight: bold;")
        elif b > 210:
            self.light_badge.setText(f"Pencahayaan: TERLALU TERANG ({b:.0f}/255)")
            self.light_badge.setStyleSheet("color: #fbbf24; font-weight: bold;")
        else:
            self.light_badge.setText(f"Pencahayaan: BAIK ({b:.0f}/255)")
            self.light_badge.setStyleSheet("color: #9aa0b8;")

        self.lbl_perf.setText(
            f"FPS: {stats['fps']:.1f}\n"
            f"Latensi: {stats['latency_ms']:.1f} ms\n"
            f"CPU: {stats['cpu_percent']:.1f}%"
        )
        self.lbl_params.setText(
            f"Eye L/R: {stats['eye_l']:.2f} / {stats['eye_r']:.2f}\n"
            f"Mouth: {stats['mouth']:.2f}\n"
            f"Yaw: {stats['yaw']:.1f}° | Pitch: {stats['pitch']:.1f}° | Roll: {stats['roll']:.1f}°"
        )

    def on_toggle_smooth(self, checked: bool):
        self.worker.smooth_enabled = checked

    def on_toggle_adaptive(self, checked: bool):
        self.worker.adaptive_enabled = checked

    def on_mouth_gain_changed(self, value: int):
        gain = value / 10.0
        self.worker.mouth_gain = gain
        self.mouth_label.setText(f"Sensitivitas Mulut: {gain:.1f}")

    def on_fps_changed(self, text: str):
        self.worker.target_fps = int(text.split()[0])

    def on_skip_changed(self, index: int):
        self.worker.process_every_n = index + 1

    def on_res_changed(self, index: int):
        scales = [1.0, 0.75, 0.5]
        self.worker.inference_scale = scales[index]

    def on_import_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Model Live2D",
            "assets/models",
            "Live2D Model (*.model3.json);;All Files (*)",
        )
        if not path:
            return

        if path.endswith(".model3.json"):
            try:
                self.use_live2d = True
                self.viewport_stack.setCurrentIndex(1)
                self.live2d_view.load_model(path)
                self.model_label.setText(f"Aktif: {os.path.basename(path)}")
            except Exception as e:
                self.use_live2d = False
                self.viewport_stack.setCurrentIndex(0)
                QMessageBox.critical(self, "Gagal Memuat Model", f"Error saat memuat Live2D:\n{e}")
        else:
            QMessageBox.information(
                self,
                "Format Belum Didukung",
                "Saat ini pilih file berakhiran .model3.json di dalam folder runtime/.",
            )

    def show_error(self, msg: str):
        QMessageBox.critical(self, "Error", msg)

    def closeEvent(self, event):
        self.worker.stop()
        self.live2d_view.cleanup()
        event.accept()
