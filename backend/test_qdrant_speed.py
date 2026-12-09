
import time

from qdrant_db import qdrant_client
from rag.embeddings import generate_embeddings

question = "What is a password strength tester?"

# Generate embedding once, outside the search timer
query = generate_embeddings([question])[0].tolist()

# Run five consecutive searches
for i in range(5):
    start = time.perf_counter()

    results = qdrant_client.query_points(
        collection_name="knowledge_chunks",
        query=query,
        query_filter={
            "must": [
                {
                    "key": "knowledge_base_id",
                    "match": {"value": 6}
                }
            ]
        },
        limit=3,
        with_payload=True
    )

    elapsed = time.perf_counter() - start

    print(f"Search {i + 1}: {elapsed:.4f} seconds")
    print(f"Results found: {len(results.points)}")
