import os
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest

from akaigent.agent_tools.asana.rag import RagSystem


@pytest.fixture
def cache_dir(tmp_path):
    cache_path = tmp_path / "embedding_cache"
    cache_path.mkdir()
    return str(cache_path)


@pytest.fixture
def rag_system(cache_dir):
    rag = RagSystem(cache_path=cache_dir)
    return rag


@pytest.mark.asyncio
async def test_cache_miss_and_save(rag_system, tmp_path):
    """Test that embedding is generated and saved on cache miss."""
    fake_embedding = [0.1, 0.2, 0.3]

    with (
        patch.object(
            rag_system,
            "_normalize_text",
            wraps=rag_system._normalize_text,
        ) as norm_mock,
        patch("akaigent.agent_tools.asana.rag.AsyncOpenAI") as mock_openai,
    ):
        mock_client = mock_openai.return_value
        mock_client.embeddings.create = AsyncMock(
            return_value=type(
                "Resp",
                (),
                {"data": [type("D", (), {"embedding": fake_embedding})]},
            )(),
        )

        text = "Test task description"
        result = await rag_system.get_embedding(text)

        assert result == fake_embedding

        # Check file saved
        key_hash = rag_system._hash_text(rag_system._normalize_text(text))
        cache_file = os.path.join(rag_system.cache_path, f"{key_hash}.npy")
        assert os.path.exists(cache_file)
        loaded = np.load(cache_file)
        assert np.allclose(loaded, fake_embedding)


@pytest.mark.asyncio
async def test_cache_hit(rag_system, tmp_path):
    """Test that embedding is loaded from cache if present."""
    fake_embedding = [0.4, 0.5, 0.6]
    text = "Another task description"
    key_hash = rag_system._hash_text(rag_system._normalize_text(text))
    cache_file = os.path.join(rag_system.cache_path, f"{key_hash}.npy")
    np.save(cache_file, np.array(fake_embedding, dtype=np.float32))

    with patch("akaigent.agent_tools.asana.rag.AsyncOpenAI") as mock_openai:
        # Should not call API
        mock_client = mock_openai.return_value
        mock_client.embeddings.create = AsyncMock()

        result = await rag_system.get_embedding(text)
        assert np.allclose(result, fake_embedding)
        mock_client.embeddings.create.assert_not_called()


@pytest.mark.asyncio
async def test_corrupted_cache_file(rag_system, tmp_path):
    """Test that corrupted cache file triggers regeneration."""
    fake_embedding = [0.7, 0.8, 0.9]
    text = "Corrupted cache test"
    key_hash = rag_system._hash_text(rag_system._normalize_text(text))
    cache_file = os.path.join(rag_system.cache_path, f"{key_hash}.npy")

    # Write invalid data
    with open(cache_file, "wb") as f:
        f.write(b"not a numpy file")

    with patch("akaigent.agent_tools.asana.rag.AsyncOpenAI") as mock_openai:
        mock_client = mock_openai.return_value
        mock_client.embeddings.create = AsyncMock(
            return_value=type(
                "Resp",
                (),
                {"data": [type("D", (), {"embedding": fake_embedding})]},
            )(),
        )

        result = await rag_system.get_embedding(text)
        assert result == fake_embedding
        # Cache file should be replaced with valid numpy file
        loaded = np.load(cache_file)
        assert np.allclose(loaded, fake_embedding)
