from rag.embeddings import generate_embeddings

chunks = [
    "Phishing websites steal sensitive information.",
    "Machine learning helps detect malicious URLs.",
    "Random Forest is a machine learning algorithm."
]

embeddings = generate_embeddings(chunks)

print("Embedding shape:", embeddings.shape)
print("First embedding:", embeddings[0])