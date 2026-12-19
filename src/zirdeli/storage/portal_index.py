"""SQLite read model for the portal.

Report HTML and JSON files stay the source of truth. This index copies
summaries and the JSON text so the portal can list and open them quickly.
Reading or updating the index does not write those report files.
"""

import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

JSON_REPORT = re.compile(r"report_[a-z0-9_.-]+_\d{8}_\d{6}\.json")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    name TEXT PRIMARY KEY,
    target TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT '',
    started_at TEXT,
    finished_at TEXT,
    requests INTEGER NOT NULL DEFAULT 0,
    errors INTEGER NOT NULL DEFAULT 0,
    rps REAL NOT NULL DEFAULT 0,
    avg_ms REAL NOT NULL DEFAULT 0,
    p95_ms REAL NOT NULL DEFAULT 0,
    apdex REAL NOT NULL DEFAULT 0,
    stopped TEXT NOT NULL DEFAULT '',
    source_mtime_ns INTEGER NOT NULL DEFAULT 0,
    document TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS live (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    target TEXT NOT NULL,
    mode TEXT NOT NULL,
    started_at TEXT NOT NULL,
    requests INTEGER NOT NULL DEFAULT 0,
    errors INTEGER NOT NULL DEFAULT 0,
    rps REAL NOT NULL DEFAULT 0,
    avg_ms REAL NOT NULL DEFAULT 0,
    p95_ms REAL NOT NULL DEFAULT 0,
    elapsed REAL NOT NULL DEFAULT 0
);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _int(value, default: int = 0) -> int:
    if isinstance(value, bool) or value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _float(value, default: float = 0.0) -> float:
    if isinstance(value, bool) or value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _optional_float(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _summary(text: str) -> dict:
    data = json.loads(text)
    stress = data.get("stress") if isinstance(data, dict) else None
    if not isinstance(stress, dict):
        stress = {}
    target = data.get("base_url") if isinstance(data, dict) else ""
    mode = stress.get("stress_mode")
    stopped = stress.get("stopped_reason")
    return {
        "target": target if isinstance(target, str) else "",
        "mode": mode if isinstance(mode, str) else "",
        "started_at": data.get("test_start_utc") if isinstance(data, dict) else None,
        "finished_at": data.get("test_end_utc") if isinstance(data, dict) else None,
        "requests": _int(stress.get("total_requests")),
        "errors": _int(stress.get("error_count")),
        "rps": _float(stress.get("actual_rps")),
        "avg_ms": _float(stress.get("avg_response_time_ms")),
        "p95_ms": _float(stress.get("percentile_p95_ms")),
        "apdex": _float(stress.get("apdex_score")),
        "stopped": stopped if isinstance(stopped, str) else "",
    }


class PortalIndex:
    """Summaries and JSON copies for portal pages. One row is the live run."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "portal.sqlite"
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("PRAGMA busy_timeout=2000")
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def sync(self) -> None:
        """Copy new or changed report JSON into the index. Files are only read."""
        root = self.directory.resolve()
        found: list[Path] = []
        for path in self.directory.glob("report_*.json"):
            if path.is_symlink() or not path.is_file() or not JSON_REPORT.fullmatch(path.name):
                continue
            if not path.resolve().is_relative_to(root):
                continue
            found.append(path)
        with self._lock:
            known = {
                row["name"]: row["source_mtime_ns"]
                for row in self._db.execute("SELECT name, source_mtime_ns FROM reports")
            }
            keep: list[str] = []
            for path in found:
                stem = path.stem
                mtime = path.stat().st_mtime_ns
                if known.get(stem) == mtime:
                    keep.append(stem)
                    continue
                try:
                    text = path.read_text(encoding="utf-8")
                    json.loads(text)
                except (OSError, UnicodeError, json.JSONDecodeError):
                    continue
                self._upsert(stem, text, mtime)
                keep.append(stem)
            if keep:
                marks = ",".join("?" * len(keep))
                self._db.execute(f"DELETE FROM reports WHERE name NOT IN ({marks})", keep)
            else:
                self._db.execute("DELETE FROM reports")
            self._db.commit()

    def store(self, path: Path, text: str) -> None:
        """Index one report from text already read by the caller."""
        json.loads(text)
        mtime = path.stat().st_mtime_ns
        with self._lock:
            self._upsert(path.stem, text, mtime)
            self._db.commit()

    def begin(self, target: str, mode: str) -> None:
        with self._lock:
            self._db.execute(
                """
                INSERT INTO live (
                    id, target, mode, started_at, requests, errors, rps, avg_ms, p95_ms, elapsed
                ) VALUES (1, ?, ?, ?, 0, 0, 0, 0, 0, 0)
                ON CONFLICT(id) DO UPDATE SET
                    target = excluded.target,
                    mode = excluded.mode,
                    started_at = excluded.started_at,
                    requests = 0,
                    errors = 0,
                    rps = 0,
                    avg_ms = 0,
                    p95_ms = 0,
                    elapsed = 0
                """,
                (target, mode, _utc_now()),
            )
            self._db.commit()

    def observe(self, event: dict) -> None:
        """Update the live summary. Finished report rows are left unchanged."""
        if not isinstance(event, dict) or event.get("done"):
            return
        source = event["live"] if isinstance(event.get("live"), dict) else event
        if "requests" not in source:
            return
        with self._lock:
            self._db.execute(
                """
                UPDATE live SET
                    requests = ?,
                    errors = ?,
                    rps = ?,
                    avg_ms = COALESCE(?, avg_ms),
                    p95_ms = COALESCE(?, p95_ms),
                    elapsed = COALESCE(?, elapsed)
                WHERE id = 1
                """,
                (
                    _int(source.get("requests")),
                    _int(source.get("errors")),
                    _float(source.get("rps")),
                    _optional_float(source.get("avg")),
                    _optional_float(source.get("p95")),
                    _optional_float(source.get("elapsed")),
                ),
            )
            self._db.commit()

    def end(self) -> None:
        with self._lock:
            self._db.execute("DELETE FROM live")
            self._db.commit()

    def forget(self, name: str) -> None:
        with self._lock:
            self._db.execute("DELETE FROM reports WHERE name = ?", (name,))
            self._db.commit()

    def runs(self) -> list[dict]:
        with self._lock:
            live = self._db.execute("SELECT * FROM live WHERE id = 1").fetchone()
            rows = self._db.execute(
                """
                SELECT name, target, mode, started_at, finished_at, requests, errors,
                       rps, avg_ms, p95_ms, apdex, stopped
                FROM reports
                ORDER BY started_at DESC, name DESC
                """
            ).fetchall()
        items = []
        if live is not None:
            items.append(
                {
                    "name": "",
                    "target": live["target"],
                    "mode": live["mode"],
                    "started_at": live["started_at"],
                    "finished_at": None,
                    "requests": live["requests"],
                    "errors": live["errors"],
                    "rps": live["rps"],
                    "avg_ms": live["avg_ms"],
                    "p95_ms": live["p95_ms"],
                    "apdex": 0,
                    "stopped": "",
                    "status": "running",
                }
            )
        for row in rows:
            item = dict(row)
            item["status"] = "done"
            items.append(item)
        return items

    def document(self, name: str) -> str | None:
        with self._lock:
            row = self._db.execute(
                "SELECT document FROM reports WHERE name = ?", (name,)
            ).fetchone()
        if row is None:
            return None
        return row["document"]

    def _upsert(self, name: str, text: str, mtime: int) -> None:
        fields = _summary(text)
        self._db.execute(
            """
            INSERT INTO reports (
                name, target, mode, started_at, finished_at, requests, errors, rps,
                avg_ms, p95_ms, apdex, stopped, source_mtime_ns, document
            ) VALUES (
                :name, :target, :mode, :started_at, :finished_at, :requests, :errors,
                :rps, :avg_ms, :p95_ms, :apdex, :stopped, :mtime, :document
            )
            ON CONFLICT(name) DO UPDATE SET
                target = excluded.target,
                mode = excluded.mode,
                started_at = excluded.started_at,
                finished_at = excluded.finished_at,
                requests = excluded.requests,
                errors = excluded.errors,
                rps = excluded.rps,
                avg_ms = excluded.avg_ms,
                p95_ms = excluded.p95_ms,
                apdex = excluded.apdex,
                stopped = excluded.stopped,
                source_mtime_ns = excluded.source_mtime_ns,
                document = excluded.document
            """,
            {"name": name, "mtime": mtime, "document": text, **fields},
        )
