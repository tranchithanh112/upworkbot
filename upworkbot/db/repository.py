import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite

from upworkbot.state import JobState, validate_transition

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class JobRepository:
    def __init__(self, db_path: str):
        self._db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def init(self) -> None:
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row
        schema = SCHEMA_PATH.read_text()
        await self._db.executescript(schema)
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()

    @property
    def db(self) -> aiosqlite.Connection:
        assert self._db is not None, "Call init() first"
        return self._db

    async def create_job(self, **fields: Any) -> str:
        job_id = fields.pop("id", str(uuid.uuid4()))
        fields["id"] = job_id
        fields.setdefault("state", JobState.NEW)
        fields.setdefault("created_at", datetime.now(timezone.utc).isoformat())
        fields.setdefault("updated_at", fields["created_at"])

        columns = ", ".join(fields.keys())
        placeholders = ", ".join(["?"] * len(fields))
        await self.db.execute(
            f"INSERT INTO jobs ({columns}) VALUES ({placeholders})",
            list(fields.values()),
        )
        await self.db.commit()
        return job_id

    async def get_job(self, job_id: str) -> dict[str, Any] | None:
        cursor = await self.db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def get_jobs_by_state(self, state: str) -> list[dict[str, Any]]:
        cursor = await self.db.execute(
            "SELECT * FROM jobs WHERE state = ? ORDER BY created_at DESC",
            (state,),
        )
        return [dict(row) for row in await cursor.fetchall()]

    async def job_exists(self, upwork_url: str) -> bool:
        cursor = await self.db.execute(
            "SELECT 1 FROM jobs WHERE upwork_url = ?", (upwork_url,)
        )
        return await cursor.fetchone() is not None

    async def update_state(self, job_id: str, new_state: str) -> None:
        job = await self.get_job(job_id)
        if job is None:
            raise ValueError(f"Job {job_id} not found")

        current = job["state"]
        if not validate_transition(current, new_state):
            raise ValueError(
                f"Invalid transition: {current} -> {new_state}"
            )

        await self.db.execute(
            "UPDATE jobs SET state = ?, updated_at = ? WHERE id = ?",
            (new_state, datetime.now(timezone.utc).isoformat(), job_id),
        )
        await self.db.commit()

    async def update_job(self, job_id: str, **fields: Any) -> None:
        fields["updated_at"] = datetime.now(timezone.utc).isoformat()
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        await self.db.execute(
            f"UPDATE jobs SET {set_clause} WHERE id = ?",
            [*fields.values(), job_id],
        )
        await self.db.commit()

    async def mark_expired(self, days: int = 14) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        cursor = await self.db.execute(
            "UPDATE jobs SET state = ?, updated_at = ? "
            "WHERE state = ? AND updated_at < ?",
            (
                JobState.EXPIRED,
                datetime.now(timezone.utc).isoformat(),
                JobState.WAITING_ACCEPTANCE,
                cutoff,
            ),
        )
        await self.db.commit()
        return cursor.rowcount

    async def log_scan(self, jobs_found: int, jobs_matched: int, jobs_new: int) -> None:
        await self.db.execute(
            "INSERT INTO scan_log (jobs_found, jobs_matched, jobs_new) VALUES (?, ?, ?)",
            (jobs_found, jobs_matched, jobs_new),
        )
        await self.db.commit()

    async def get_recent_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        cursor = await self.db.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        return [dict(row) for row in await cursor.fetchall()]
