import time
import psutil


class Metrics:
    def __init__(self, update_interval: float = 1.0):
        self.process = psutil.Process()
        self.update_interval = update_interval  # Update angka tiap 1 detik

        self.fps = 0.0
        self.latency_ms = 0.0
        self.cpu_percent = 0.0

        self._last_update = time.perf_counter()
        self._frame_count = 0
        self._latency_sum = 0.0
        self._cpu_cores = psutil.cpu_count(logical=True) or 1

    def start_frame(self) -> float:
        return time.perf_counter()

    def end_frame(self, t0: float):
        now = time.perf_counter()
        elapsed_ms = (now - t0) * 1000.0

        self._frame_count += 1
        self._latency_sum += elapsed_ms

        # Hitung rata-rata FPS, latensi, dan CPU setiap 1 detik sekali
        dt = now - self._last_update
        if dt >= self.update_interval:
            self.fps = self._frame_count / dt
            self.latency_ms = self._latency_sum / max(1, self._frame_count)

            raw_cpu = self.process.cpu_percent(interval=None)
            self.cpu_percent = raw_cpu / self._cpu_cores

            # Reset akumulator untuk 1 detik berikutnya
            self._frame_count = 0
            self._latency_sum = 0.0
            self._last_update = now
