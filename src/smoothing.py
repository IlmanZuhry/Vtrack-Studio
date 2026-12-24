import math
import time


class OneEuroFilter:
    """Filter adaptif: halus saat gerakan lambat/diam, cepat merespons saat gerak cepat."""

    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.04, d_cutoff: float = 1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None

    def _alpha(self, cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / max(dt, 1e-6))

    def filter(self, x: float, t: float | None = None) -> float:
        if t is None:
            t = time.perf_counter()

        if self._t_prev is None:
            self._t_prev = t
            self._x_prev = x
            self._dx_prev = 0.0
            return x

        dt = max(t - self._t_prev, 1e-6)
        self._t_prev = t

        a_d = self._alpha(self.d_cutoff, dt)
        dx = (x - self._x_prev) / dt
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev
        self._dx_prev = dx_hat

        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * self._x_prev
        self._x_prev = x_hat
        return x_hat

    def reset(self):
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None


class ParameterProcessor:
    """Mengelola kalibrasi netral (S-07), kalibrasi adaptif (S-15), smoothing (S-12), dan fallback (S-13)."""

    def __init__(self):
        self.filters = {
            "eye_open_left": OneEuroFilter(min_cutoff=2.0, beta=0.08),
            "eye_open_right": OneEuroFilter(min_cutoff=2.0, beta=0.08),
            "mouth_open": OneEuroFilter(min_cutoff=2.2, beta=0.1),
            "yaw": OneEuroFilter(min_cutoff=1.0, beta=0.04),
            "pitch": OneEuroFilter(min_cutoff=1.0, beta=0.04),
            "roll": OneEuroFilter(min_cutoff=1.0, beta=0.04),
        }
        self.neutral_offset = {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}
        self.last_output = {
            "eye_open_left": 1.0,
            "eye_open_right": 1.0,
            "mouth_open": 0.0,
            "yaw": 0.0,
            "pitch": 0.0,
            "roll": 0.0,
        }
        self._raw_last = None
        self._prev_pose = None
        self._prev_pose_time = None

    def calibrate_neutral(self):
        """Simpan posisi kepala saat ini sebagai titik nol (0 derajat)."""
        if self._raw_last is not None:
            self.neutral_offset["yaw"] = self._raw_last["yaw"]
            self.neutral_offset["pitch"] = self._raw_last["pitch"]
            self.neutral_offset["roll"] = self._raw_last["roll"]
            return True
        return False

    def reset_calibration(self):
        self.neutral_offset = {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}

    def _update_adaptive_baseline(self, raw_params: dict, now: float):
        """Menyesuaikan offset netral perlahan hanya saat kepala diam/tenang."""
        pose = (raw_params["yaw"], raw_params["pitch"], raw_params["roll"])
        if self._prev_pose is not None and self._prev_pose_time is not None:
            dt = max(now - self._prev_pose_time, 1e-6)
            speed = (
                abs(pose[0] - self._prev_pose[0])
                + abs(pose[1] - self._prev_pose[1])
                + abs(pose[2] - self._prev_pose[2])
            ) / dt

            # Hanya adaptasi jika gerakan sangat pelan (< 8 derajat/detik)
            if speed < 8.0:
                adapt_rate = 0.008  # Penyesuaian sangat halus agar tidak terasa "menarik"
                for k in ("yaw", "pitch", "roll"):
                    self.neutral_offset[k] += (raw_params[k] - self.neutral_offset[k]) * adapt_rate

        self._prev_pose = pose
        self._prev_pose_time = now

    def process(self, raw_params: dict | None, smooth_enabled: bool = True, adaptive_enabled: bool = False) -> dict:
        now = time.perf_counter()

        # S-13 Fallback: jika wajah hilang, kembali ke posisi netral secara halus
        if raw_params is None:
            neutral_target = {
                "eye_open_left": 1.0,
                "eye_open_right": 1.0,
                "mouth_open": 0.0,
                "yaw": 0.0,
                "pitch": 0.0,
                "roll": 0.0,
            }
            alpha = 0.08
            for k in self.last_output:
                val = self.last_output[k] + (neutral_target[k] - self.last_output[k]) * alpha
                self.last_output[k] = val
                self.filters[k].reset()
            self._prev_pose = None
            return self.last_output.copy()

        self._raw_last = raw_params.copy()

        if adaptive_enabled:
            self._update_adaptive_baseline(raw_params, now)

        calibrated = raw_params.copy()
        calibrated["yaw"] -= self.neutral_offset["yaw"]
        calibrated["pitch"] -= self.neutral_offset["pitch"]
        calibrated["roll"] -= self.neutral_offset["roll"]

        output = {}
        for k, val in calibrated.items():
            if smooth_enabled:
                output[k] = self.filters[k].filter(val, now)
            else:
                output[k] = val

        self.last_output = output.copy()
        return output
