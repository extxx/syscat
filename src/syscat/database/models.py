from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class DatabaseVersion(Base):
    __tablename__ = "database_version"
    id: Mapped[int] = mapped_column(primary_key=True)
    schema_version: Mapped[int] = mapped_column(Integer)
    application_version: Mapped[str] = mapped_column(String)
    created_at: Mapped[float] = mapped_column(Float)


class RecordingSession(Base):
    __tablename__ = "recording_sessions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    started_at: Mapped[float] = mapped_column(Float)
    ended_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    samples: Mapped[list["MetricSample"]] = relationship(cascade="all, delete-orphan")


class MetricSample(Base):
    __tablename__ = "metric_samples"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("recording_sessions.id"), index=True
    )
    timestamp: Mapped[float] = mapped_column(Float)
    metric: Mapped[str] = mapped_column(String)
    payload: Mapped[str] = mapped_column(Text)
