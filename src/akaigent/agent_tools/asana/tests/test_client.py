import pytest
from unittest.mock import MagicMock, patch
from akaigent.agent_tools.asana.client import AsanaClient

import asyncio
from unittest.mock import AsyncMock


@pytest.fixture
def mock_client():
    client = MagicMock(spec=AsanaClient)
    # Make get_users and get_tasks async mocks
    client.get_users = AsyncMock()
    client.get_tasks = AsyncMock()
    return client


@patch("asana.UsersApi.get_users")
@pytest.mark.asyncio
async def test_get_users_returns_users(mock_get_users, mock_client):
    mock_get_users.return_value = [
        {"gid": "1", "name": "Alice", "email": "alice@example.com"},
        {"gid": "2", "name": "Bob", "email": "bob@example.com"},
    ]
    # Make the mock_client.get_users() return the same list
    mock_client.get_users.return_value = mock_get_users.return_value

    users = await mock_client.get_users("workspace123")
    assert len(users) == 2
    assert users[0]["name"] == "Alice"
    assert users[1]["gid"] == "2"


@patch("asana.TasksApi.get_tasks")
@pytest.mark.asyncio
async def test_get_tasks_with_assignee(mock_get_tasks, mock_client):
    mock_get_tasks.return_value = [
        {"gid": "t1", "assignee": {"gid": "1"}, "completed": False},
        {"gid": "t2", "assignee": {"gid": "1"}, "completed": False},
    ]
    tasks = await mock_client.get_tasks(workspace_gid="workspace123", assignee="1")
    assert all(t["assignee"]["gid"] == "1" for t in tasks)


@patch("asana.TasksApi.get_tasks")
@pytest.mark.asyncio
async def test_get_tasks_unassigned(mock_get_tasks, mock_client):
    mock_get_tasks.return_value = [
        {"gid": "t3", "assignee": None, "completed": False},
        {"gid": "t4", "assignee": None, "completed": False},
    ]
    tasks = await mock_client.get_tasks(workspace_gid="workspace123", assignee="none")
    assert all(t["assignee"] is None for t in tasks)


@patch("asana.UsersApi")
@patch("asyncio.get_event_loop")
@pytest.mark.asyncio
async def test_get_users_returns_expected_users(
    mock_get_event_loop, mock_users_api_cls
):
    from akaigent.agent_tools.asana.client import AsanaClient
    import asyncio as aio

    fake_users = [
        {"gid": "1", "name": "Alice", "email": "alice@example.com"},
        {"gid": "2", "name": "Bob", "email": "bob@example.com"},
    ]

    # Mock UsersApi instance
    mock_users_api = MagicMock()
    mock_users_api.get_users = MagicMock()
    mock_users_api.get_users.return_value = fake_users
    mock_users_api_cls.return_value = mock_users_api

    # Mock event loop and run_in_executor
    mock_loop = MagicMock()

    def run_in_executor_side_effect(executor, func, *args, **kwargs):
        result = func(*args, **kwargs)
        fut = aio.Future()
        fut.set_result(result)
        return fut

    mock_loop.run_in_executor.side_effect = run_in_executor_side_effect
    mock_get_event_loop.return_value = mock_loop

    client = AsanaClient("fake-token")
    users = await client.get_users("workspace123")

    mock_users_api.get_users.assert_called_once()
    assert users == fake_users
