"""Admin cog for slash commands."""

from zoneinfo import available_timezones

import discord
from discord import app_commands
from discord.ext import commands

from planebot.logging import get_logger
from planebot.plane.client import PlaneClient
from planebot.store.db import init_db
from planebot.store.repos import ConfigRepo

logger = get_logger(__name__)


class AdminCog(commands.Cog):
    """Cog for admin slash commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.db_path = "/app/data/planebot.db"
        self._db = None
        self.plane_client = PlaneClient(
            api_key=bot.config.plane_api_key, base_url=bot.config.plane_api_base
        )

    async def cog_load(self):
        """Load database on cog initialization."""
        self._db = await init_db(self.db_path)
        logger.info("Admin cog database loaded")

    @commands.Cog.listener()
    async def on_ready(self):
        """Sync commands when bot is ready."""
        try:
            for guild in self.bot.guilds:
                self.bot.tree.copy_global_to(guild=guild)
                await self.bot.tree.sync(guild=guild)
                logger.info(f"Slash commands synced for guild {guild.id}")
            logger.info("Slash commands synced")
        except Exception as e:
            logger.exception(f"Error syncing commands: {e}")

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        """Sync commands when bot joins a new guild."""
        try:
            self.bot.tree.copy_global_to(guild=guild)
            await self.bot.tree.sync(guild=guild)
            logger.info(f"Slash commands synced for new guild {guild.id}")
        except Exception as e:
            logger.exception(f"Error syncing commands for new guild: {e}")

    def _get_config_repo(self) -> ConfigRepo:
        """Get config repository."""
        return ConfigRepo(self._db)

    @app_commands.command(name="setchannel", description="Set the notification channel")
    @app_commands.describe(channel="The channel to send deadline notifications")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setchannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        """Set notification channel."""
        repo = self._get_config_repo()
        await repo.set_channel(interaction.guild_id, channel.id)

        await interaction.response.send_message(
            f"✅ Notification channel set to {channel.mention}", ephemeral=True
        )
        logger.info(f"Guild {interaction.guild_id}: set channel to {channel.id}")

    @app_commands.command(name="setproject", description="Set the Plane project to monitor")
    @app_commands.describe(
        workspace_slug="Your Plane workspace slug (from URL)",
        project_id="Your Plane project ID (UUID)",
    )
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setproject(
        self, interaction: discord.Interaction, workspace_slug: str, project_id: str
    ):
        """Set Plane project."""
        repo = self._get_config_repo()
        await repo.set_project(interaction.guild_id, workspace_slug, project_id)

        await interaction.response.send_message(
            f"✅ Project configured:\n"
            f"   Workspace: `{workspace_slug}`\n"
            f"   Project ID: `{project_id}`",
            ephemeral=True,
        )
        logger.info(f"Guild {interaction.guild_id}: set project to {workspace_slug}/{project_id}")

    @app_commands.command(name="listprojects", description="List projects in a Plane workspace")
    @app_commands.describe(workspace_slug="Your Plane workspace slug (from URL)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def listprojects(self, interaction: discord.Interaction, workspace_slug: str):
        """List projects in a workspace."""
        await interaction.response.defer(ephemeral=True)

        if not self.bot.session:
            await interaction.followup.send("❌ Bot session not ready", ephemeral=True)
            return

        try:
            projects = await self.plane_client.list_projects(self.bot.session, workspace_slug)
        except Exception as e:
            logger.exception(f"Error listing projects: {e}")
            await interaction.followup.send(f"❌ Failed to fetch projects: {e}", ephemeral=True)
            return

        if not projects:
            await interaction.followup.send(
                f"❌ No projects found in workspace `{workspace_slug}`", ephemeral=True
            )
            return

        lines = [f"✅ Projects in workspace `{workspace_slug}`:", ""]
        for project in projects[:20]:
            ident = f" ({project.identifier})" if project.identifier else ""
            lines.append(f"• **{project.name}**{ident}\n   ID: `{project.id}`")
        if len(projects) > 20:
            lines.append(f"\n... and {len(projects) - 20} more")

        await interaction.followup.send("\n".join(lines), ephemeral=True)
        logger.info(f"Guild {interaction.guild_id}: listed {len(projects)} projects")

    @app_commands.command(name="setthreshold", description="Set deadline warning threshold")
    @app_commands.describe(hours="Hours before deadline to warn (default: 24)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setthreshold(self, interaction: discord.Interaction, hours: int):
        """Set threshold hours."""
        if hours < 1 or hours > 168:
            await interaction.response.send_message(
                "❌ Threshold must be between 1 and 168 hours (1 week)", ephemeral=True
            )
            return

        repo = self._get_config_repo()
        await repo.set_threshold(interaction.guild_id, hours)

        await interaction.response.send_message(
            f"✅ Warning threshold set to {hours} hours", ephemeral=True
        )
        logger.info(f"Guild {interaction.guild_id}: set threshold to {hours}")

    @app_commands.command(name="settimezone", description="Set timezone for deadline calculations")
    @app_commands.describe(
        timezone="IANA timezone (e.g., 'UTC', 'Asia/Jakarta', 'America/New_York')"
    )
    @app_commands.checks.has_permissions(manage_guild=True)
    async def settimezone(self, interaction: discord.Interaction, timezone: str):
        """Set timezone."""
        if timezone not in available_timezones():
            await interaction.response.send_message(
                f"❌ Invalid timezone: `{timezone}`. Use a valid IANA timezone name.",
                ephemeral=True,
            )
            return

        repo = self._get_config_repo()
        await repo.set_timezone(interaction.guild_id, timezone)

        await interaction.response.send_message(f"✅ Timezone set to `{timezone}`", ephemeral=True)
        logger.info(f"Guild {interaction.guild_id}: set timezone to {timezone}")

    @app_commands.command(
        name="setcheckinterval", description="Set how often to check for deadlines"
    )
    @app_commands.describe(minutes="Minutes between checks (5-1440, default: 30)")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def setcheckinterval(self, interaction: discord.Interaction, minutes: int):
        """Set check interval minutes."""
        if minutes < 5 or minutes > 1440:
            await interaction.response.send_message(
                "❌ Check interval must be between 5 and 1440 minutes", ephemeral=True
            )
            return

        repo = self._get_config_repo()
        await repo.set_check_interval(interaction.guild_id, minutes)

        await interaction.response.send_message(
            f"✅ Check interval set to {minutes} minutes", ephemeral=True
        )
        logger.info(f"Guild {interaction.guild_id}: set check interval to {minutes}")

    @app_commands.command(name="checknow", description="Manually trigger deadline check")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def checknow(self, interaction: discord.Interaction):
        """Manually trigger deadline check."""
        await interaction.response.defer(ephemeral=True)

        monitor_cog = self.bot.get_cog("MonitorCog")
        if not monitor_cog:
            await interaction.followup.send("❌ Monitor cog not loaded", ephemeral=True)
            return

        result = await monitor_cog.run_manual_check(interaction.guild_id)

        if "error" in result:
            await interaction.followup.send(f"❌ {result['error']}", ephemeral=True)
            return

        repo = self._get_config_repo()
        config = await repo.get(interaction.guild_id)
        threshold = config.threshold_hours if config else 24
        tz = config.timezone if config else "UTC"
        interval = config.check_interval_minutes if config else 30

        lines = [
            "✅ Check complete:",
            f"   Total items fetched: {result['total_items']}",
            f"   With due dates: {result.get('with_due_date', 'N/A')}",
            f"   Upcoming (<{threshold}h): {result['upcoming_notified']}",
            f"   Overdue: {result['overdue_notified']}",
            f"   Skipped (already notified): {result.get('already_notified', 'N/A')}",
            f"   Skipped (outside threshold): {result.get('outside_threshold', 'N/A')}",
            "",
            f"   Current time ({tz}): {result.get('current_time', 'N/A')}",
            f"   Threshold: {threshold} hours",
            f"   Check interval: {interval} minutes",
        ]

        if result.get("items_detail"):
            lines.append("\n📋 Items with due dates:")
            for item in result["items_detail"][:5]:
                lines.append(f"   • {item['name'][:40]}: due {item['due_date']} ({item['status']})")
            if len(result["items_detail"]) > 5:
                lines.append(f"   ... and {len(result['items_detail']) - 5} more")

        await interaction.followup.send("\n".join(lines), ephemeral=True)

    @setchannel.error
    @setproject.error
    @listprojects.error
    @setthreshold.error
    @settimezone.error
    @setcheckinterval.error
    @checknow.error
    async def command_error(self, interaction: discord.Interaction, error):
        """Handle command errors."""
        if isinstance(error, app_commands.errors.MissingPermissions):
            await interaction.response.send_message(
                "❌ You need 'Manage Server' permission to use this command", ephemeral=True
            )
        else:
            logger.exception(f"Command error: {error}")
            await interaction.response.send_message(
                "❌ An error occurred. Please try again.", ephemeral=True
            )


async def setup(bot: commands.Bot):
    """Add cog to bot."""
    await bot.add_cog(AdminCog(bot))
