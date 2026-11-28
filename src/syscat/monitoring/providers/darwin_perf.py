from ...models.metrics import Metric as M
from ...models.metrics import ProcessInfo
from .base import Provider


class DarwinPerfProvider(Provider):
    name = "darwin-perf"
    metrics = frozenset(
        {
            M.CPU_TEMP,
            M.GPU_TEMP,
            M.CPU_FREQ,
            M.GPU_FREQ,
            M.CPU_POWER,
            M.GPU_POWER,
            M.GPU,
            M.PROCESS_GPU,
        }
    )

    def __init__(self):
        import darwin_perf

        self.api = darwin_perf

    def collect(self, requested):
        a = self.api
        out = {}
        if requested & {M.CPU_TEMP, M.GPU_TEMP}:
            t = a.temperatures()
            out[M.CPU_TEMP], out[M.GPU_TEMP] = (
                t.get("cpu_avg") or None,
                t.get("gpu_avg") or None,
            )
        if requested & {M.CPU_FREQ, M.CPU_POWER}:
            c = a.cpu_power(interval=0.2)
            out[M.CPU_POWER] = c.get("cpu_power_w")
            clusters = c.get("clusters", {})
            e, p = (clusters.get(k, {}).get("freq_mhz") for k in ("ECPU", "PCPU"))
            out[M.CPU_FREQ] = (float(e), float(p)) if e and p else None
        if requested & {M.GPU_FREQ, M.GPU_POWER}:
            g = a.gpu_power(interval=0.2)
            out[M.GPU_FREQ], out[M.GPU_POWER] = (
                g.get("gpu_freq_mhz") or None,
                g.get("gpu_power_w"),
            )
        if M.GPU in requested:
            out[M.GPU] = a.system_gpu_stats().get("device_utilization")
        if M.PROCESS_GPU in requested:
            rows = a.snapshot(interval=0.2)
            out[M.PROCESS_GPU] = tuple(
                ProcessInfo(
                    pid=p["pid"],
                    name=p.get("name", ""),
                    cpu=p.get("cpu_percent"),
                    memory_mb=p.get("memory_mb"),
                    gpu=p.get("gpu_percent"),
                )
                for p in rows
            )
        return {m: v for m, v in out.items() if m in requested}
