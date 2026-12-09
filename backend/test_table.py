
from rag.pdf_loader import extract_structured_pdf
from pathlib import Path

pdf_path = next(
    Path("uploads").glob(
        "1fea004a-3f75-4ae1-8eeb-ba6b4f9a57cb.pdf"
    )
)

pages = extract_structured_pdf(str(pdf_path))
pages = pages[2:3]

for page in pages:
    print("\nPAGE:", page["page_number"])

    print("\n--- TABLES ---")
    for table in page["tables"]:
        for row in table["rows"]:
            print(" | ".join(str(cell) for cell in row if cell))

    print("\n--- REGULAR BLOCK TEXT ---")
    for block in page["blocks"]:
        print(block["text"])
