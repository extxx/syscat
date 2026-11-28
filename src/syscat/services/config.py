import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from ..models.config import AppConfig

log = logging.getLogger(__name__)


class ConfigService(QObject):
    changed = Signal()

    def __init__(self, path: Path):
        super().__init__()
        self.path = path
        self.value = AppConfig()
        if path.exists():
            try:
                self.value = AppConfig.model_validate_json(path.read_text())
            except (OSError, ValueError):
                log.exception("Invalid configuration; using defaults")
                try:
                    path.replace(path.with_suffix(".invalid.json"))
                except OSError:
                    log.exception("Could not preserve invalid config")

    def save(self) -> None:
        validated = AppConfig.model_validate(self.value.model_dump())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(validated.model_dump_json(indent=2))
        temp.replace(self.path)
        self.value = validated
        self.changed.emit()

    def reset(self) -> None:
        self.value = AppConfig()
        self.save()
