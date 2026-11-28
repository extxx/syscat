import csv
import json
import time
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from syscat.database.engine import DatabaseManager
from syscat.database.models import DatabaseVersion
from syscat.database.repository import RecordingRepository
from syscat.models.config import AppConfig
from syscat.models.metrics import Metric as M
from syscat.models.metrics import ProcessInfo, Reading
from syscat.monitoring.history import MetricHistory
from syscat.monitoring.providers.base import Provider
from syscat.monitoring.providers.psutil import PsutilProvider
from syscat.monitoring.registry import ProviderRegistry
from syscat.services.data import delete_data
from syscat.services.export import export_session


class Fake(Provider):
    def __init__(self, name, result):
        self.name = name
        self.metrics = frozenset(result)
        self.result = result
        self.calls = []

    def collect(self, requested):
        self.calls.append(requested)
        return self.result


def test_config_roundtrip_and_validation():
    c = AppConfig()
    assert AppConfig.model_validate_json(c.model_dump_json()) == c
    with pytest.raises(ValidationError):
        AppConfig(interval=-1)


def test_registry_fallback_and_no_duplicate_requests():
    first = Fake("first", {M.CPU: 0, M.GPU: None})
    second = Fake("second", {M.CPU: 20, M.GPU: 42})
    registry = ProviderRegistry([first, second])
    results = {
        r.metric: r
        for r in registry.collect({M.CPU, M.GPU, M.FPS}, {M.CPU, M.GPU, M.FPS})
    }
    assert results[M.CPU].value == 0
    assert results[M.GPU].provider == "second"
    assert results[M.FPS].value is None
    assert second.calls == [{M.GPU}]
    registry.collect(set(), set())
    assert len(first.calls) == 1


def test_rates_warmup_and_reset():
    p = PsutilProvider()
    with patch(
        "syscat.monitoring.providers.psutil.time.monotonic", side_effect=[1, 3, 4]
    ):
        assert p.rates("net", (0, 0)) == (None, None)
        assert p.rates("net", (2_000_000, 4_000_000)) == (1, 2)
        assert p.rates("net", (0, 0)) == (None, None)


def test_history_expiration():
    h = MetricHistory(seconds=3600)
    h.append(Reading(metric=M.CPU, timestamp=time.time() - 4000, value=20))
    h.append(Reading(metric=M.CPU, timestamp=time.time(), value=40))
    assert [r.value for r in h.get(M.CPU)] == [40]


def test_orm_and_exports(tmp_path):
    db = DatabaseManager(tmp_path / "db", "0.1.0")
    try:
        with db.sessions() as s:
            version = s.get(DatabaseVersion, 1)

            assert version is not None
            assert version.schema_version == 1
        repo = RecordingRepository(db)
        repo.start("abc", "Example", 1)
        repo.append(
            "abc",
            [
                Reading(metric=M.CPU, timestamp=2, value=22, provider="psutil"),
                Reading(
                    metric=M.PROCESSES,
                    timestamp=2,
                    value=(ProcessInfo(pid=5, name="test"),),
                ),
            ],
        )
        repo.stop("abc", 3)
        assert repo.list()[0].ended_at == 3
        export_session(repo, "abc", tmp_path / "data.json")
        export_session(repo, "abc", tmp_path / "data.csv")
        data = json.loads((tmp_path / "data.json").read_text())
        assert data[0]["value"] == 22 and data[1]["value"][0]["pid"] == 5
        with (tmp_path / "data.csv").open() as f:
            assert len(list(csv.DictReader(f))) == 2
        repo.clear()
        assert repo.list() == []
    finally:
        db.close()


def test_delete_guard(tmp_path):
    with pytest.raises(ValueError):
        delete_data(tmp_path)
    assert tmp_path.exists()


def test_provider_failure_uses_fallback():
    class Broken(Fake):
        def collect(self, requested):
            raise RuntimeError("sensor failed")

    good = Fake("good", {M.GPU: 12})
    registry = ProviderRegistry([Broken("broken", {M.GPU: 0}), good])
    assert registry.collect({M.GPU}, {M.GPU})[0].value == 12
    assert "broken" in registry.retry_at


def test_interrupted_recording_recovery(tmp_path):
    db = DatabaseManager(tmp_path, "0.1.0")
    repo = RecordingRepository(db)
    repo.start("interrupted", "Interrupted", 10)
    repo.append("interrupted", [Reading(metric=M.CPU, timestamp=15, value=20)])
    db.close()
    db = DatabaseManager(tmp_path, "0.1.0")
    try:
        assert RecordingRepository(db).list()[0].ended_at == 15
    finally:
        db.close()
