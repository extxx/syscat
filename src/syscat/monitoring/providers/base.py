from abc import ABC, abstractmethod
from ...models.metrics import Metric


class Provider(ABC):
    name: str
    metrics: frozenset[Metric]

    @abstractmethod
    def collect(self, requested: set[Metric]) -> dict[Metric, object]: ...

    def close(self) -> None:
        pass

    def idle(self, requested: set[Metric]) -> None:
        pass
