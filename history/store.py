import csv
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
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

    def clear(self) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("DELETE FROM samples")

    def prune_before(self, timestamp: float) -> None:
        with closing(self._connect()) as connection, connection:
            connection.execute("DELETE FROM samples WHERE timestamp < ?", (timestamp,))

    @property
    def size_bytes(self) -> int:
        return sum(
            file.stat().st_size for file in (self.path, self.path.with_name(self.path.name + "-wal"))
            if file.exists()
        )

    def export_csv(self, destination: Path, start: float, end: float, *, statistics: bool = False) -> None:
        if destination.resolve() == self.path.resolve() or destination.suffix.lower() != ".csv":
            raise ValueError("Choose a CSV destination outside the history database.")
        if statistics:
            from dataclasses import asdict
            from history.statistics import summarize

            values = asdict(summarize(self.between(start - MAX_SAMPLE_GAP, end), start, end))
            with destination.open("w", newline="", encoding="utf-8-sig") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(values))
                writer.writeheader()
                writer.writerow(values)
            return
        with closing(self._connect()) as connection, destination.open(
            "w", newline="", encoding="utf-8-sig"
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(("recorded_at_utc", "session", "battery_pct", "input_w", "output_w", "temperature_c"))
            for ts, *fields in connection.execute(
                "SELECT timestamp, session, battery, input_w, output_w, temperature FROM samples"
                " WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp, id", (start, end)
            ):
                writer.writerow((datetime.fromtimestamp(ts, timezone.utc).isoformat(), *fields))


class HistoryRecorder:
    """Record station observations at most once per interval, outside the GUI."""

    def __init__(self, store: HistoryStore):
        self.store = store
        self.policy = (SAMPLE_INTERVAL, 0)
        self._last_prune = float("-inf")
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
        interval, retention_days = self.policy
        if self._last is not None and now - self._last[0] < interval:
            return

        current = {
            column: value
            for column, (value, observed_at) in self._fields.items()
            if now - observed_at <= FIELD_MAX_AGE
        }
        self._last = now, timestamp
        self.store.add(Sample(timestamp, self._session, **current))
        if retention_days and now - self._last_prune >= 3600:
            self._last_prune = now
            self.store.prune_before(timestamp - retention_days * 86400)
