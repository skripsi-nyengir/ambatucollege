"""Smoke tests for basic setup."""

import pytest


def test_imports():
    """Test that core modules can be imported."""
    import planebot
    import planebot.config
    import planebot.logging

    assert planebot.__version__ == "0.1.0"


@pytest.mark.asyncio
async def test_async_smoke():
    """Test that async tests work."""
    await asyncio_sleep()


async def asyncio_sleep():
    """Helper to verify async context."""
    import asyncio

    await asyncio.sleep(0)
