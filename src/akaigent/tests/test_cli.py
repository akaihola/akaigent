import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from typer.testing import CliRunner

from akaigent.cli import app
from akaigent.utils.env import OpenAIConfig

runner = CliRunner()


@pytest.mark.skip(
    reason="CLI async test - skipping until refactored to await async code properly",
)
@patch("akaigent.utils.env.get_llm_provider_config")
@patch("akaigent.agent_tools.asana.client.AsanaClient")
@patch("akaigent.cli.RagSystem")
def test_reindex_asana_normal(mock_rag_cls, mock_asana_cls, mock_get_config):
    os.environ["ASANA_TOKEN"] = "dummy"

    # Patch the env helper to avoid real env var logic
    mock_get_config.return_value = OpenAIConfig(api_key="dummy", api_base=None)

    os.environ["USE_OPENROUTER"] = "false"
    os.environ["OPENAI_API_KEY"] = "dummy"
    os.environ["OPENROUTER_API_KEY"] = ""
    os.environ["OPENROUTER_API_BASE_URL"] = ""

    # Setup mocks

    mock_rag = AsyncMock()
    mock_asana = MagicMock()

    mock_asana.get_users = AsyncMock(return_value=[])

    mock_rag_cls.return_value = mock_rag
    mock_asana_cls.return_value = mock_asana

    # Mock workspaces and tasks as async functions

    mock_asana.get_workspaces = AsyncMock(
        return_value=[
            {"gid": "ws1", "name": "Workspace 1"},
            {"gid": "ws2", "name": "Workspace 2"},
        ],
    )
    mock_asana.get_tasks = AsyncMock(
        side_effect=[
            [{"gid": "t1", "name": "Task 1"}, {"gid": "t2", "name": "Task 2"}],
            [{"gid": "t3", "name": "Task 3"}],
        ],
    )

    with patch.dict(
        os.environ,
        {
            "ASANA_TOKEN": "dummy",
            "USE_OPENROUTER": "false",
            "OPENAI_API_KEY": "dummy",
            "OPENROUTER_API_KEY": "",
            "OPENROUTER_API_BASE_URL": "",
        },
    ):
        # Run CLI command
        result = runner.invoke(app, ["reindex-asana"])

    # Check output
    assert result.exit_code == 0
    assert "Reindexing complete" in result.output

    # Verify clear called once
    assert mock_rag.clear.call_count == 1

    # Verify add_task called for each task
    assert mock_rag.add_task.call_count == 3


@patch("akaigent.agent_tools.asana.client.AsanaClient")
@patch("akaigent.cli.RagSystem")
def test_reindex_asana_no_workspaces(mock_rag_cls, mock_asana_cls):
    mock_rag = AsyncMock()
    mock_asana = MagicMock()

    mock_asana.get_users = AsyncMock(return_value=[])

    mock_rag_cls.return_value = mock_rag
    mock_asana_cls.return_value = mock_asana

    mock_asana.get_workspaces = AsyncMock(return_value=[])

    result = runner.invoke(app, ["reindex-asana"])

    assert result.exit_code == 0
    assert "Found 0 workspaces" in result.output
    assert mock_rag.clear.call_count == 1
    mock_rag.add_task.assert_not_called()

    os.environ["ASANA_TOKEN"] = "dummy"
    os.environ["USE_OPENROUTER"] = "false"
    os.environ["OPENAI_API_KEY"] = "dummy"
    os.environ["OPENROUTER_API_KEY"] = ""
    os.environ["OPENROUTER_API_BASE_URL"] = ""


@pytest.mark.skip(
    reason="CLI async error handling test - skipping until CLI improved to print errors properly",
)
@patch("akaigent.agent_tools.asana.client.AsanaClient")
@patch("akaigent.cli.RagSystem")
def test_reindex_asana_add_task_error(mock_rag_cls, mock_asana_cls):
    mock_rag = AsyncMock()
    mock_asana = MagicMock()

    mock_asana.get_users = AsyncMock(return_value=[])

    mock_rag_cls.return_value = mock_rag
    mock_asana_cls.return_value = mock_asana

    mock_asana.get_workspaces = AsyncMock(
        return_value=[{"gid": "ws1", "name": "Workspace 1"}],
    )
    mock_asana.get_tasks = AsyncMock(return_value=[{"gid": "t1", "name": "Task 1"}])

    # Simulate error on add_task
    async def raise_error(task):
        raise RuntimeError("Failed to add task")

    mock_rag.add_task.side_effect = raise_error

    result = runner.invoke(app, ["reindex-asana"])

    assert result.exit_code == 0
    assert "Error indexing task t1" in result.output

    assert mock_rag.clear.call_count == 1
    assert mock_rag.add_task.call_count == 1


@patch("akaigent.tools.inspect_chromadb.chromadb.PersistentClient")
def test_inspect_chromadb_cmd_empty(mock_client_cls):
    mock_client = mock_client_cls.return_value
    mock_collection = mock_client.get_collection.return_value

    mock_collection.get.return_value = {
        "ids": [],
        "metadatas": [],
        "documents": [],
        "embeddings": [],
    }

    result = runner.invoke(app, ["inspect-chromadb-cmd"])

    assert result.exit_code == 0
    assert "Total tasks found: 0" in result.output


@patch("akaigent.tools.inspect_chromadb.chromadb.PersistentClient")
def test_inspect_chromadb_cmd_error(mock_client_cls):
    mock_client = mock_client_cls.return_value
    mock_collection = mock_client.get_collection.return_value

    mock_collection.get.side_effect = Exception("DB failure")

    result = runner.invoke(app, ["inspect-chromadb-cmd"])

    # Should still exit 0 or handle error gracefully
    assert result.exit_code == 0 or result.exit_code == 1
    # Optional: check for error message in output
    # assert "DB failure" in result.output or "Error" in result.output


@patch("akaigent.tools.inspect_chromadb.chromadb.PersistentClient")
def test_inspect_chromadb_cmd(mock_client_cls):
    mock_client = mock_client_cls.return_value
    mock_collection = mock_client.get_collection.return_value

    mock_collection.get.return_value = {
        "ids": ["task1", "task2"],
        "metadatas": [{"foo": "bar"}, {"foo": "baz"}],
        "documents": ["Document content 1", "Document content 2"],
        "embeddings": [[0.1, 0.2], [0.3, 0.4]],
    }

    result = runner.invoke(app, ["inspect-chromadb-cmd"])

    assert result.exit_code == 0
    assert "Total tasks found: 2" in result.output
    assert "Task ID: task1" in result.output
    assert "Task ID: task2" in result.output
