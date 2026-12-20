import sqlite3
import json
from contextlib import closing
from pathlib import Path


class Projects:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "projects.sqlite"
        self.query("CREATE TABLE IF NOT EXISTS reports(asset TEXT PRIMARY KEY, result TEXT NOT NULL)")
        self.query("""CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, aspect TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, revision INTEGER DEFAULT 0,
            state_json TEXT DEFAULT '{"tracks":[],"transitions":[],"markers":[]}'
        )""")

        self.query("""CREATE TABLE IF NOT EXISTS assets(
            id TEXT PRIMARY KEY, project_id TEXT REFERENCES projects(id),
            metadata TEXT NOT NULL)""")

    def library(self, key):
        return [json.loads(row["metadata"]) for row in self.query(
            "SELECT metadata FROM assets WHERE project_id=? ORDER BY rowid DESC", (key,))]

    def asset(self, key, asset_id):
        rows = self.query("SELECT metadata FROM assets WHERE project_id=? AND id=?", (key, asset_id))
        return json.loads(rows[0]["metadata"]) if rows else None

    def add_media(self, asset):
        self.query("INSERT INTO assets VALUES(?,?,?)",
                   (asset.id, asset.project_id, asset.model_dump_json()))

    def query(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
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

