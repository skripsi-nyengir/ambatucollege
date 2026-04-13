"""Repository classes for database operations."""

from dataclasses import dataclass
from typing import Optional
import aiosqlite


@dataclass
class GuildConfig:
    """Guild configuration."""

    guild_id: int
    channel_id: Optional[int]
    workspace_slug: Optional[str]
    project_id: Optional[str]
    threshold_hours: int
    timezone: str
    check_interval_minutes: int


class ConfigRepo:
    """Repository for guild configuration."""

    def __init__(self, conn: aiosqlite.Connection):
        self.conn = conn

    async def get(self, guild_id: int) -> Optional[GuildConfig]:
        """Get configuration for a guild."""
        async with self.conn.execute(
            "SELECT guild_id, channel_id, workspace_slug, project_id, threshold_hours, timezone, "
            "check_interval_minutes FROM guild_config WHERE guild_id = ?",
            (guild_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return GuildConfig(*row)
            return None

    async def set_channel(self, guild_id: int, channel_id: int) -> None:
        """Set notification channel for a guild."""
        await self.conn.execute(
            """INSERT INTO guild_config (guild_id, channel_id, threshold_hours, timezone, check_interval_minutes)
            VALUES (?, ?, 24, 'UTC', 30)
            ON CONFLICT(guild_id) DO UPDATE SET channel_id = excluded.channel_id""",
            (guild_id, channel_id),
        )
        await self.conn.commit()

    async def set_project(self, guild_id: int, workspace_slug: str, project_id: str) -> None:
        """Set Plane project for a guild."""
        await self.conn.execute(
            """INSERT INTO guild_config (guild_id, workspace_slug, project_id, threshold_hours, timezone, check_interval_minutes)
            VALUES (?, ?, ?, 24, 'UTC', 30)
            ON CONFLICT(guild_id) DO UPDATE SET
                workspace_slug = excluded.workspace_slug,
                project_id = excluded.project_id""",
            (guild_id, workspace_slug, project_id),
        )
        await self.conn.commit()

    async def set_threshold(self, guild_id: int, threshold_hours: int) -> None:
        """Set threshold hours for a guild."""
        await self.conn.execute(
            """INSERT INTO guild_config (guild_id, threshold_hours, timezone, check_interval_minutes)
            VALUES (?, ?, 'UTC', 30)
            ON CONFLICT(guild_id) DO UPDATE SET threshold_hours = excluded.threshold_hours""",
            (guild_id, threshold_hours),
        )
        await self.conn.commit()

    async def set_timezone(self, guild_id: int, timezone: str) -> None:
        """Set timezone for a guild."""
        await self.conn.execute(
            """INSERT INTO guild_config (guild_id, threshold_hours, timezone, check_interval_minutes)
            VALUES (?, 24, ?, 30)
            ON CONFLICT(guild_id) DO UPDATE SET timezone = excluded.timezone""",
            (guild_id, timezone),
        )
        await self.conn.commit()

    async def set_check_interval(self, guild_id: int, check_interval_minutes: int) -> None:
        """Set check interval minutes for a guild."""
        await self.conn.execute(
            """INSERT INTO guild_config (guild_id, threshold_hours, timezone, check_interval_minutes)
            VALUES (?, 24, 'UTC', ?)
            ON CONFLICT(guild_id) DO UPDATE SET check_interval_minutes = excluded.check_interval_minutes""",
            (guild_id, check_interval_minutes),
        )
        await self.conn.commit()


class NotificationRepo:
    """Repository for notification deduplication."""

    def __init__(self, conn: aiosqlite.Connection):
        self.conn = conn

    async def was_sent(
        self, guild_id: int, work_item_id: str, target_date: str, threshold_hours: int, kind: str
    ) -> bool:
        """Check if a notification was already sent."""
        async with self.conn.execute(
            "SELECT 1 FROM notifications_sent "
            "WHERE guild_id = ? AND work_item_id = ? AND target_date = ? "
            "AND threshold_hours = ? AND kind = ?",
            (guild_id, work_item_id, target_date, threshold_hours, kind),
        ) as cursor:
            return await cursor.fetchone() is not None

    async def mark_sent(
        self, guild_id: int, work_item_id: str, target_date: str, threshold_hours: int, kind: str
    ) -> None:
        """Mark a notification as sent."""
        await self.conn.execute(
            """INSERT INTO notifications_sent 
            (guild_id, work_item_id, target_date, threshold_hours, kind)
            VALUES (?, ?, ?, ?, ?)""",
            (guild_id, work_item_id, target_date, threshold_hours, kind),
        )
        await self.conn.commit()
