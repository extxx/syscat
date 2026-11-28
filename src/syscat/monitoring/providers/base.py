from abc import ABC, abstractmethod
from collections.abc import Mapping

from ...models.metrics import Metric


class Provider(ABC):
    name: str
    metrics: frozenset[Metric]

    @abstractmethod
    def collect(self, requested: set[Metric]) -> Mapping[Metric, object]: ...

    def close(self) -> None:
        return None

    def idle(self, requested: set[Metric]) -> None:
        return None
