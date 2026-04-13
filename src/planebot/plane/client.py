"""Plane API client with pagination and retry logic."""

import asyncio
import random
from dataclasses import dataclass
from typing import Any, AsyncIterator

import aiohttp

from planebot.logging import get_logger
from planebot.plane.models import Project

logger = get_logger(__name__)


@dataclass
class WorkItem:
    """Plane work item."""

    id: str
    name: str
    state: dict
    priority: str | None
    assignees: list[dict]
    start_date: str | None
    target_date: str | None
    completed_at: str | None
    sequence_id: int | None
    project_id: str


class PlaneClient:
    """Async client for Plane API."""

    def __init__(self, api_key: str, base_url: str = "https://api.plane.so/api/v1"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.headers = {"X-API-Key": api_key}
        logger.info(f"PlaneClient initialized with base_url: {base_url}")

    def _is_completed(self, item: dict) -> bool:
        """Check if work item is completed."""
        if item.get("completed_at"):
            return True

        state = item.get("state", {})
        if isinstance(state, dict):
            state_group = state.get("group", "").lower()
            if state_group in ("completed", "cancelled"):
                return True

        return False

    async def _request(
        self, session: aiohttp.ClientSession, method: str, url: str, **kwargs
    ) -> dict:
        """Make HTTP request with retry logic."""
        max_retries = 5
        base_delay = 0.5

        for attempt in range(max_retries):
            try:
                logger.debug(f"API Request: {method} {url} (attempt {attempt + 1})")
                async with session.request(
                    method,
                    url,
                    headers=self.headers,
                    timeout=aiohttp.ClientTimeout(total=60),
                    **kwargs,
                ) as response:
                    logger.debug(f"API Response: {response.status} for {url}")
                    if response.status == 429:
                        retry_after = int(
                            response.headers.get("Retry-After", base_delay * 2**attempt)
                        )
                        logger.warning(f"Rate limited, retrying after {retry_after}s")
                        await asyncio.sleep(retry_after + random.uniform(0, 1))
                        continue

                    if 500 <= response.status < 600:
                        logger.warning(f"Server error {response.status}, retrying...")
                        if attempt < max_retries - 1:
                            delay = min(base_delay * 2**attempt + random.uniform(0, 1), 20)
                            await asyncio.sleep(delay)
                            continue

                    response.raise_for_status()
                    return await response.json()

            except asyncio.TimeoutError:
                logger.error(f"Timeout error for {url} (attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    delay = min(base_delay * 2**attempt + random.uniform(0, 1), 20)
                    await asyncio.sleep(delay)
                    continue
                raise
            except aiohttp.ClientError as e:
                logger.error(f"Client error for {url}: {e} (attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    delay = min(base_delay * 2**attempt + random.uniform(0, 1), 20)
                    await asyncio.sleep(delay)
                    continue
                raise

        raise Exception(f"Max retries exceeded for {url}")

    async def list_projects(
        self, session: aiohttp.ClientSession, workspace_slug: str
    ) -> list[Project]:
        """List all projects in a workspace."""
        url = f"{self.base_url}/workspaces/{workspace_slug}/projects/"
        projects: list[Project] = []
        cursor = None
        page_count = 0

        while True:
            params: dict[str, Any] = {"per_page": 100}
            if cursor:
                params["cursor"] = cursor

            try:
                data = await self._request(session, "GET", url, params=params)
            except Exception as e:
                logger.exception(f"Failed to fetch projects from {url}: {e}")
                raise

            results = data.get("results", [])
            for item in results:
                projects.append(
                    Project(
                        id=item["id"],
                        name=item.get("name", "Untitled"),
                        identifier=item.get("identifier"),
                    )
                )

            cursor = data.get("next_cursor")
            page_count += 1

            if not cursor:
                break

            if page_count >= 100:
                logger.warning("Reached max page limit (100) for projects")
                break

        return projects

    async def list_work_items(
        self,
        session: aiohttp.ClientSession,
        workspace_slug: str,
        project_id: str,
        per_page: int = 100,
        expand: str = "state",
    ) -> AsyncIterator[WorkItem]:
        """List all work items for a project with pagination.

        Yields non-completed work items only.
        """
        cursor = None
        page_count = 0
        empty_pages = 0
        max_empty_pages = 3  # Stop after 3 consecutive empty pages
        logger.info(f"Fetching work items for {workspace_slug}/{project_id}")

        while True:
            url = f"{self.base_url}/workspaces/{workspace_slug}/projects/{project_id}/work-items/"
            params = {"per_page": per_page, "expand": expand}
            if cursor:
                params["cursor"] = cursor

            try:
                data = await self._request(session, "GET", url, params=params)
            except Exception as e:
                logger.exception(f"Failed to fetch work items from {url}: {e}")
                raise

            results = data.get("results", [])
            page_count += 1
            logger.info(f"Page {page_count}: fetched {len(results)} items")

            # Track consecutive empty pages to prevent infinite loops
            if len(results) == 0:
                empty_pages += 1
                if empty_pages >= max_empty_pages:
                    logger.info(f"Stopping after {max_empty_pages} consecutive empty pages")
                    break
            else:
                empty_pages = 0

            for item in results:
                if self._is_completed(item):
                    continue

                yield WorkItem(
                    id=item["id"],
                    name=item.get("name", "Untitled"),
                    state=item.get("state", {}),
                    priority=item.get("priority"),
                    assignees=item.get("assignees", []),
                    start_date=item.get("start_date"),
                    target_date=item.get("target_date"),
                    completed_at=item.get("completed_at"),
                    sequence_id=item.get("sequence_id"),
                    project_id=project_id,
                )

            cursor = data.get("next_cursor")
            if not cursor:
                logger.info(f"Finished fetching work items. Total pages: {page_count}")
                break

            # Safety check: max 100 pages
            if page_count >= 100:
                logger.warning(f"Reached max page limit (100), stopping")
                break
