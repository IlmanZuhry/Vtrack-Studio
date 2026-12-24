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
    QGroupBox,
    QFileDialog,
    QMessageBox,
    QSizePolicy,
)

from worker import TrackingWorker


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
        """)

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

        self.mouth_label = QLabel("Sensitivitas Mulut: 1.6")
        self.mouth_slider = QSlider(Qt.Horizontal)
        self.mouth_slider.setRange(8, 30)  # 0.8 sampai 3.0
        self.mouth_slider.setValue(16)
        self.mouth_slider.valueChanged.connect(self.on_mouth_gain_changed)

        ctrl_layout.addWidget(self.calibrate_btn)
        ctrl_layout.addWidget(self.smooth_checkbox)
        ctrl_layout.addSpacing(6)
        ctrl_layout.addWidget(self.mouth_label)
        ctrl_layout.addWidget(self.mouth_slider)

        left_panel.addWidget(model_group)
        left_panel.addWidget(ctrl_group)
        left_panel.addStretch()

        left_container = QWidget()
        left_container.setFixedWidth(250)
        left_container.setLayout(left_panel)

        # --- PANEL TENGAH: VIEWPORT AVATAR ---
        self.avatar_view = QLabel("Memuat avatar...")
        self.avatar_view.setAlignment(Qt.AlignCenter)
        self.avatar_view.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.avatar_view.setMinimumSize(400, 400)
        self.avatar_view.setStyleSheet(
            "background-color: #1c1c24; border: 1px solid #2e2e3d; border-radius: 10px;"
        )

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
        cam_layout.addWidget(self.cam_view)
        cam_layout.addWidget(self.status_badge)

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
        main_layout.addWidget(self.avatar_view, stretch=1)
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
        self.avatar_view.setPixmap(self._to_pixmap(avatar_rgb, self.avatar_view.width(), self.avatar_view.height()))

        if face_detected:
            self.status_badge.setText("Status: Wajah TERDETEKSI")
            self.status_badge.setStyleSheet("color: #4ade80; font-weight: bold;")
        else:
            self.status_badge.setText("Status: Wajah TIDAK ADA (Fallback)")
            self.status_badge.setStyleSheet("color: #fbbf24; font-weight: bold;")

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

    def on_mouth_gain_changed(self, value: int):
        gain = value / 10.0
        self.worker.mouth_gain = gain
        self.mouth_label.setText(f"Sensitivitas Mulut: {gain:.1f}")

    def on_import_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Model Avatar",
            "assets",
            "Avatar Model (*.model3.json *.png);;All Files (*)",
        )
        if path:
            self.model_label.setText(f"Terpilih: {path.split('/')[-1]}")
            QMessageBox.information(
                self,
                "Model Terpilih",
                "File model sudah dipilih.\nAdapter renderer Live2D/PNG akan dihubungkan pada tahap berikutnya.",
            )

    def show_error(self, msg: str):
        QMessageBox.critical(self, "Error", msg)

    def closeEvent(self, event):
        self.worker.stop()
        event.accept()
