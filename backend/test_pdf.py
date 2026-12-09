
from rag.pdf_loader import (
    extract_text_from_pdf,
    extract_structured_pdf
)
from rag.chunking_v2 import split_structured_pdf_into_chunks


file_path = "8 sem project ppt 28 modified1.pdf"


# Test 1: Extract plain text from PDF
print("\n--- PLAIN TEXT EXTRACTION ---")

text = extract_text_from_pdf(file_path)

print(text[:2000])


# Test 2: Extract structured PDF data
print("\n--- STRUCTURED PDF EXTRACTION ---")

pages = extract_structured_pdf(file_path)

print("Total pages:", len(pages))


# Test 3: Generate structured chunks
print("\n--- STRUCTURED CHUNKING ---")

chunks = split_structured_pdf_into_chunks(
    pages,
    chunk_size=1000,
    overlap=100
)

print("Total chunks:", len(chunks))

for i, chunk in enumerate(chunks):
    print(f"\n--- Chunk {i + 1} ---")
    print(chunk)
