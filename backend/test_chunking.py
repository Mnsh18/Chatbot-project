
from rag.pdf_loader import extract_structured_pdf
from rag.chunking_v2 import split_structured_pdf_into_chunks


file_path = "8 sem project ppt 28 modified1.pdf"

pages = extract_structured_pdf(file_path)

chunks = split_structured_pdf_into_chunks(
    pages,
    chunk_size=1000,
    overlap=100
)

print("Total pages:", len(pages))
print("Total chunks:", len(chunks))

for i, chunk in enumerate(chunks):
    print(f"\n--- Chunk {i + 1} ---")
    print(chunk)
