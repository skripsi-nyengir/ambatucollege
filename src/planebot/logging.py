"""Logging configuration for PlaneBot."""

import logging
import sys
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Get a configured logger.

    Args:
        name: Logger name, typically __name__

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    logger.setLevel(logging.INFO)
    return logger


def set_log_level(level: int) -> None:
    """Set the global log level for all planebot loggers.

    Args:
        level: Logging level (e.g., logging.DEBUG)
    """
    logging.getLogger("planebot").setLevel(level)
