import time
from threading import Condition
from typing import Literal

import psutil
from PySide6.QtCore import QObject, QThread, Signal, Slot

from ..models.metrics import Metric as M
from ..models.metrics import Reading, display
from ..monitoring.history import MetricHistory
from ..monitoring.network_units import NetworkUnits
from ..monitoring.registry import ProviderRegistry

SLOW = {
    M.BATTERY_HEALTH: 60,
    M.DISK: 30,
    M.BATTERY: 5,
    M.BATTERY_POWER: 5,
    M.BATTERY_TEMP: 5,
    M.PRESSURE: 5,
    M.CPU_TEMP: 2,
    M.GPU_TEMP: 2,
    M.CPU_POWER: 2,
    M.GPU_POWER: 2,
    M.ANE: 2,
    M.PROCESSES: 2,
    M.PROCESS_GPU: 2,
}

WAITING_TIMEOUT = 5.0


class MonitoringWorker(QThread):
    sampled = Signal(object)

    def __init__(self):
        super().__init__()

        self.cv = Condition()
        self.active = set()
        self.interval = 1.0
        self.stopping = False

    def update(self, active, interval):
        with self.cv:
            self.active = set(active)
            self.interval = interval
            self.cv.notify_all()

    def stop(self):
        with self.cv:
            self.stopping = True
            self.cv.notify_all()

    def run(self):
        registry = ProviderRegistry.default()
        last = {}

        try:
            while True:
                with self.cv:
                    if self.stopping:
                        break

                    active, interval = set(self.active), self.interval

                now = time.monotonic()

                last = {m: t for m, t in last.items() if m in active}

                due = {
                    m
                    for m in active
                    if now - last.get(m, float("-inf")) >= max(interval, SLOW.get(m, 0))
                }

                readings = registry.collect(due, active)

                if readings:
                    self.sampled.emit(readings)

                for m in due:
                    last[m] = now

                with self.cv:
                    if self.stopping:
                        break

                    if self.active == active and self.interval == interval:
                        self.cv.wait(timeout=0.2 if active else None)

        finally:
            registry.close()


class MonitoringService(QObject):
    sampled = Signal(object)

    def __init__(
        self,
        interval=1.0,
        *,
        ram_display: Literal["capacity", "percentage"] = "capacity",
    ):
        super().__init__()

        self.interval = interval
        self.consumers = {}
        self.latest = {}

        self.ram_display = ram_display
        self.ram_total_gb = psutil.virtual_memory().total / (1024**3)

        self.history = MetricHistory()
        self.network_units = NetworkUnits()

        self.metric_waiting_since: dict[M, float] = {}

        self.worker = MonitoringWorker()
        self.worker.sampled.connect(self.receive)
        self.worker.start()

    def subscribe(self, consumer, metrics):
        self.consumers[consumer] = set(metrics)
        self.refresh()

    def unsubscribe(self, consumer):
        self.consumers.pop(consumer, None)
        self.refresh()

    def refresh(self):
        active = set().union(*self.consumers.values())
        now = time.monotonic()

        self.latest = {m: r for m, r in self.latest.items() if m in active}

        self.metric_waiting_since = {
            metric: started
            for metric, started in self.metric_waiting_since.items()
            if metric in active
        }

        for metric in active:
            self.metric_waiting_since.setdefault(metric, now)

        self.network_units.retain(active)
        self.worker.update(active, self.interval)

    def format_reading(
        self,
        reading: Reading | None,
        *,
        metric: M | None = None,
    ) -> str:
        if reading is None or reading.value is None:
            if reading is not None:
                metric = reading.metric

            if metric is not None:
                started = self.metric_waiting_since.get(metric)

                if started is None or time.monotonic() - started < WAITING_TIMEOUT:
                    return "Waiting"

            return "N/A"

        if (
            reading.metric == M.RAM
            and self.ram_display == "capacity"
            and isinstance(reading.value, (int, float))
        ):
            used_gb = self.ram_total_gb * reading.value / 100
            total_gb = f"{self.ram_total_gb:.1f}".rstrip("0").rstrip(".")

            return f"{used_gb:.1f} / {total_gb} GB"

        return display(
            reading,
            unit=self.network_units.unit(reading.metric),
        )

    def format_metric(self, metric: M) -> str:
        return self.format_reading(
            self.latest.get(metric),
            metric=metric,
        )

    @Slot(object)
    def receive(self, readings):
        active = set().union(*self.consumers.values())

        readings = [r for r in readings if r.metric in active]

        for r in readings:
            self.latest[r.metric] = r
            self.history.append(r)
            self.network_units.update(r, self.interval)

        if readings:
            self.sampled.emit(readings)

    def stop(self):
        self.worker.stop()
        self.worker.wait()
