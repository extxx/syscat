from ...models.metrics import Metric as M
from .base import Provider


class ActopProvider(Provider):
    name = "actop"
    metrics = frozenset(
        {M.CPU_FREQ, M.GPU_FREQ, M.CPU_POWER, M.GPU_POWER, M.GPU, M.ANE}
    )

    def __init__(self):
        from actop import Monitor

        self.factory = Monitor
        self.monitor = None

    def collect(self, requested):
        if self.monitor is None:
            self.monitor = self.factory()
        s = self.monitor.get_snapshot()
        e, p = getattr(s, "ecpu_freq_mhz", 0), getattr(s, "pcpu_freq_mhz", 0)
        g = getattr(s, "gpu_freq_mhz", 0)
        data = {
            M.CPU_TEMP: getattr(s, "cpu_temp_c", 0) or None,
            M.GPU_TEMP: getattr(s, "gpu_temp_c", 0) or None,
            M.CPU_FREQ: (float(e), float(p)) if e and p else None,
            M.GPU_FREQ: g or None,
            M.CPU_POWER: getattr(s, "cpu_watts", None),
            M.GPU_POWER: getattr(s, "gpu_watts", None),
            M.GPU: getattr(s, "gpu_util_pct", None)
            if g or getattr(s, "gpu_perf_stats_available", False)
            else None,
            M.ANE: getattr(s, "ane_watts", None),
        }
        return {m: v for m, v in data.items() if m in requested}

    def close(self):
        if self.monitor is not None:
            monitor, self.monitor = self.monitor, None
            monitor.close()

    def idle(self, requested):
        if not requested:
            self.close()
