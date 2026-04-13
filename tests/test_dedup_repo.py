"""Tests for SQLite repositories."""

import pytest
import aiosqlite
import tempfile
import os

from planebot.store.db import init_db, SCHEMA
from planebot.store.repos import ConfigRepo, NotificationRepo, GuildConfig


@pytest.fixture
async def db_conn():
    """Provide a connected database."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    conn = await init_db(db_path)
    yield conn

    await conn.close()
    os.unlink(db_path)


class TestConfigRepo:
    """Test guild configuration repository."""

    @pytest.mark.asyncio
    async def test_get_nonexistent(self, db_conn):
        """Should return None for non-existent guild."""
        repo = ConfigRepo(db_conn)
        result = await repo.get(12345)
        assert result is None

    @pytest.mark.asyncio
    async def test_set_and_get_channel(self, db_conn):
        """Should set and retrieve channel."""
        repo = ConfigRepo(db_conn)
        await repo.set_channel(12345, 67890)

        config = await repo.get(12345)
        assert config is not None
        assert config.guild_id == 12345
        assert config.channel_id == 67890
        assert config.threshold_hours == 24
        assert config.timezone == "UTC"

    @pytest.mark.asyncio
    async def test_set_and_get_project(self, db_conn):
        """Should set and retrieve project."""
        repo = ConfigRepo(db_conn)
        await repo.set_project(12345, "my-workspace", "proj-uuid-123")

        config = await repo.get(12345)
        assert config.workspace_slug == "my-workspace"
        assert config.project_id == "proj-uuid-123"

    @pytest.mark.asyncio
    async def test_set_and_get_threshold(self, db_conn):
        """Should set and retrieve threshold."""
        repo = ConfigRepo(db_conn)
        await repo.set_threshold(12345, 48)

        config = await repo.get(12345)
        assert config.threshold_hours == 48

    @pytest.mark.asyncio
    async def test_set_and_get_timezone(self, db_conn):
        """Should set and retrieve timezone."""
        repo = ConfigRepo(db_conn)
        await repo.set_timezone(12345, "Asia/Jakarta")

        config = await repo.get(12345)
        assert config.timezone == "Asia/Jakarta"

    @pytest.mark.asyncio
    async def test_update_preserves_other_fields(self, db_conn):
        """Updating one field should preserve others."""
        repo = ConfigRepo(db_conn)
        await repo.set_channel(12345, 100)
        await repo.set_project(12345, "workspace", "project")
        await repo.set_threshold(12345, 12)

        config = await repo.get(12345)
        assert config.channel_id == 100
        assert config.workspace_slug == "workspace"
        assert config.project_id == "project"
        assert config.threshold_hours == 12


class TestNotificationRepo:
    """Test notification deduplication repository."""

    @pytest.mark.asyncio
    async def test_was_sent_initially_false(self, db_conn):
        """Should return False for unsent notification."""
        repo = NotificationRepo(db_conn)
        result = await repo.was_sent(12345, "item-1", "2026-04-15", 24, "upcoming")
        assert result is False

    @pytest.mark.asyncio
    async def test_mark_and_check_sent(self, db_conn):
        """Should mark notification as sent and detect it."""
        repo = NotificationRepo(db_conn)
        await repo.mark_sent(12345, "item-1", "2026-04-15", 24, "upcoming")

        result = await repo.was_sent(12345, "item-1", "2026-04-15", 24, "upcoming")
        assert result is True

    @pytest.mark.asyncio
    async def test_different_kinds_not_deduped(self, db_conn):
        """Upcoming and overdue should be separate notifications."""
        repo = NotificationRepo(db_conn)
        await repo.mark_sent(12345, "item-1", "2026-04-15", 24, "upcoming")

        overdue_sent = await repo.was_sent(12345, "item-1", "2026-04-15", 24, "overdue")
        assert overdue_sent is False

    @pytest.mark.asyncio
    async def test_different_items_not_deduped(self, db_conn):
        """Different work items should be separate."""
        repo = NotificationRepo(db_conn)
        await repo.mark_sent(12345, "item-1", "2026-04-15", 24, "upcoming")

        item2_sent = await repo.was_sent(12345, "item-2", "2026-04-15", 24, "upcoming")
        assert item2_sent is False

    @pytest.mark.asyncio
    async def test_different_guilds_not_deduped(self, db_conn):
        """Different guilds should be separate."""
        repo = NotificationRepo(db_conn)
        await repo.mark_sent(11111, "item-1", "2026-04-15", 24, "upcoming")

        guild2_sent = await repo.was_sent(22222, "item-1", "2026-04-15", 24, "upcoming")
        assert guild2_sent is False

    @pytest.mark.asyncio
    async def test_duplicate_mark_raises(self, db_conn):
        """Marking same notification twice should raise integrity error."""
        repo = NotificationRepo(db_conn)
        await repo.mark_sent(12345, "item-1", "2026-04-15", 24, "upcoming")

        with pytest.raises(Exception):
            await repo.mark_sent(12345, "item-1", "2026-04-15", 24, "upcoming")
