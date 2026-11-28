import logging
import time

from ..models.metrics import Metric, Reading
from .providers.base import Provider
from .providers.temperature import TemperatureProvider

log = logging.getLogger(__name__)


class ProviderRegistry:
    def __init__(self, providers: list[Provider]):
        self.providers = providers
        self.retry_at: dict[str, float] = {}

    @classmethod
    def default(cls):
        from .providers.native import NativeProvider
        from .providers.psutil import PsutilProvider

        providers = [
            PsutilProvider(),
            TemperatureProvider(),
        ]
        for module, name in [
            ("actop", "ActopProvider"),
            ("darwin_perf", "DarwinPerfProvider"),
        ]:
            try:
                from importlib import import_module

                provider = getattr(
                    import_module(f"{__package__}.providers.{module}"), name
                )()
                providers.append(provider)
            except Exception:
                log.exception("Optional provider unavailable: %s", name)
        providers.append(NativeProvider())
        return cls(providers)

    def collect(self, due: set[Metric], active: set[Metric]) -> list[Reading]:
        remaining = set(due)
        readings = []
        for provider in self.providers:
            requested = remaining & provider.metrics
            try:
                provider.idle(active & provider.metrics)
                if not requested or time.monotonic() < self.retry_at.get(
                    provider.name, 0
                ):
                    continue
                result = provider.collect(requested)
                for metric in requested:
                    if result.get(metric) is not None:
                        try:
                            reading = Reading.model_validate(
                                {
                                    "metric": metric,
                                    "timestamp": time.time(),
                                    "value": result[metric],
                                    "provider": provider.name,
                                }
                            )
                        except ValueError:
                            log.warning(
                                "Invalid value for %s from %s", metric, provider.name
                            )
                            continue
                        readings.append(reading)
                        remaining.discard(metric)
            except Exception:
                log.exception("Provider failed: %s", provider.name)
                self.retry_at[provider.name] = time.monotonic() + 15
                try:
                    provider.close()
                except Exception:
                    log.exception("Provider cleanup failed")
        readings.extend(Reading(metric=m, timestamp=time.time()) for m in remaining)
        return readings

    def close(self):
        for p in self.providers:
            try:
                p.close()
            except Exception:
                log.exception("Provider cleanup failed: %s", p.name)
