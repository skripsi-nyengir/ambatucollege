"""Monitor cog for deadline checking and notifications."""

import asyncio
from datetime import datetime, timezone

import aiohttp
import discord
from discord.ext import commands, tasks

from planebot.config import Config
from planebot.logging import get_logger
from planebot.monitoring.deadlines import classify_deadline, DeadlineKind
from planebot.plane.client import PlaneClient
from planebot.plane.models import WorkItem
from planebot.store.db import init_db
from planebot.store.repos import ConfigRepo, NotificationRepo

logger = get_logger(__name__)


def create_deadline_embed(
    work_item: WorkItem,
    workspace_slug: str,
    kind: DeadlineKind,
    hours_remaining: float | None,
    plane_web_base: str,
) -> discord.Embed:
    """Create Discord embed for deadline notification."""
    if kind == DeadlineKind.UPCOMING:
        color = discord.Color.orange()
        title = "⏰ Upcoming Deadline"
    else:
        color = discord.Color.red()
        title = "🚨 Overdue Deadline"

    embed = discord.Embed(
        title=title,
        description=f"**{work_item.name}**",
        color=color,
        timestamp=datetime.now(timezone.utc),
    )

    if work_item.target_date:
        embed.add_field(name="Due Date", value=work_item.target_date, inline=True)

    if work_item.priority:
        embed.add_field(name="Priority", value=work_item.priority.capitalize(), inline=True)

    state_name = (
        work_item.state.get("name", "Unknown") if isinstance(work_item.state, dict) else "Unknown"
    )
    embed.add_field(name="State", value=state_name, inline=True)

    if hours_remaining is not None:
        if kind == DeadlineKind.UPCOMING:
            embed.add_field(
                name="Time Remaining",
                value=f"{hours_remaining:.1f} hours",
                inline=True,
            )
        else:
            embed.add_field(
                name="Overdue By",
                value=f"{abs(hours_remaining):.1f} hours",
                inline=True,
            )

    if work_item.assignees:
        assignee_names = [
            a.get("display_name", a.get("email", "Unknown"))
            for a in work_item.assignees
            if isinstance(a, dict)
        ]
        embed.add_field(name="Assignees", value=", ".join(assignee_names[:3]), inline=False)

    if work_item.sequence_id:
        url = f"{plane_web_base}/{workspace_slug}/projects/{work_item.project_id}/issues/{work_item.sequence_id}"
        embed.url = url

    embed.set_footer(text="Plane Deadline Monitor")
    return embed


class MonitorCog(commands.Cog):
    """Cog for monitoring Plane deadlines."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config: Config = bot.config
        self.plane_client = PlaneClient(
            api_key=self.config.plane_api_key, base_url=self.config.plane_api_base
        )
        self.db_path = "/app/data/planebot.db"
        self._db = None
        self._guild_locks: dict[int, asyncio.Lock] = {}
        self._last_check_times: dict[int, datetime] = {}

        self.deadline_check.start()

    async def cog_load(self):
        """Load database on cog initialization."""
        self._db = await init_db(self.db_path)
        logger.info("Monitor cog loaded")

    def cog_unload(self):
        """Cleanup when cog is unloaded."""
        self.deadline_check.cancel()

    def _get_lock(self, guild_id: int) -> asyncio.Lock:
        """Get or create lock for a guild."""
        if guild_id not in self._guild_locks:
            self._guild_locks[guild_id] = asyncio.Lock()
        return self._guild_locks[guild_id]

    @tasks.loop(minutes=1)
    async def deadline_check(self):
        """Check deadlines every minute, respecting per-guild intervals."""
        await self._run_deadline_checks()

    @deadline_check.before_loop
    async def before_deadline_check(self):
        """Wait for bot to be ready before starting."""
        await self.bot.wait_until_ready()

    async def _run_deadline_checks(self, specific_guild_id: int | None = None):
        """Run deadline checks for all guilds or a specific one."""
        if not self._db:
            return

        config_repo = ConfigRepo(self._db)
        notification_repo = NotificationRepo(self._db)

        guild_ids = [specific_guild_id] if specific_guild_id else [g.id for g in self.bot.guilds]

        for guild_id in guild_ids:
            if not guild_id:
                continue

            async with self._get_lock(guild_id):
                try:
                    await self._check_guild_deadlines(guild_id, config_repo, notification_repo)
                except Exception as e:
                    logger.exception(f"Error checking deadlines for guild {guild_id}: {e}")

    async def _check_guild_deadlines(
        self, guild_id: int, config_repo: ConfigRepo, notification_repo: NotificationRepo
    ):
        """Check deadlines for a single guild."""
        logger.info(f"Checking deadlines for guild {guild_id}")
        guild_config = await config_repo.get(guild_id)
        if not guild_config:
            logger.debug(f"No config for guild {guild_id}")
            return

        if not guild_config.channel_id:
            logger.debug(f"No channel set for guild {guild_id}")
            return

        if not guild_config.workspace_slug or not guild_config.project_id:
            logger.debug(f"No project configured for guild {guild_id}")
            return

        channel = self.bot.get_channel(guild_config.channel_id)
        if not channel:
            logger.warning(f"Channel {guild_config.channel_id} not found for guild {guild_id}")
            return

        now = datetime.now(timezone.utc)
        interval = guild_config.check_interval_minutes or 30
        last_check = self._last_check_times.get(guild_id)
        if last_check and (now - last_check).total_seconds() < interval * 60:
            logger.debug(f"Skipping guild {guild_id}: interval not reached")
            return
        work_items_count = 0
        notified_count = {"upcoming": 0, "overdue": 0}

        logger.info(
            f"Fetching work items for {guild_config.workspace_slug}/{guild_config.project_id}"
        )
        try:
            async for work_item in self.plane_client.list_work_items(
                self.bot.session, guild_config.workspace_slug, guild_config.project_id
            ):
                work_items_count += 1
                if work_items_count % 50 == 0:
                    logger.debug(f"Processed {work_items_count} items...")

                if not work_item.target_date:
                    logger.debug(
                        f"Item {work_item.id} ({work_item.name[:30]}...) has no target_date"
                    )
                    continue

                logger.debug(
                    f"Checking item {work_item.id}: target_date={work_item.target_date}, "
                    f"state={work_item.state.get('name') if isinstance(work_item.state, dict) else 'unknown'}"
                )

                result = classify_deadline(
                    work_item.target_date, now, guild_config.timezone, guild_config.threshold_hours
                )

                logger.debug(
                    f"Item {work_item.id}: kind={result.kind}, hours_remaining={result.hours_remaining:.1f}"
                )

                if not result.kind:
                    continue

                already_sent = await notification_repo.was_sent(
                    guild_id=guild_id,
                    work_item_id=work_item.id,
                    target_date=work_item.target_date,
                    threshold_hours=guild_config.threshold_hours,
                    kind=result.kind.value,
                )

                if already_sent:
                    continue

                embed = create_deadline_embed(
                    work_item,
                    guild_config.workspace_slug,
                    result.kind,
                    result.hours_remaining,
                    self.config.plane_web_base,
                )

                try:
                    await channel.send(embed=embed)
                    await notification_repo.mark_sent(
                        guild_id=guild_id,
                        work_item_id=work_item.id,
                        target_date=work_item.target_date,
                        threshold_hours=guild_config.threshold_hours,
                        kind=result.kind.value,
                    )
                    notified_count[result.kind.value] += 1
                except discord.Forbidden:
                    logger.warning(f"Cannot send to channel {guild_config.channel_id}")
                except Exception as e:
                    logger.exception(f"Error sending notification: {e}")

            self._last_check_times[guild_id] = now

            logger.info(
                f"Guild {guild_id}: checked {work_items_count} items, "
                f"notified {notified_count['upcoming']} upcoming, {notified_count['overdue']} overdue"
            )
        except Exception as e:
            logger.exception(f"Error fetching work items for guild {guild_id}: {e}")

    async def run_manual_check(self, guild_id: int) -> dict:
        """Run manual deadline check for a guild.

        Returns:
            Dict with counts for the check
        """
        if not self._db:
            return {"error": "Database not initialized"}

        config_repo = ConfigRepo(self._db)
        guild_config = await config_repo.get(guild_id)

        if not guild_config:
            return {"error": "Guild not configured"}

        logger.info(f"Starting manual check for guild {guild_id}")
        logger.info(f"Workspace: {guild_config.workspace_slug}, Project: {guild_config.project_id}")

        async with self._get_lock(guild_id):
            notification_repo = NotificationRepo(self._db)

            now = datetime.now(timezone.utc)
            work_items_count = 0
            with_due_date = 0
            already_notified = 0
            outside_threshold = 0
            items_detail: list[dict] = []
            channel = (
                self.bot.get_channel(guild_config.channel_id) if guild_config.channel_id else None
            )
            notified_count = {"upcoming": 0, "overdue": 0}

            logger.info("Fetching work items from Plane API...")
            try:
                async for work_item in self.plane_client.list_work_items(
                    self.bot.session, guild_config.workspace_slug, guild_config.project_id
                ):
                    work_items_count += 1

                    if not work_item.target_date:
                        logger.debug(
                            f"Item {work_item.id} ({work_item.name[:30]}...) has no target_date"
                        )
                        continue

                    with_due_date += 1

                    logger.debug(
                        f"Checking item {work_item.id}: target_date={work_item.target_date}, "
                        f"state={work_item.state.get('name') if isinstance(work_item.state, dict) else 'unknown'}"
                    )

                    result = classify_deadline(
                        work_item.target_date,
                        now,
                        guild_config.timezone,
                        guild_config.threshold_hours,
                    )

                    logger.debug(
                        f"Item {work_item.id}: kind={result.kind}, hours_remaining={result.hours_remaining:.1f}"
                    )

                    status = "unknown"
                    if not result.kind:
                        outside_threshold += 1
                        status = f"outside threshold ({result.hours_remaining:.1f}h left)"
                    else:
                        already_sent = await notification_repo.was_sent(
                            guild_id=guild_id,
                            work_item_id=work_item.id,
                            target_date=work_item.target_date,
                            threshold_hours=guild_config.threshold_hours,
                            kind=result.kind.value,
                        )

                        if already_sent:
                            already_notified += 1
                            status = "already notified"
                        else:
                            status = result.kind.value
                            if channel:
                                embed = create_deadline_embed(
                                    work_item,
                                    guild_config.workspace_slug,
                                    result.kind,
                                    result.hours_remaining,
                                    self.config.plane_web_base,
                                )

                                try:
                                    await channel.send(embed=embed)
                                except Exception:
                                    pass

                            await notification_repo.mark_sent(
                                guild_id=guild_id,
                                work_item_id=work_item.id,
                                target_date=work_item.target_date,
                                threshold_hours=guild_config.threshold_hours,
                                kind=result.kind.value,
                            )
                            notified_count[result.kind.value] += 1

                    items_detail.append(
                        {
                            "name": work_item.name,
                            "due_date": work_item.target_date,
                            "status": status,
                        }
                    )

                logger.info(
                    f"Manual check complete: {work_items_count} items, {notified_count['upcoming']} upcoming, {notified_count['overdue']} overdue"
                )
            except Exception as e:
                logger.exception(f"Error during manual check: {e}")
                return {"error": f"API error: {str(e)}"}

            self._last_check_times[guild_id] = now

            from zoneinfo import ZoneInfo

            tz_now = now.astimezone(ZoneInfo(guild_config.timezone))

            return {
                "total_items": work_items_count,
                "with_due_date": with_due_date,
                "upcoming_notified": notified_count["upcoming"],
                "overdue_notified": notified_count["overdue"],
                "already_notified": already_notified,
                "outside_threshold": outside_threshold,
                "current_time": tz_now.strftime("%Y-%m-%d %H:%M:%S"),
                "items_detail": items_detail,
            }


async def setup(bot: commands.Bot):
    """Add cog to bot."""
    await bot.add_cog(MonitorCog(bot))
