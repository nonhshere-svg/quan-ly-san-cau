"""Lưu sự kiện (xe qua vạch, cảnh báo có người) vào SQLite."""
import os
import sqlite3
import threading
from datetime import datetime, timedelta


class Database:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS crossings (
                    ts TEXT NOT NULL, camera TEXT NOT NULL, line TEXT NOT NULL,
                    object TEXT NOT NULL, direction TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_crossings_ts ON crossings(ts);
                CREATE TABLE IF NOT EXISTS alerts (
                    ts TEXT NOT NULL, camera TEXT NOT NULL, zone TEXT NOT NULL,
                    count INTEGER NOT NULL, image TEXT);
                CREATE INDEX IF NOT EXISTS idx_alerts_ts ON alerts(ts);
                """
            )
            self.conn.commit()

    @staticmethod
    def _now():
        return datetime.now().isoformat(timespec="seconds")

    def add_crossing(self, camera, line, obj, direction):
        with self.lock:
            self.conn.execute(
                "INSERT INTO crossings VALUES (?,?,?,?,?)",
                (self._now(), camera, line, obj, direction),
            )
            self.conn.commit()

    def add_alert(self, camera, zone, count, image):
        with self.lock:
            self.conn.execute(
                "INSERT INTO alerts VALUES (?,?,?,?,?)",
                (self._now(), camera, zone, count, image),
            )
            self.conn.commit()

    def crossing_totals(self, day=None):
        """{(camera, line): {"vao": n, "ra": n}} cho một ngày (mặc định hôm nay)."""
        day = day or datetime.now().date().isoformat()
        start, end = day, (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
        with self.lock:
            rows = self.conn.execute(
                "SELECT camera, line, direction, COUNT(*) FROM crossings "
                "WHERE ts >= ? AND ts < ? GROUP BY camera, line, direction",
                (start, end),
            ).fetchall()
        out = {}
        for cam, line, direction, n in rows:
            out.setdefault((cam, line), {"vao": 0, "ra": 0})[direction] = n
        return out

    def crossing_hourly(self, day=None):
        """[{"gio": 0..23, "vao": n, "ra": n}] cộng tất cả các vạch trong ngày."""
        day = day or datetime.now().date().isoformat()
        end = (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat()
        with self.lock:
            rows = self.conn.execute(
                "SELECT CAST(substr(ts, 12, 2) AS INTEGER), direction, COUNT(*) "
                "FROM crossings WHERE ts >= ? AND ts < ? GROUP BY 1, 2",
                (day, end),
            ).fetchall()
        hours = [{"gio": h, "vao": 0, "ra": 0} for h in range(24)]
        for h, direction, n in rows:
            hours[h][direction] = n
        return hours

    def recent_alerts(self, limit=30):
        with self.lock:
            rows = self.conn.execute(
                "SELECT ts, camera, zone, count, image FROM alerts ORDER BY ts DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(zip(("ts", "camera", "zone", "count", "image"), r)) for r in rows]
