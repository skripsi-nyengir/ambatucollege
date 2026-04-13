"""Main entry point for PlaneBot."""

import asyncio

from planebot.bot import PlaneBot
from planebot.config import Config
from planebot.logging import get_logger

logger = get_logger(__name__)


def main():
    """Run the bot."""
    config = Config.from_env()
    bot = PlaneBot(config)

    logger.info("Starting PlaneBot...")
    bot.run(config.discord_token)


if __name__ == "__main__":
    main()
