import chromadb
from chromadb import Settings


def inspect_chromadb() -> None:
    """Inspect contents of the ChromaDB 'asana_tasks' collection.

    Connects to the local ChromaDB instance at './asana_rag_db', fetches all entries
    from the 'asana_tasks' collection, and prints metadata, truncated document content,
    and embedding info for each task.

    :return: None
    """
    client = chromadb.PersistentClient(
        path="./asana_rag_db",
        settings=Settings(anonymized_telemetry=False),
    )
    collection = client.get_collection("asana_tasks")

    print("Fetching all task entries from ChromaDB...")
    results = collection.get(include=["metadatas", "documents", "embeddings"])

    count = len(results["ids"])
    print(f"Total tasks found: {count}")

    for i in range(count):
        task_id = results["ids"][i]
        metadata = results["metadatas"][i]
        document = results["documents"][i]
        embedding = results["embeddings"][i]

        print("=" * 60)
        print(f"Task ID: {task_id}")
        print(f"Metadata: {metadata}")
        print(f"Document (first 200 chars): {document[:200] if document else 'None'}")
        if embedding is not None and len(embedding) > 0:
            print(f"Embedding length: {len(embedding)}")
        else:
            print("Embedding: None")
