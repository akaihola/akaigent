from __future__ import annotations

import hashlib
import os
from typing import Any

import chromadb
import numpy as np
from chromadb import Settings
from logfire import log, span
from openai import AsyncOpenAI


class RagSystem:
    """Local RAG system for Asana tasks."""

    def __init__(
        self,
        storage_path: str = "./asana_rag_db",
        embedding_model: str = "openai:text-embedding-ada-002",
        openai_api_key: str | None = None,
        openai_api_base: str | None = None,
        cache_path: str | None = None,
    ):
        """Initialize the RAG system.

        Args:
            storage_path: Path to store the ChromaDB database
            embedding_model: Model to use for embeddings
            openai_api_key: OpenAI or OpenRouter API key
            openai_api_base: Base URL for OpenAI-compatible API (e.g., OpenRouter)

        """
        self.storage_path = storage_path
        self.embedding_model = embedding_model
        self.cache_path = cache_path or "./embedding_cache"

        # Always prefer OPENAI_API_KEY for OpenAI embeddings, regardless of USE_OPENROUTER
        if self.embedding_model.startswith("openai:"):
            self.openai_api_key = os.getenv("OPENAI_API_KEY")
        else:
            self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        self.openai_api_base = openai_api_base
        self.client = None
        self.collection = None

        if self.embedding_model.startswith("openai:") and not self.openai_api_key:
            raise ValueError("OpenAI API key is required for OpenAI embedding models")

    async def initialize(self) -> None:
        """Initialize the RAG system."""
        with span("Initializing RAG system"):
            # Create directories if they don't exist
            os.makedirs(self.storage_path, exist_ok=True)
            os.makedirs(self.cache_path, exist_ok=True)

            # Initialize ChromaDB
            self.client = chromadb.PersistentClient(
                path=self.storage_path,
                settings=Settings(anonymized_telemetry=False),
            )

            # Get or create collection
            try:
                self.collection = self.client.get_collection(name="asana_tasks")
                log(
                    "info",
                    "Loaded existing RAG collection",
                    {"count": self.collection.count()},
                )
            except Exception:
                self.collection = self.client.create_collection(
                    name="asana_tasks",
                    metadata={"hnsw:space": "cosine"},
                )
                log("info", "Created new RAG collection")

    async def clear(self) -> None:
        """Delete and recreate the RAG collection."""
        with span("Clearing RAG collection"):
            try:
                self.client.delete_collection("asana_tasks")
            except Exception:
                pass
            self.collection = self.client.create_collection(
                name="asana_tasks",
                metadata={"hnsw:space": "cosine"},
            )

    async def get_embedding(self, text: str) -> list[float]:
        """Get embedding for text using the configured model, with disk cache."""
        with span("Generating embedding"):
            norm_text = self._normalize_text(text)
            key_hash = self._hash_text(norm_text)
            cache_file = os.path.join(self.cache_path, f"{key_hash}.npy")

            # Try to load from cache
            if os.path.exists(cache_file):
                try:
                    embedding = np.load(cache_file).tolist()
                    log(
                        "debug",
                        "Loaded embedding from cache",
                        {"cache_file": cache_file},
                    )
                    return embedding
                except Exception as e:
                    log(
                        "warning",
                        "Failed to load cached embedding, regenerating",
                        {"error": str(e)},
                    )
                    try:
                        os.remove(cache_file)
                    except Exception:
                        pass

            # Cache miss: generate embedding
            if self.embedding_model.startswith("openai:"):
                model_name = self.embedding_model.split(":", 1)[1]
                openai_client = AsyncOpenAI(
                    api_key=self.openai_api_key,
                    base_url="https://api.openai.com/v1",
                )
                response = await openai_client.embeddings.create(
                    input=text,
                    model=model_name,
                )
                embedding = response.data[0].embedding
                # Save to cache
                try:
                    np.save(cache_file, np.array(embedding, dtype=np.float32))
                    log("debug", "Saved embedding to cache", {"cache_file": cache_file})
                except Exception as e:
                    log(
                        "warning",
                        "Failed to save embedding to cache",
                        {"error": str(e)},
                    )
                return embedding

            raise ValueError(f"Unsupported embedding model: {self.embedding_model}")

    async def add_task(self, task: dict[str, Any]) -> None:
        """Add or update a task in the RAG system."""
        task_id = task.get("gid", "UNKNOWN_GID")

        print(f"[RAG] Adding task {task_id}")
        print(f"[RAG] Task keys: {list(task.keys())}")

        # Prepare text content for embedding
        try:
            text_content = (
                f"Task: {task.get('name', '')}\n\nDescription: {task.get('notes', '')}"
            )
        except Exception as e:
            print(f"[RAG] Error preparing text_content: {e}")
            raise

        # Get metadata to store
        try:
            metadata = {
                "task_id": task_id,
                "task_name": task.get("name", ""),
                "completed": task.get("completed", False),
                "due_on": task.get("due_on", ""),
                "workspace_id": (
                    task.get("workspace", {}).get("gid", "")
                    if task.get("workspace")
                    else ""
                ),
                "workspace_name": (
                    task.get("workspace", {}).get("name", "")
                    if task.get("workspace")
                    else ""
                ),
                "created_at": task.get("created_at", ""),
                "modified_at": task.get("modified_at", ""),
            }
        except Exception as e:
            print(f"[RAG] Error preparing metadata: {e}")
            raise

        # Sanitize metadata: replace None with empty string
        metadata = {k: ("" if v is None else v) for k, v in metadata.items()}

        # Add project information if available
        if task.get("projects"):
            project_ids = [p.get("gid") for p in task["projects"] if p.get("gid")]
            project_names = [p.get("name") for p in task["projects"] if p.get("name")]
            metadata["project_ids"] = ",".join(project_ids)
            metadata["project_names"] = ",".join(project_names)

        print(f"[RAG] Metadata prepared: {metadata}")

        # Generate embedding
        try:
            embedding = await self.get_embedding(text_content)
        except Exception as e:
            print(f"[RAG] Error generating embedding: {e}")
            raise

        print(f"[RAG] Embedding generated for task {task_id}")

        # Add to collection
        with span("Adding task to RAG"):
            # Check if the task already exists
            try:
                self.collection.delete(ids=[task_id])
            except Exception as e:
                log(
                    "warning",
                    "Delete before add failed",
                    {"task_id": task_id, "error": str(e)},
                )

            # Log metadata before adding
            log(
                "debug",
                "Adding task metadata",
                {"task_id": task_id, "metadata": metadata},
            )

            print(f"[RAG] Adding to collection: task_id={task_id}")

            # Add the task
            self.collection.add(
                ids=[task_id],
                embeddings=[embedding],
                metadatas=[metadata],
                documents=[text_content],
            )

    async def delete_task(self, task_id: str) -> None:
        """Delete a task from the RAG system."""
        with span("Deleting task from RAG", task_id=task_id):
            try:
                self.collection.delete(ids=[task_id])
            except Exception as e:
                log("error", "Error deleting task from RAG", {"error": str(e)})

    async def search(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search for tasks matching the query and filters."""
        with span("Searching RAG", query=query, filters=filters, limit=limit):
            # Convert filters to ChromaDB format if provided
            chroma_filter = None
            if filters:
                chroma_filter = {}
                for key, value in filters.items():
                    if key == "completed" and isinstance(value, bool):
                        chroma_filter[key] = {"$eq": value}
                    elif key in ["workspace_id", "project_ids"]:
                        if isinstance(value, str):
                            # For project_ids, check if the value is contained in the
                            # comma-separated string
                            if key == "project_ids":
                                chroma_filter[key] = {"$contains": value}
                            else:
                                chroma_filter[key] = {"$eq": value}

            # Generate query embedding
            query_embedding = await self.get_embedding(query)

            # Search collection
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=limit,
                where=chroma_filter,
            )

            # Format results
            formatted_results = []
            if results["ids"] and len(results["ids"][0]) > 0:
                for i, task_id in enumerate(results["ids"][0]):
                    metadata = results["metadatas"][0][i]
                    document = results["documents"][0][i]
                    distance = (
                        results.get("distances", [[]])[0][i]
                        if "distances" in results
                        else None
                    )

                    formatted_results.append(
                        {
                            "task_id": task_id,
                            "metadata": metadata,
                            "content": document,
                            "relevance": (
                                1.0 - distance if distance is not None else None
                            ),
                        },
                    )

            return formatted_results

    def _normalize_text(self, text: str) -> str:
        """Normalize text for consistent hashing."""
        import re

        text = text.strip().lower()
        text = re.sub(r"\s+", " ", text)
        return text

    def _hash_text(self, text: str) -> str:
        """Hash normalized text to create cache key."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
