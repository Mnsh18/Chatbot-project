from rag.chunking_v2 import build_document_sections
from pathlib import Path

from rag.pdf_loader import extract_structured_pdf
from rag.chunking_v2 import (
    get_repeated_page_elements,
    remove_repeated_page_elements,
    get_typical_font_size,
    is_heading
)

pdf_files = [
    "beccd026-d4d8-4746-8e43-e2b799e05856.pdf",
    
]

for filename in pdf_files:
    pdf_path = Path("uploads") / filename

    print("\n========== PDF:", filename, "==========")

    pages = extract_structured_pdf(str(pdf_path))
    for block in pages[0]["blocks"]:
        if (
            "Document scope" in block["text"]
            or "Important response rules" in block["text"]
        ):
            print("\nDEBUG BLOCK:", block["text"])
            for span in block["spans"]:
                print(
                    "TEXT:", repr(span["text"]),
                    "| FONT:", span["font"],
                    "| FLAGS:", span["flags"],
                    "| SIZE:", span["size"]
                )
    repeated_elements = get_repeated_page_elements(pages)

    cleaned_pages = remove_repeated_page_elements(
        pages,
        repeated_elements
    )

    print("REPEATED HEADERS/FOOTERS:", repeated_elements)

    for page in cleaned_pages:
        print(f"\n--- PAGE {page['page_number']} ---")

        typical_font_size = get_typical_font_size(page["blocks"])

        for block in page["blocks"]:
            heading = is_heading(block, typical_font_size)

            print(
                "HEADING:" if heading else "CONTENT:",
                block["text"],
                "| FONT:",
                block["max_font_size"]
            )

sections = build_document_sections(pages)

print("\n========== DOCUMENT SECTIONS ==========")

for index, section in enumerate(sections, start=1):
    print(f"\nSECTION {index}: {section['title']}")
    print("PAGES:", section["page_start"], "-", section["page_end"])

    for content in section["content"]:
        print(content)