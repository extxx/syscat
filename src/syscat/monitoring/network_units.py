from dataclasses import dataclass

from ..models.metrics import NETWORK_METRICS, UNITS, Metric, Reading


@dataclass
class NetworkUnitState:
    unit: str = "KB/s"
    pending_since: float | None = None
    last_sample: float | None = None


class NetworkUnits:
    def __init__(self):
        self.states: dict[Metric, NetworkUnitState] = {}

    def unit(self, metric: Metric) -> str:
        if metric not in NETWORK_METRICS:
            return UNITS.get(metric, "")

        state = self.states.get(metric)
        return state.unit if state else "KB/s"

    def retain(self, active: set[Metric]) -> None:
        self.states = {
            metric: state for metric, state in self.states.items() if metric in active
        }

    def update(self, reading: Reading, interval: float) -> None:
        if reading.metric not in NETWORK_METRICS:
            return

        state = self.states.setdefault(reading.metric, NetworkUnitState())

        value = reading.value
        now = reading.timestamp

        if not isinstance(value, (int, float)):
            state.pending_since = None
            state.last_sample = None
            return

        previous = state.last_sample

        if previous is not None and (
            now <= previous or now - previous > max(2.5, interval * 2.5)
        ):
            state.pending_since = None

        state.last_sample = now

        should_switch = (state.unit == "KB/s" and value > 1.0) or (
            state.unit == "MB/s" and value < 1.0
        )

        if not should_switch:
            state.pending_since = None
            return

        if state.pending_since is None:
            state.pending_since = now
            return

        if now - state.pending_since >= 5.0:
            state.unit = "MB/s" if state.unit == "KB/s" else "KB/s"
            state.pending_since = None
