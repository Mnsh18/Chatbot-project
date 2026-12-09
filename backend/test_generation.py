from rag.embeddings import generate_embeddings
from rag.vector_store import search_similar_chunks
from rag.generation import generate_answer

# User's question
question = "What is Random Forest?"

# Convert question into an embedding
query_embedding = generate_embeddings([question])[0]

# Retrieve relevant chunks from Qdrant
retrieved_chunks = search_similar_chunks(
    query_embedding=query_embedding,
    knowledge_base_id=1,
    limit=3
)
print("\nRetrieved Chunks:")

for chunk in retrieved_chunks:
    print("--------------------")
    print(chunk.payload["text"])
    print("Score:", chunk.score)
# Generate answer using Gemini
answer = generate_answer(
    question=question,
    retrieved_chunks=retrieved_chunks
)

print("User Question:", question)
print("\nGemini Answer:")
print(answer)