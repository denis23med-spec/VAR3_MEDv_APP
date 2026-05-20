import json
import aiosqlite
from pathlib import Path
from app.config import BASE_DIR

DB_PATH = BASE_DIR / "novels.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT NOT NULL DEFAULT 'pending',
                progress INTEGER NOT NULL DEFAULT 0,
                message TEXT NOT NULL DEFAULT '',
                novel_id TEXT,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS novels (
                novel_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                subject TEXT NOT NULL,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        await db.commit()


async def upsert_job(job_id: str, **kwargs):
    fields = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [job_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"INSERT OR IGNORE INTO jobs (job_id) VALUES (?)", [job_id]
        )
        if fields:
            await db.execute(f"UPDATE jobs SET {fields} WHERE job_id = ?", values)
        await db.commit()


async def get_job(job_id: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM jobs WHERE job_id = ?", [job_id]) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def save_novel(novel_id: str, title: str, subject: str, data: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO novels (novel_id, title, subject, data) VALUES (?, ?, ?, ?)",
            [novel_id, title, subject, json.dumps(data, ensure_ascii=False)],
        )
        await db.commit()


async def get_novel(novel_id: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM novels WHERE novel_id = ?", [novel_id]) as cur:
            row = await cur.fetchone()
            if not row:
                return None
            result = dict(row)
            result["data"] = json.loads(result["data"])
            return result


async def list_novels() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT novel_id, title, subject, created_at FROM novels ORDER BY created_at DESC"
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]
