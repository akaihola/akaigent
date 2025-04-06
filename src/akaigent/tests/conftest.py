"""
Pytest configuration file for akaigent tests.

This file contains shared fixtures and configuration for all tests.
"""

import os
import pytest
from unittest.mock import patch


@pytest.fixture(autouse=True)
def mock_env_vars():
    """
    Automatically mock environment variables for all tests.

    This ensures tests don't depend on actual environment variables
    and prevents accidental API calls to external services.
    """
    with patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-openai-key",
            "ASANA_TOKEN": "test-asana-token",
            "RAG_STORAGE_PATH": "./test_asana_rag_db",
            "EMBEDDING_MODEL": "openai:text-embedding-ada-002",
            "LANGUAGE_MODEL": "test-language-model",
        },
    ):
        yield


@pytest.fixture
def temp_rag_storage(tmp_path):
    """
    Provide a temporary directory for RAG storage during tests.

    Args:
        tmp_path: pytest fixture that provides a temporary directory

    Returns:
        Path to temporary RAG storage directory
    """
    rag_path = tmp_path / "test_rag_db"
    rag_path.mkdir(exist_ok=True)
    return str(rag_path)
