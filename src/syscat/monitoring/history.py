import time
from collections import defaultdict, deque

from ..models.metrics import Metric, Reading


class MetricHistory:
    def __init__(self, seconds=3600):
        self.seconds = seconds
        self.buffers: dict[Metric, deque[Reading]] = defaultdict(deque)

    def append(self, reading: Reading):
        # Process tables can be large; keep only the latest table in live memory.
        if reading.metric in {Metric.PROCESSES, Metric.PROCESS_GPU}:
            self.buffers[reading.metric].clear()
        self.buffers[reading.metric].append(reading)
        self.prune()

    def prune(self):
        cutoff = time.time() - self.seconds
        for buffer in self.buffers.values():
            while buffer and buffer[0].timestamp < cutoff:
                buffer.popleft()

    def get(self, metric):
        self.prune()
        return tuple(self.buffers[metric])
