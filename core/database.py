"""SQLite storage for SENTINEL events and persistent intelligence samples."""
from contextlib import closing
import csv
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

DB_PATH = Path(__file__).resolve().parent.parent / "sentinel.db"


class EventStore:
    def __init__(self, db_path=DB_PATH):
        self.db_path = str(db_path)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    def _initialize(self):
        with closing(self._connect()) as con:
            with con:
                con.execute("""CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL
                )""")
                con.execute("""CREATE TABLE IF NOT EXISTS performance_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    cpu REAL NOT NULL,
                    memory REAL NOT NULL,
                    disk REAL NOT NULL
                )""")
                con.execute("""CREATE TABLE IF NOT EXISTS traffic_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    download_rate REAL NOT NULL,
                    upload_rate REAL NOT NULL,
                    total_received INTEGER NOT NULL,
                    total_sent INTEGER NOT NULL
                )""")
                con.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_perf_timestamp ON performance_samples(timestamp)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_traffic_timestamp ON traffic_samples(timestamp)")

    @staticmethod
    def _stamp(value=None):
        if value is None:
            value = datetime.now()
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        return str(value)

    def add_event(self, category, message, severity="INFO"):
        stamp = self._stamp()
        with closing(self._connect()) as con:
            with con:
                con.execute(
                    "INSERT INTO events(timestamp, category, severity, message) VALUES (?, ?, ?, ?)",
                    (stamp, str(category), str(severity).upper(), str(message))
                )

    def get_events(self, limit=500, search="", since=None):
        clauses = []
        params = []
        if since is not None:
            clauses.append("timestamp >= ?")
            params.append(self._stamp(since))
        if search.strip():
            pattern = "%" + search.strip() + "%"
            clauses.append("(category LIKE ? OR severity LIKE ? OR message LIKE ?)")
            params.extend((pattern, pattern, pattern))
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = ""
        if limit is not None:
            limit_sql = " LIMIT ?"
            params.append(int(limit))
        sql = f"SELECT timestamp, category, severity, message FROM events{where_sql} ORDER BY id DESC{limit_sql}"
        with closing(self._connect()) as con:
            rows = con.execute(sql, tuple(params)).fetchall()
        return rows

    def add_performance_sample(self, timestamp, cpu, memory, disk):
        with closing(self._connect()) as con:
            with con:
                con.execute(
                    "INSERT INTO performance_samples(timestamp, cpu, memory, disk) VALUES (?, ?, ?, ?)",
                    (self._stamp(timestamp), float(cpu), float(memory), float(disk))
                )

    def add_traffic_sample(self, timestamp, download_rate, upload_rate, total_received, total_sent):
        with closing(self._connect()) as con:
            with con:
                con.execute(
                    """INSERT INTO traffic_samples(timestamp, download_rate, upload_rate, total_received, total_sent)
                       VALUES (?, ?, ?, ?, ?)""",
                    (self._stamp(timestamp), max(0.0, float(download_rate)), max(0.0, float(upload_rate)),
                     max(0, int(total_received)), max(0, int(total_sent)))
                )

    def get_performance_samples(self, hours=24, limit=25000):
        cutoff = self._stamp(datetime.now() - timedelta(hours=max(1, int(hours))))
        with closing(self._connect()) as con:
            rows = con.execute(
                """SELECT timestamp, cpu, memory, disk FROM performance_samples
                   WHERE timestamp >= ? ORDER BY timestamp DESC, id DESC LIMIT ?""",
                (cutoff, int(limit))
            ).fetchall()
        rows.reverse()
        return rows

    def get_traffic_samples(self, hours=24, limit=25000):
        cutoff = self._stamp(datetime.now() - timedelta(hours=max(1, int(hours))))
        with closing(self._connect()) as con:
            rows = con.execute(
                """SELECT timestamp, download_rate, upload_rate, total_received, total_sent
                   FROM traffic_samples WHERE timestamp >= ? ORDER BY timestamp DESC, id DESC LIMIT ?""",
                (cutoff, int(limit))
            ).fetchall()
        rows.reverse()
        return rows

    def sample_counts(self):
        with closing(self._connect()) as con:
            performance = con.execute("SELECT COUNT(*) FROM performance_samples").fetchone()[0]
            traffic = con.execute("SELECT COUNT(*) FROM traffic_samples").fetchone()[0]
        return {"performance": performance, "traffic": traffic}

    def export_csv(self, destination):
        rows = self.get_events(limit=100000)
        with open(destination, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Timestamp", "Category", "Severity", "Message"])
            writer.writerows(rows)
        return len(rows)
