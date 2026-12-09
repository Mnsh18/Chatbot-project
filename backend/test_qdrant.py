from rag.embeddings import generate_embeddings
from rag.vector_store import create_collection, store_embeddings
from qdrant_db import qdrant_client
qdrant_client.delete_collection(
    collection_name="knowledge_chunks"
)

# Sample text chunks
chunks = [
    "Phishing websites steal sensitive information.",
    "Machine learning helps detect malicious URLs.",
    "Random Forest is a machine learning algorithm."
]

# Generate embeddings
embeddings = generate_embeddings(chunks)

# Create collection if it doesn't exist
create_collection()

# Store embeddings and text in Qdrant
store_embeddings(
    embeddings=embeddings,
    chunks=chunks,
    knowledge_base_id=1,
    document_id=5
)

print("Embeddings stored successfully!")

# Check the number of stored points
result = qdrant_client.count(
    collection_name="knowledge_chunks",
    exact=True
)

print("Total points:", result.count)
records = qdrant_client.scroll(
    collection_name="knowledge_chunks",
    limit=10,
    with_payload=True,
    with_vectors=False
)

for point in records[0]:
    print("\nText:", point.payload["text"])
    print("Knowledge Base ID:", point.payload["knowledge_base_id"])
    print("Document ID:", point.payload["document_id"])
    print("Chunk Index:", point.payload["chunk_index"])

from rag.embeddings import generate_embeddings
from rag.vector_store import (
    create_collection,
    store_embeddings,
    search_similar_chunks
)
from qdrant_db import qdrant_client
# Visitor's question
question = "How can machine learning identify phishing websites?"

# Convert question into an embedding
query_embedding = generate_embeddings([question])[0]

# Search Qdrant
search_results = search_similar_chunks(
    query_embedding=query_embedding,
    knowledge_base_id=1,
    limit=3
)

# Display results
print("\n--- Semantic Search Results ---")

for result in search_results:
    print("\nText:", result.payload["text"])
    print("Score:", result.score)