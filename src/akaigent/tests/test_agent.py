"""
Unit tests for the agent.py module.

These tests verify the core functionality of the agent system, including
dependency initialization, agent creation, and message handling.
"""

import os
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from akaigent.agent import initialize_dependencies, DEFAULT_MODEL
from akaigent.agent_dependencies import Deps
from akaigent.agent_tools.asana.client import AsanaClient
from akaigent.agent_tools.asana.rag import RagSystem


@pytest.mark.asyncio
@patch("akaigent.agent.AsyncClient")
@patch("akaigent.agent.AsanaClient")
@patch("akaigent.agent.RagSystem")
async def test_initialize_dependencies(
    mock_rag_system_class, mock_asana_client_class, mock_async_client_class
):
    """
    Test that initialize_dependencies correctly sets up all required dependencies.

    This test verifies:
    1. Environment variables are correctly accessed
    2. AsyncClient is properly initialized
    3. AsanaClient is initialized with the correct token
    4. RagSystem is initialized with the correct parameters
    5. All components are properly assembled in the Deps object
    """
    # Setup mocks
    mock_client = MagicMock()
    mock_async_client_class.return_value = mock_client

    mock_asana_client = MagicMock()
    mock_asana_client_class.return_value = mock_asana_client

    mock_rag_system = MagicMock()
    mock_rag_system.initialize = AsyncMock()
    mock_rag_system_class.return_value = mock_rag_system

    # Mock environment variables
    with patch.dict(
        os.environ,
        {
            "ASANA_TOKEN": "test-asana-token",
            "OPENAI_API_KEY": "test-openai-key",
            "RAG_STORAGE_PATH": "./test_rag_path",
            "EMBEDDING_MODEL": "test-embedding-model",
        },
    ):
        # Call the function under test
        deps = await initialize_dependencies()

        # Verify AsyncClient was initialized
        mock_async_client_class.assert_called_once()

        # Verify AsanaClient was initialized with correct token
        mock_asana_client_class.assert_called_once_with(
            personal_access_token="test-asana-token"
        )

        # Verify RagSystem was initialized with correct parameters
        mock_rag_system_class.assert_called_once_with(
            storage_path="./test_rag_path",
            embedding_model="test-embedding-model",
            openai_api_key="test-openai-key",
            openai_api_base=None,
        )

        # Verify RagSystem.initialize was called
        mock_rag_system.initialize.assert_awaited_once()

        # Verify Deps object contains all expected components
        assert isinstance(deps, Deps)
        assert deps.client == mock_client
        assert deps.asana_client == mock_asana_client
        assert deps.rag_system == mock_rag_system


@pytest.mark.asyncio
async def test_initialize_dependencies_missing_token():
    """
    Test that initialize_dependencies raises ValueError when ASANA_TOKEN is missing.
    """
    # Mock environment with missing ASANA_TOKEN
    with (
        patch.dict(os.environ, {"ASANA_TOKEN": "", "OPENAI_API_KEY": "test-key"}),
        pytest.raises(ValueError, match="ASANA_TOKEN environment variable is required"),
    ):
        await initialize_dependencies()


@pytest.mark.asyncio
@patch("akaigent.agent.AsyncClient")
@patch("akaigent.agent.AsanaClient")
@patch("akaigent.agent.RagSystem")
async def test_initialize_dependencies_default_values(
    mock_rag_system_class, mock_asana_client_class, mock_async_client_class
):
    """
    Test that initialize_dependencies uses default values when optional env vars are missing.
    """
    # Setup mocks
    mock_client = MagicMock()
    mock_async_client_class.return_value = mock_client

    mock_asana_client = MagicMock()
    mock_asana_client_class.return_value = mock_asana_client

    mock_rag_system = MagicMock()
    mock_rag_system.initialize = AsyncMock()
    mock_rag_system_class.return_value = mock_rag_system

    # Mock environment with only required variables
    # Clear optional env vars to trigger defaults
    with patch.dict(
        os.environ,
        {
            "ASANA_TOKEN": "test-asana-token",
            "OPENAI_API_KEY": "test-openai-key",
        },
        clear=True,
    ):
        # Call the function under test
        deps = await initialize_dependencies()

        # Verify RagSystem was initialized with default parameters
        mock_rag_system_class.assert_called_once_with(
            storage_path="./asana_rag_db",  # Default value
            embedding_model="openai:text-embedding-ada-002",  # Default value
            openai_api_key="test-openai-key",
            openai_api_base=None,
        )

        # Verify other components
        assert deps.client == mock_client
        assert deps.asana_client == mock_asana_client
        assert deps.rag_system == mock_rag_system
