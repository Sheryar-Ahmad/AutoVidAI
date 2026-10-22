"""Durable single-user history; each thread owns its SQLite connection."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from .paths import DATA, initialize


def now():
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path=None):
        initialize()
        self.path = path or DATA / "autovid.db"
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS videos (
                    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL,
                    topic TEXT NOT NULL, status TEXT NOT NULL,
                    progress INTEGER DEFAULT 0, message TEXT DEFAULT '',
                    options TEXT NOT NULL, result TEXT DEFAULT '{}',
                    youtube_id TEXT, upload_state TEXT DEFAULT 'not_uploaded');
                CREATE TABLE IF NOT EXISTS upload_history (
                    id INTEGER PRIMARY KEY, video_id INTEGER NOT NULL,
                    attempted_at TEXT NOT NULL, status TEXT NOT NULL,
                    message TEXT DEFAULT '', post_url TEXT DEFAULT '',
                    FOREIGN KEY(video_id) REFERENCES videos(id));
                CREATE TABLE IF NOT EXISTS trend_cache (
                    category TEXT PRIMARY KEY, topics_json TEXT, fetched_at TEXT);
            """)
            # A killed process cannot finish its old jobs. Keep these reviewable.
            db.execute("UPDATE videos SET status='interrupted', message='Application closed before completion' WHERE status IN ('queued','processing')")
            db.execute("UPDATE videos SET upload_state='unknown' WHERE upload_state='uploading'")

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create(self, options):
        with self.connect() as db:
            cursor = db.execute("INSERT INTO videos(created_at,topic,status,options) VALUES(?,?,'queued',?)",
                                (now(), options["topic"], json.dumps(options)))
            return cursor.lastrowid

    def update(self, video_id, **values):
        allowed = {"status", "progress", "message", "result", "youtube_id", "upload_state"}
        if not values or not values.keys() <= allowed:
            raise ValueError("Invalid history update")
        encoded = {k: json.dumps(v) if k == "result" else v for k, v in values.items()}
        with self.connect() as db:
            db.execute(f"UPDATE videos SET {','.join(k+'=?' for k in encoded)} WHERE id=?",
                       (*encoded.values(), video_id))

    def get(self, video_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM videos WHERE id=?", (video_id,)).fetchone()
        if not row:
            raise ValueError("Video does not exist")
        return self.decode(row)

    @staticmethod
    def decode(row):
        result = dict(row)
        for field in ("options", "result"):
            result[field] = json.loads(result[field])
        return result

    def videos(self):
        with self.connect() as db:
            return [self.decode(row) for row in db.execute("SELECT * FROM videos ORDER BY id DESC")]

    def claim_upload(self, video_id):
        """Atomically guard against double-clicks and uncertain previous uploads."""
        with self.connect() as db:
            cursor = db.execute("UPDATE videos SET upload_state='uploading' WHERE id=? AND status IN ('created','uploaded') AND youtube_id IS NULL AND upload_state IN ('not_uploaded','failed')", (video_id,))
            if cursor.rowcount != 1:
                raise ValueError("Already uploaded, uploading, or outcome unknown. Check YouTube Studio before retrying.")

    def record_upload(self, video_id, status, message="", url=""):
        with self.connect() as db:
            db.execute("INSERT INTO upload_history(video_id,attempted_at,status,message,post_url) VALUES(?,?,?,?,?)",
                       (video_id, now(), status, message, url))

    def uploads(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM upload_history ORDER BY id DESC LIMIT 100")]
