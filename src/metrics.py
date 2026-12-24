import time
import os
import psutil


class Metrics:
    def __init__(self):
        self.process = psutil.Process(os.getpid())
        self.process.cpu_percent(interval=None)  # Pemanasan pembacaan awal
        self.prev_time = time.perf_counter()
        self.fps = 0.0
        self.latency_ms = 0.0
        self.cpu_percent = 0.0
        self._last_cpu_check = time.perf_counter()

    def start_frame(self):
        return time.perf_counter()

    def end_frame(self, start_time: float):
        now = time.perf_counter()
        self.latency_ms = (now - start_time) * 1000.0
        dt = now - self.prev_time
        if dt > 0:
            self.fps = 1.0 / dt
        self.prev_time = now

    # Update angka CPU tiap 0.5 detik supaya tidak membebani loop
        if now - self._last_cpu_check >= 1.0:
            raw_cpu = self.process.cpu_percent(interval=None)
            self.cpu_percent = raw_cpu / (psutil.cpu_count(logical=True) or 1)
            self._last_cpu_check = now