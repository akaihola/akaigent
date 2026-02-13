# Tests for src/akaigent/agent_tools/asana/rag.py
import os
from unittest.mock import ANY, AsyncMock, MagicMock, call, patch
from unittest.mock import patch as mock_patch

import pytest
import pytest_asyncio

from akaigent.agent_tools.asana.rag import RagSystem


@pytest.fixture
def mock_chromadb_client():
    """Fixture for a mocked ChromaDB client."""
    mock_client = MagicMock()
    mock_collection = MagicMock()
    mock_collection.count.return_value = 0
    mock_client.get_or_create_collection.return_value = mock_collection
    # Mock get_collection to raise an exception initially to test creation path
    mock_client.get_collection.side_effect = Exception("Collection not found")
    # Then mock create_collection
    mock_client.create_collection.return_value = mock_collection
    return mock_client


@pytest_asyncio.fixture
@patch("chromadb.PersistentClient")
@patch("os.makedirs")
async def rag_system(
    mock_makedirs,
    mock_persistent_client,
    mock_chromadb_client,
    tmp_path,
):
    """Fixture for an initialized RagSystem instance with mocks."""
    # Configure the mock PersistentClient to return our specific mock client instance
    mock_persistent_client.return_value = mock_chromadb_client

    storage_path = str(tmp_path / "test_rag_db")
    system = RagSystem(storage_path=storage_path, openai_api_key="fake-key")
    await system.initialize()
    return system, mock_makedirs, mock_persistent_client, mock_chromadb_client


@pytest.mark.asyncio
async def test_rag_system_initialization(rag_system):
    """Test that the RagSystem initializes correctly."""
    system, mock_makedirs, mock_persistent_client, mock_chromadb_client = rag_system
    storage_path = system.storage_path

    # Check if storage directory creation was called
    mock_makedirs.assert_has_calls(
        [
            call(storage_path, exist_ok=True),
            call(system.cache_path, exist_ok=True),
        ],
        any_order=True,
    )

    # Check if ChromaDB client was initialized
    mock_persistent_client.assert_called_once_with(
        path=storage_path,
        settings=ANY,  # Settings object is complex to match exactly
    )

    # Check if collection was created (since get_collection initially failed)
    mock_chromadb_client.get_collection.assert_called_once_with(name="asana_tasks")
    mock_chromadb_client.create_collection.assert_called_once_with(
        name="asana_tasks",
        metadata={"hnsw:space": "cosine"},
    )
    assert system.client == mock_chromadb_client
    assert system.collection is not None


@pytest.mark.asyncio
async def test_rag_system_initialization_existing_collection(tmp_path):
    """Test initialization when the collection already exists."""
    mock_existing_collection = MagicMock()
    mock_existing_collection.count.return_value = 10
    mock_client_instance = MagicMock()
    mock_client_instance.get_collection.return_value = mock_existing_collection

    with (
        patch("os.makedirs") as mock_makedirs,
        patch(
            "chromadb.PersistentClient",
            return_value=mock_client_instance,
        ) as mock_persistent_client,
    ):
        storage_path = str(tmp_path / "test_rag_db_existing")
        system = RagSystem(storage_path=storage_path, openai_api_key="fake-key")
        await system.initialize()

        mock_makedirs.assert_has_calls(
            [
                call(storage_path, exist_ok=True),
                call(system.cache_path, exist_ok=True),
            ],
            any_order=True,
        )
        mock_persistent_client.assert_called_once_with(path=storage_path, settings=ANY)
        mock_client_instance.get_collection.assert_called_once_with(name="asana_tasks")
        mock_client_instance.create_collection.assert_not_called()  # Should not create if exists
        assert system.collection == mock_existing_collection


def test_rag_system_init_missing_openai_key():
    """Test ValueError is raised if OpenAI model is used without API key."""
    with (
        patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
        pytest.raises(ValueError, match="OpenAI API key is required"),
    ):
        RagSystem(embedding_model="openai:text-embedding-ada-002", openai_api_key=None)


@pytest.mark.asyncio

@mock_patch("os.path.exists", return_value=False)
@patch("openai.AsyncOpenAI")
@patch("akaigent.agent_tools.asana.rag.AsyncOpenAI")
async def test_get_embedding_openai(mock_async_openai_rag, mock_async_openai_openai, mock_exists):
    """Test getting embeddings using the OpenAI model."""
    with patch.dict(os.environ, {"OPENAI_API_KEY": "fake-key"}):
        rag = RagSystem(openai_api_key=None)  # Will pick up env var
        await rag.initialize()

        mock_openai_instance = MagicMock()
        mock_embedding_response = MagicMock()
        mock_embedding_data = MagicMock()
        mock_embedding_data.embedding = [0.1, 0.2, 0.3]
        mock_embedding_response.data = [mock_embedding_data]
        # Use AsyncMock for the coroutine method
        mock_openai_instance.embeddings.create = AsyncMock(
            return_value=mock_embedding_response,
        )
        mock_async_openai_rag.return_value = mock_openai_instance

        test_text = "This is a test text."
        embedding = await rag.get_embedding(test_text)

        # Check if AsyncOpenAI was initialized correctly
        called_rag = mock_async_openai_rag.call_count > 0
        called_openai = mock_async_openai_openai.call_count > 0
        assert called_rag or called_openai, "Expected AsyncOpenAI to be called at least once"

        if called_rag:
            mock_async_openai_rag.assert_any_call(api_key="fake-key", base_url="https://api.openai.com/v1")
        if called_openai:
            mock_async_openai_openai.assert_any_call(api_key="fake-key", base_url="https://api.openai.com/v1")

        # Check if embeddings.create was called correctly
        mock_openai_instance.embeddings.create.assert_awaited_once_with(
            input=test_text,
            model="text-embedding-ada-002",
        )
        # Check the returned embedding
        assert embedding == [0.1, 0.2, 0.3]


@pytest.mark.asyncio
async def test_get_embedding_unsupported_model(rag_system):
    """Test ValueError is raised for unsupported embedding models."""
    system, _, _, _ = rag_system
    system.embedding_model = "unsupported:model-name"
    with pytest.raises(ValueError, match="Unsupported embedding model"):
        await system.get_embedding("some text")


@pytest.fixture
def sample_task():
    """Fixture for a sample Asana task dictionary."""
    return {
        "gid": "12345",
        "name": "Test Task",
        "notes": "This is the description.",
        "completed": False,
        "due_on": "2025-12-31",
        "workspace": {"gid": "ws1", "name": "Workspace 1"},
        "projects": [{"gid": "proj1", "name": "Project 1"}],
        "created_at": "2025-01-01T10:00:00.000Z",
        "modified_at": "2025-01-01T11:00:00.000Z",
    }


@pytest.mark.asyncio
@patch.object(RagSystem, "get_embedding", new_callable=AsyncMock)
async def test_add_task(mock_get_embedding, rag_system, sample_task):
    """Test adding a task to the RAG system."""
    system, _, _, mock_chromadb_client = rag_system
    # Retrieve the mock collection from the mock client
    # Note: The fixture 'rag_system' already called initialize, which calls create_collection
    # if get_collection fails. We access the return_value of that call.
    mock_collection = mock_chromadb_client.create_collection.return_value
    mock_get_embedding.return_value = [0.5, 0.6, 0.7]  # Mock the embedding result

    await system.add_task(sample_task)

    # Verify embedding was called correctly
    expected_text_content = (
        f"Task: {sample_task['name']}\n\nDescription: {sample_task['notes']}"
    )
    mock_get_embedding.assert_awaited_once_with(expected_text_content)

    # Verify task was deleted first (to handle updates)
    # The mock_collection should be the one returned by create_collection in the fixture
    mock_collection.delete.assert_called_once_with(ids=[sample_task["gid"]])

    # Verify task was added correctly
    expected_metadata = {
        "task_id": "12345",
        "task_name": "Test Task",
        "completed": False,
        "due_on": "2025-12-31",
        "workspace_id": "ws1",
        "workspace_name": "Workspace 1",
        "project_ids": "proj1",
        "project_names": "Project 1",
        "created_at": "2025-01-01T10:00:00.000Z",
        "modified_at": "2025-01-01T11:00:00.000Z",
    }
    mock_collection.add.assert_called_once_with(
        ids=[sample_task["gid"]],
        embeddings=[[0.5, 0.6, 0.7]],
        metadatas=[expected_metadata],
        documents=[expected_text_content],
    )


@pytest.mark.asyncio
async def test_delete_task(rag_system):
    """Test deleting a task from the RAG system."""
    system, _, _, mock_chromadb_client = rag_system
    mock_collection = mock_chromadb_client.create_collection.return_value
    task_id_to_delete = "task_to_delete_123"

    await system.delete_task(task_id_to_delete)

    # Verify the collection's delete method was called correctly
    mock_collection.delete.assert_called_once_with(ids=[task_id_to_delete])


@pytest.mark.asyncio
async def test_delete_task_exception(rag_system):
    """Test that errors during deletion are logged."""
    system, _, _, mock_chromadb_client = rag_system
    mock_collection = mock_chromadb_client.create_collection.return_value
    mock_collection.delete.side_effect = Exception("Database error")
    task_id_to_delete = "task_fail_delete_456"

    # Patch logfire.log to verify it was called
    from unittest.mock import patch

    with patch("akaigent.agent_tools.asana.rag.log") as mock_log:
        await system.delete_task(task_id_to_delete)

        # Verify delete was called
        mock_collection.delete.assert_called_once_with(ids=[task_id_to_delete])

        # Verify error was logged via logfire.log
        mock_log.assert_any_call(
            "error",
            "Error deleting task from RAG",
            {"error": "Database error"},
        )


@pytest.mark.asyncio
@patch.object(RagSystem, "get_embedding", new_callable=AsyncMock)
async def test_search_no_filters(mock_get_embedding, rag_system):
    """Test searching for tasks without filters."""
    system, _, _, mock_chromadb_client = rag_system
    mock_collection = mock_chromadb_client.create_collection.return_value

    # Mock the embedding for the search query
    mock_get_embedding.return_value = [0.1, 0.2, 0.3]

    # Mock the collection's query method to return sample results
    mock_collection.query.return_value = {
        "ids": [["task1", "task2"]],
        "metadatas": [
            [
                {
                    "task_id": "task1",
                    "task_name": "First Task",
                    "completed": False,
                    "workspace_id": "ws1",
                },
                {
                    "task_id": "task2",
                    "task_name": "Second Task",
                    "completed": True,
                    "workspace_id": "ws2",
                },
            ],
        ],
        "documents": [
            [
                "Task: First Task\n\nDescription: First task description",
                "Task: Second Task\n\nDescription: Second task description",
            ],
        ],
        "distances": [[0.2, 0.4]],
    }

    # Perform the search
    query = "find my tasks"
    results = await system.search(query, limit=5)

    # Verify embedding was generated for the query
    mock_get_embedding.assert_awaited_once_with(query)

    # Verify query was called with correct parameters
    mock_collection.query.assert_called_once_with(
        query_embeddings=[[0.1, 0.2, 0.3]],
        n_results=5,
        where=None,
    )

    # Verify the results are formatted correctly
    assert len(results) == 2

    # Check first result
    assert results[0]["task_id"] == "task1"
    assert results[0]["metadata"]["task_name"] == "First Task"
    assert (
        results[0]["content"]
        == "Task: First Task\n\nDescription: First task description"
    )
    assert results[0]["relevance"] == 0.8  # 1.0 - 0.2

    # Check second result
    assert results[1]["task_id"] == "task2"
    assert results[1]["metadata"]["task_name"] == "Second Task"
    assert (
        results[1]["content"]
        == "Task: Second Task\n\nDescription: Second task description"
    )
    assert results[1]["relevance"] == 0.6  # 1.0 - 0.4


@pytest.mark.asyncio
@patch.object(RagSystem, "get_embedding", new_callable=AsyncMock)
async def test_search_with_filters(mock_get_embedding, rag_system):
    """Test searching for tasks with filters."""
    system, _, _, mock_chromadb_client = rag_system
    mock_collection = mock_chromadb_client.create_collection.return_value

    # Mock the embedding for the search query
    mock_get_embedding.return_value = [0.1, 0.2, 0.3]

    # Mock the collection's query method to return sample results
    mock_collection.query.return_value = {
        "ids": [["task1"]],
        "metadatas": [
            [
                {
                    "task_id": "task1",
                    "task_name": "First Task",
                    "completed": False,
                    "workspace_id": "ws1",
                },
            ],
        ],
        "documents": [["Task: First Task\n\nDescription: First task description"]],
        "distances": [[0.1]],
    }

    # Perform the search with filters
    query = "find my tasks"
    filters = {"completed": False, "workspace_id": "ws1", "project_ids": "proj1"}
    results = await system.search(query, filters=filters, limit=3)

    # Verify embedding was generated for the query
    mock_get_embedding.assert_awaited_once_with(query)

    # Verify query was called with correct parameters and filters
    expected_chroma_filter = {
        "completed": {"$eq": False},
        "workspace_id": {"$eq": "ws1"},
        "project_ids": {"$contains": "proj1"},
    }
    mock_collection.query.assert_called_once_with(
        query_embeddings=[[0.1, 0.2, 0.3]],
        n_results=3,
        where=expected_chroma_filter,
    )

    # Verify the results are formatted correctly
    assert len(results) == 1
    assert results[0]["task_id"] == "task1"
    assert results[0]["metadata"]["task_name"] == "First Task"
    assert results[0]["relevance"] == 0.9  # 1.0 - 0.1


@pytest.mark.asyncio
@patch.object(RagSystem, "get_embedding", new_callable=AsyncMock)
async def test_search_no_results(mock_get_embedding, rag_system):
    """Test searching when no results are found."""
    system, _, _, mock_chromadb_client = rag_system
    mock_collection = mock_chromadb_client.create_collection.return_value

    # Mock the embedding for the search query
    mock_get_embedding.return_value = [0.1, 0.2, 0.3]

    # Mock the collection's query method to return empty results
    mock_collection.query.return_value = {
        "ids": [[]],
        "metadatas": [[]],
        "documents": [[]],
        "distances": [[]],
    }

    # Perform the search
    query = "find non-existent tasks"
    results = await system.search(query)

    # Verify embedding was generated for the query
    mock_get_embedding.assert_awaited_once_with(query)

    # Verify query was called
    mock_collection.query.assert_called_once()

    # Verify empty results
    assert len(results) == 0
