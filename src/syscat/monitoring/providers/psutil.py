import time

import psutil

from ...models.metrics import Metric as M
from ...models.metrics import ProcessInfo
from .base import Provider


class PsutilProvider(Provider):
    name = "psutil"
    metrics = frozenset(
        {
            M.CPU,
            M.CORES,
            M.RAM,
            M.SWAP,
            M.DOWNLOAD,
            M.UPLOAD,
            M.READ,
            M.WRITE,
            M.DISK,
            M.BATTERY,
            M.UPTIME,
            M.PROCESSES,
        }
    )

    def __init__(self):
        self.counters: dict[str, tuple[float, tuple[int, int]]] = {}
        self.cpu_ready = False
        self.process_ready: set[tuple[int, float]] = set()

    def idle(self, requested):
        if not requested & {M.CPU, M.CORES}:
            self.cpu_ready = False
        if not requested & {M.DOWNLOAD, M.UPLOAD}:
            self.counters.pop("net", None)
        if not requested & {M.READ, M.WRITE}:
            self.counters.pop("disk", None)
        if M.PROCESSES not in requested and self.process_ready:
            self.process_ready.clear()
            psutil.process_iter.cache_clear()

    def rates(self, group, values):
        now = time.monotonic()
        old = self.counters.get(group)
        self.counters[group] = now, values

        if (
            old is None
            or now <= old[0]
            or len(values) != len(old[1])
            or any(a < b for a, b in zip(values, old[1], strict=True))
        ):
            return None, None

        return tuple(
            (a - b) / (now - old[0]) / 1e6 for a, b in zip(values, old[1], strict=True)
        )

    def collect(self, requested):
        out = {}
        if requested & {M.CPU, M.CORES}:
            cores = psutil.cpu_percent(interval=None, percpu=True)
            if self.cpu_ready and cores:
                out.update({M.CPU: sum(cores) / len(cores), M.CORES: tuple(cores)})
            self.cpu_ready = True
        if M.RAM in requested:
            out[M.RAM] = psutil.virtual_memory().percent
        if M.SWAP in requested:
            out[M.SWAP] = psutil.swap_memory().percent
        if requested & {M.DOWNLOAD, M.UPLOAD}:
            n = psutil.net_io_counters()
            if n:
                out[M.DOWNLOAD], out[M.UPLOAD] = self.rates(
                    "net", (n.bytes_recv, n.bytes_sent)
                )
        if requested & {M.READ, M.WRITE}:
            d = psutil.disk_io_counters()
            if d:
                out[M.READ], out[M.WRITE] = self.rates(
                    "disk", (d.read_bytes, d.write_bytes)
                )
        if M.DISK in requested:
            out[M.DISK] = psutil.disk_usage("/").percent
        if M.BATTERY in requested:
            b = psutil.sensors_battery()
            out[M.BATTERY] = b.percent if b else None
        if M.UPTIME in requested:
            out[M.UPTIME] = max(0, time.time() - psutil.boot_time())
        if M.PROCESSES in requested:
            rows = []
            seen = set()
            for p in psutil.process_iter():
                try:
                    with p.oneshot():
                        key = (p.pid, p.create_time())
                        cpu = p.cpu_percent(None)
                        rows.append(
                            ProcessInfo(
                                pid=p.pid,
                                name=p.name(),
                                cpu=cpu if key in self.process_ready else None,
                                memory_mb=p.memory_info().rss / 1e6,
                            )
                        )
                        seen.add(key)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            self.process_ready = seen
            out[M.PROCESSES] = tuple(
                sorted(rows, key=lambda p: p.cpu or 0, reverse=True)
            )
        return {m: v for m, v in out.items() if m in requested}
