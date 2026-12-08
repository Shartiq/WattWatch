import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


SAMPLE_INTERVAL = 30
FIELD_MAX_AGE = 30
MAX_SAMPLE_GAP = 75
FIELDS = {
    "battery_pct": "battery",
    "total_input_power": "input_w",
    "total_output_power": "output_w",
    "temperature": "temperature",
}


@dataclass(frozen=True, slots=True)
class Sample:
    timestamp: float
    session: str
    battery: float | None = None
    input_w: float | None = None
    output_w: float | None = None
    temperature: float | None = None


class HistoryStore:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection, connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS samples (
                    id INTEGER PRIMARY KEY,
                    timestamp REAL NOT NULL,
                    session TEXT NOT NULL,
                    battery REAL,
                    input_w REAL,
                    output_w REAL,
                    temperature REAL
                )
            """)
            connection.execute("CREATE INDEX IF NOT EXISTS samples_time ON samples(timestamp)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=1)

    def add(self, sample: Sample) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute(
                "INSERT INTO samples (timestamp, session, battery, input_w, output_w, temperature)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (sample.timestamp, sample.session, sample.battery, sample.input_w,
                 sample.output_w, sample.temperature),
            )

    def between(self, start: float, end: float) -> list[Sample]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT timestamp, session, battery, input_w, output_w, temperature FROM samples"
                " WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp, id",
                (start, end),
            )
            return [Sample(*row) for row in rows]


class HistoryRecorder:
    """Record station observations at most once per interval, outside the GUI."""

    def __init__(self, store: HistoryStore):
        self.store = store
        self.reset()

    def reset(self) -> None:
        self._session = uuid4().hex
        self._last: tuple[float, float] | None = None
        self._fields: dict[str, tuple[float, float]] = {}

    def observe(self, fields: dict[str, object], now: float, timestamp: float) -> None:
        observed = {
            column: (float(value), now)
            for name, column in FIELDS.items()
            if type(value := fields.get(name)) in (int, float)
        }
        if not observed:
            return

        if self._last is not None:
            last_now, last_timestamp = self._last
            if abs((timestamp - last_timestamp) - (now - last_now)) > 5:
                self.reset()
        self._fields.update(observed)
        if self._last is not None and now - self._last[0] < SAMPLE_INTERVAL:
            return

        current = {
            column: value
            for column, (value, observed_at) in self._fields.items()
            if now - observed_at <= FIELD_MAX_AGE
        }
        self._last = now, timestamp
        self.store.add(Sample(timestamp, self._session, **current))
