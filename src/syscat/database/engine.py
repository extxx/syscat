import time
from pathlib import Path

from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import sessionmaker

from .models import Base, DatabaseVersion, RecordingSession

SCHEMA_VERSION = 1


class DatabaseManager:
    def __init__(self, directory: Path, app_version: str):
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"syscat_v{SCHEMA_VERSION}.db"
        self.engine = create_engine(URL.create("sqlite", database=str(path)))
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
        try:
            Base.metadata.create_all(self.engine)
            with self.sessions.begin() as s:
                version = s.get(DatabaseVersion, 1)
                if version is None:
                    s.add(
                        DatabaseVersion(
                            id=1,
                            schema_version=SCHEMA_VERSION,
                            application_version=app_version,
                            created_at=time.time(),
                        )
                    )
                elif version.schema_version != SCHEMA_VERSION:
                    raise RuntimeError("Database schema mismatch")
                # Recover sessions interrupted by a previous unexpected shutdown.
                for recording in s.scalars(
                    select(RecordingSession).where(RecordingSession.ended_at.is_(None))
                ):
                    from sqlalchemy import func

                    from .models import MetricSample

                    last = s.scalar(
                        select(func.max(MetricSample.timestamp)).where(
                            MetricSample.session_id == recording.id
                        )
                    )
                    recording.ended_at = last or recording.started_at
        except Exception:
            self.engine.dispose()
            raise

    def close(self):
        self.engine.dispose()
