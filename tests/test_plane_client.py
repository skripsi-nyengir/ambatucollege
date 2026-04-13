"""Tests for Plane API client."""
import pytest
from unittest.mock import MagicMock
import aiohttp

from planebot.plane.client import PlaneClient, WorkItem


class AsyncContextManagerMock:
    """Mock async context manager that returns a given value."""
    
    def __init__(self, return_value):
        self._return_value = return_value
    
    async def __aenter__(self):
        return self._return_value
    
    async def __aexit__(self, *args):
        pass


class MockResponse:
    """Mock aiohttp response."""
    
    def __init__(self, json_data, status=200):
        self._json = json_data
        self.status = status
        self.headers = {}
    
    async def json(self):
        return self._json
    
    def raise_for_status(self):
        if self.status >= 400:
            raise aiohttp.ClientResponseError(
                None, None, status=self.status
            )


class TestPlaneClient:
    """Test Plane API client."""

    @pytest.fixture
    def client(self):
        """Provide a Plane client."""
        return PlaneClient(api_key="test-key", base_url="https://api.plane.so/api/v1")

    @pytest.mark.asyncio
    async def test_is_completed_with_completed_at(self, client):
        item = {"completed_at": "2026-04-15T10:00:00Z"}
        assert client._is_completed(item) is True

    @pytest.mark.asyncio
    async def test_is_completed_with_state_group(self, client):
        item = {"completed_at": None, "state": {"group": "completed"}}
        assert client._is_completed(item) is True

    @pytest.mark.asyncio
    async def test_is_completed_cancelled(self, client):
        item = {"completed_at": None, "state": {"group": "cancelled"}}
        assert client._is_completed(item) is True

    @pytest.mark.asyncio
    async def test_is_not_completed(self, client):
        item = {"completed_at": None, "state": {"group": "started"}}
        assert client._is_completed(item) is False

    @pytest.mark.asyncio
    async def test_list_work_items_pagination(self, client):
        page1_data = {
            "results": [
                {
                    "id": "item-1",
                    "name": "Task 1",
                    "state": {"group": "started"},
                    "priority": "high",
                    "assignees": [],
                    "start_date": None,
                    "target_date": "2026-04-20",
                    "completed_at": None,
                    "sequence_id": 1,
                    "project_id": "proj"
                }
            ],
            "next_cursor": "cursor-2"
        }
        
        page2_data = {
            "results": [
                {
                    "id": "item-2",
                    "name": "Task 2",
                    "state": {"group": "backlog"},
                    "priority": "medium",
                    "assignees": [],
                    "start_date": None,
                    "target_date": "2026-04-21",
                    "completed_at": None,
                    "sequence_id": 2,
                    "project_id": "proj"
                }
            ],
            "next_cursor": None
        }
        
        mock_session = MagicMock()
        mock_session.request = MagicMock(side_effect=[
            AsyncContextManagerMock(MockResponse(page1_data)),
            AsyncContextManagerMock(MockResponse(page2_data))
        ])
        
        items = []
        async for item in client.list_work_items(mock_session, "ws", "proj"):
            items.append(item)
        
        assert len(items) == 2
        assert items[0].id == "item-1"
        assert items[1].id == "item-2"

    @pytest.mark.asyncio
    async def test_list_work_items_skips_completed(self, client):
        page_data = {
            "results": [
                {
                    "id": "item-1",
                    "name": "Active Task",
                    "state": {"group": "started"},
                    "priority": "high",
                    "assignees": [],
                    "start_date": None,
                    "target_date": "2026-04-20",
                    "completed_at": None,
                    "sequence_id": 1,
                    "project_id": "proj"
                },
                {
                    "id": "item-2",
                    "name": "Completed Task",
                    "state": {"group": "completed"},
                    "priority": "medium",
                    "assignees": [],
                    "start_date": None,
                    "target_date": "2026-04-21",
                    "completed_at": "2026-04-15T10:00:00Z",
                    "sequence_id": 2,
                    "project_id": "proj"
                }
            ],
            "next_cursor": None
        }
        
        mock_session = MagicMock()
        mock_session.request = MagicMock(return_value=AsyncContextManagerMock(MockResponse(page_data)))
        
        items = []
        async for item in client.list_work_items(mock_session, "ws", "proj"):
            items.append(item)
        
        assert len(items) == 1
        assert items[0].id == "item-1"
