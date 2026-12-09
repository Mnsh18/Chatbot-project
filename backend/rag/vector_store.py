from qdrant_client.models import Distance, VectorParams
from qdrant_db import qdrant_client
import uuid
from qdrant_client.models import PointStruct
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FilterSelector,
    FieldCondition,
    MatchValue
)

COLLECTION_NAME = "knowledge_chunks"


def create_collection():
    if not qdrant_client.collection_exists(COLLECTION_NAME):
        qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=384,
                distance=Distance.COSINE
            )
        )
def store_embeddings(
    embeddings,
    chunks: list[str],
    knowledge_base_id: int,
    document_id: int
):
    points = []

    for index, (embedding, chunk) in enumerate(zip(embeddings, chunks)):
        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=embedding.tolist(),
            payload={
                "text": chunk,
                "knowledge_base_id": knowledge_base_id,
                "document_id": document_id,
                "chunk_index": index
            }
        )

        points.append(point)

    qdrant_client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )
def search_similar_chunks(
    query_embedding,
    knowledge_base_id: int,
    limit: int = 3
):
    results = qdrant_client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_embedding.tolist(),
        query_filter={
            "must": [
                {
                    "key": "knowledge_base_id",
                    "match": {
                        "value": knowledge_base_id
                    }
                }
            ]
        },
        limit=limit,
        with_payload=True
    )

    return results.points
def delete_document_embeddings(
    knowledge_base_id: int,
    document_id: int
):
    qdrant_client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="knowledge_base_id",
                        match=MatchValue(value=knowledge_base_id)
                    ),
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=document_id)
                    )
                ]
            )
        ),
        wait=True
    )


def delete_knowledge_base_embeddings(
    knowledge_base_id: int
):
    qdrant_client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="knowledge_base_id",
                        match=MatchValue(value=knowledge_base_id)
                    )
                ]
            )
        ),
        wait=True
    )
def inspect_knowledge_base_vectors(knowledge_base_id: int):
    results = qdrant_client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter={
            "must": [
                {
                    "key": "knowledge_base_id",
                    "match": {
                        "value": knowledge_base_id
                    }
                }
            ]
        },
        limit=100,
        with_payload=True,
        with_vectors=False
    )

    points, _ = results

    document_counts = {}

    for point in points:
        document_id = point.payload["document_id"]

        document_counts[document_id] = (
            document_counts.get(document_id, 0) + 1
        )

    return document_counts

def get_knowledge_base_chunks(knowledge_base_id: int):
    chunks = []
    next_offset = None

    while True:
        points, next_offset = qdrant_client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter={
                "must": [
                    {
                        "key": "knowledge_base_id",
                        "match": {
                            "value": knowledge_base_id
                        }
                    }
                ]
            },
            limit=100,
            offset=next_offset,
            with_payload=True,
            with_vectors=False
        )

        for point in points:
            text = (point.payload or {}).get("text")

            if isinstance(text, str) and text.strip():
                chunks.append(text.strip())

        if next_offset is None:
            break

    return chunks