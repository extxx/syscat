from statistics import mean

from .base import Provider
from ...models.metrics import Metric as M


class TemperatureProvider(Provider):
    name = "actop-smc"

    metrics = frozenset({
        M.CPU_TEMP,
        M.GPU_TEMP,
    })

    def __init__(self):
        self.reader = None

    def collect(self, requested):
        if self.reader is None:
            from actop.smc import SMCReader

            self.reader = SMCReader()

        temps = self.reader.read_temperatures()

        data = {
            M.CPU_TEMP: (
                mean(temps.cpu_temps_c)
                if temps.cpu_temps_c else None
            ),
            M.GPU_TEMP: (
                mean(temps.gpu_temps_c)
                if temps.gpu_temps_c else None
            ),
        }

        return {
            metric: value
            for metric, value in data.items()
            if metric in requested
        }

    def close(self):
        if self.reader is not None:
            self.reader.close()
            self.reader = None

    def idle(self, requested):
        if not requested:
            self.close()