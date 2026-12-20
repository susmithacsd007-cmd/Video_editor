import sqlite3
from contextlib import closing
from pathlib import Path


class Projects:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "projects.sqlite"
        self.query("""CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, aspect TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, revision INTEGER DEFAULT 0,
            state_json TEXT DEFAULT '{"tracks":[],"transitions":[],"markers":[]}'
        )""")

    def query(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(sql, args)]

    def create(self, key, name, aspect):
        self.query("INSERT INTO projects(id,name,aspect) VALUES(?,?,?)", (key, name, aspect))
        return self.get(key)

    def get(self, key):
        rows = self.query("SELECT * FROM projects WHERE id=?", (key,))
        return rows[0] if rows else None

    def recent(self):
        return self.query("SELECT * FROM projects ORDER BY created_at DESC, rowid DESC")

