from sqlalchemy import delete, select

from .models import MetricSample, RecordingSession


class RecordingRepository:
    def __init__(self, db):
        self.db = db

    def start(self, session_id, name, timestamp):
        with self.db.sessions.begin() as s:
            s.add(RecordingSession(id=session_id, name=name, started_at=timestamp))

    def append(self, session_id, readings):
        with self.db.sessions.begin() as s:
            s.add_all(
                [
                    MetricSample(
                        session_id=session_id,
                        timestamp=r.timestamp,
                        metric=r.metric.value,
                        payload=r.model_dump_json(),
                    )
                    for r in readings
                ]
            )

    def stop(self, session_id, timestamp):
        with self.db.sessions.begin() as s:
            row = s.get(RecordingSession, session_id)
            if row:
                row.ended_at = timestamp

    def list(self):
        with self.db.sessions() as s:
            return list(
                s.scalars(
                    select(RecordingSession).order_by(
                        RecordingSession.started_at.desc()
                    )
                )
            )

    def samples(self, session_id):
        with self.db.sessions() as s:
            query = (
                select(MetricSample)
                .where(MetricSample.session_id == session_id)
                .order_by(MetricSample.id)
                .execution_options(yield_per=500)
            )
            for row in s.scalars(query):
                yield row.payload

    def clear(self):
        with self.db.sessions.begin() as s:
            s.execute(delete(MetricSample))
            s.execute(delete(RecordingSession))
