"""Database connection and schema for PlaneBot."""

import aiosqlite
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS guild_config (
    guild_id INTEGER PRIMARY KEY,
    channel_id INTEGER,
    workspace_slug TEXT,
    project_id TEXT,
    threshold_hours INTEGER NOT NULL DEFAULT 24,
    timezone TEXT NOT NULL DEFAULT 'UTC'
);

CREATE TABLE IF NOT EXISTS notifications_sent (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    work_item_id TEXT NOT NULL,
    target_date TEXT NOT NULL,
    threshold_hours INTEGER NOT NULL,
    kind TEXT NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(guild_id, work_item_id, target_date, threshold_hours, kind)
);

CREATE INDEX IF NOT EXISTS idx_notifications_lookup 
ON notifications_sent(guild_id, work_item_id, target_date, threshold_hours, kind);
"""


async def init_db(db_path: str) -> aiosqlite.Connection:
    """Initialize database with schema."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(db_path)
    await conn.executescript(SCHEMA)

    async with conn.execute("PRAGMA table_info(guild_config)") as cursor:
        columns = [row[1] for row in await cursor.fetchall()]
    if "check_interval_minutes" not in columns:
        await conn.execute(
            "ALTER TABLE guild_config ADD COLUMN check_interval_minutes INTEGER NOT NULL DEFAULT 30"
        )
        await conn.commit()

    return conn
