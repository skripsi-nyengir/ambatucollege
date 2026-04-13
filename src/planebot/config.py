"""Configuration management for PlaneBot."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    """Bot configuration."""

    discord_token: str
    plane_api_key: str
    plane_api_base: str
    plane_web_base: str
    default_threshold_hours: int

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables.

        Raises:
            ValueError: If required environment variables are missing.
        """
        # Load .env file if present
        env_path = Path(__file__).parent.parent.parent / ".env"
        if env_path.exists():
            load_dotenv(env_path)

        # Required variables
        discord_token = os.getenv("DISCORD_TOKEN")
        if not discord_token:
            raise ValueError(
                "DISCORD_TOKEN environment variable is required. "
                "Create a .env file from .env.example"
            )

        plane_api_key = os.getenv("PLANE_API_KEY")
        if not plane_api_key:
            raise ValueError(
                "PLANE_API_KEY environment variable is required. "
                "Create a .env file from .env.example"
            )

        # Optional variables with defaults
        plane_api_base = os.getenv("PLANE_API_BASE", "https://api.plane.so/api/v1")
        plane_web_base = os.getenv("PLANE_WEB_BASE", "https://app.plane.so")
        default_threshold_hours = int(os.getenv("DEFAULT_THRESHOLD_HOURS", "24"))

        return cls(
            discord_token=discord_token,
            plane_api_key=plane_api_key,
            plane_api_base=plane_api_base,
            plane_web_base=plane_web_base,
            default_threshold_hours=default_threshold_hours,
        )
