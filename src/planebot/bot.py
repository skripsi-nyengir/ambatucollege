"""Discord bot setup and lifecycle management."""

import discord
import aiohttp
from discord.ext import commands

from planebot.config import Config
from planebot.logging import get_logger

logger = get_logger(__name__)


class PlaneBot(commands.Bot):
    """Discord bot for Plane deadline notifications."""

    def __init__(self, config: Config):
        self.config = config
        self.session: aiohttp.ClientSession | None = None

        intents = discord.Intents.default()

        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        """Setup hook called before login."""
        self.session = aiohttp.ClientSession()

        await self.load_extension("planebot.cogs.monitor")
        await self.load_extension("planebot.cogs.admin")

        logger.info("Bot extensions loaded")

    async def close(self):
        """Cleanup on shutdown."""
        if self.session:
            await self.session.close()
        await super().close()
        logger.info("Bot shutdown complete")
