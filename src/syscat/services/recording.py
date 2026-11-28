import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import uuid4

from PySide6.QtCore import QObject, Signal, Slot

log = logging.getLogger(__name__)


class RecordingService(QObject):
    changed = Signal()
    error = Signal(str)
    committed = Signal()

    def __init__(self, monitor, repository):
        super().__init__()
        self.monitor = monitor
        self.repository = repository
        self.executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="syscat-db"
        )
        self.session_id = None
        self.metrics = set()
        self.started = 0.0
        self.pending = None
        self.buffer = []
        self.monitor.sampled.connect(self.receive)
        self.error.connect(self.failed)

    def submit(self, fn, *args):
        future = self.executor.submit(fn, *args)

        def done(f):
            if f.exception() is not None:
                log.error("Recording operation failed: %s", f.exception())
                self.error.emit(str(f.exception()))
            elif fn != self.repository.append:
                self.committed.emit()

        future.add_done_callback(done)
        return future

    def start(self, metrics):
        if self.session_id or not metrics:
            return
        self.session_id = str(uuid4())
        self.metrics = set(metrics)
        self.started = time.time()
        self.submit(
            self.repository.start,
            self.session_id,
            datetime.now().strftime("Session %Y-%m-%d %H:%M:%S"),
            self.started,
        )
        self.monitor.subscribe("recording", metrics)
        self.changed.emit()

    @Slot(object)
    def receive(self, readings):
        if not self.session_id:
            return
        rows = [
            r
            for r in readings
            if r.metric in self.metrics and r.timestamp >= self.started
        ]
        if not rows:
            return
        self.buffer.extend(rows)
        if len(self.buffer) > 2000:
            self.failed("Recording writer cannot keep up")
            return
        if self.pending is None or self.pending.done():
            self.flush()

    def flush(self):
        if self.buffer and self.session_id:
            rows, self.buffer = self.buffer, []
            self.pending = self.submit(self.repository.append, self.session_id, rows)

    def stop(self):
        if not self.session_id:
            return
        self.monitor.unsubscribe("recording")
        self.flush()
        self.submit(self.repository.stop, self.session_id, time.time())
        self.session_id = None
        self.metrics.clear()
        self.changed.emit()

    @Slot(str)
    def failed(self, message):
        if self.session_id:
            self.buffer.clear()
            self.stop()

    def close(self):
        self.stop()
        self.executor.shutdown(wait=True)
