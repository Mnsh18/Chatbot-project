from statistics import median
from collections import Counter
import re
def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\d+", "", text)
    return text
def get_repeated_page_elements(
    pages: list[dict],
    edge_threshold: float = 0.05,
    repeat_threshold: float = 0.5
) -> set[str]:

    element_counts = Counter()

    for page in pages:
        page_height = page["height"]

        for block in page["blocks"]:
            text = normalize_text(block["text"])

            if not text:
                continue

            y0 = block["bbox"][1]
            y1 = block["bbox"][3]

            is_header = y0 <= page_height * edge_threshold
            is_footer = y1 >= page_height * (1 - edge_threshold)

            if is_header or is_footer:
                element_counts[text] += 1

    minimum_repeats = max(2, int(len(pages) * repeat_threshold))

    return {
        text
        for text, count in element_counts.items()
        if count >= minimum_repeats
    }

def remove_repeated_page_elements(
    pages: list[dict],
    repeated_elements: set[str]
) -> list[dict]:

    cleaned_pages = []

    for page in pages:
        cleaned_page = page.copy()

        cleaned_page["blocks"] = [
            block
            for block in page["blocks"]
            if normalize_text(block["text"]) not in repeated_elements
        ]

        cleaned_pages.append(cleaned_page)

    return cleaned_pages


def table_to_text(table: dict) -> str:
    rows = table.get("rows", [])

    if not rows:
        return ""

    formatted_rows = []

    for row in rows:
        cells = [
            re.sub(r"\s+", " ", str(cell)).strip()
            for cell in row
        ]

        if any(cells):
            formatted_rows.append(" | ".join(cells))

    return "\n".join(formatted_rows)





def get_page_elements(page: dict) -> list[dict]:
    elements = []

    for block in page.get("blocks", []):
        spans = block.get("spans", [])
        block_text = block.get("text", "").strip()

        # Keep bullet blocks together instead of splitting bold labels.
        has_bullet = (
            bool(re.match(r"^(?:[•▪➢●*]|[-–—])\s*", block_text))
            or any(
                re.fullmatch(r"[•▪➢●]", span.get("text", "").strip())
                for span in spans
            )
        )

        if has_bullet:
            elements.append({
                "type": "text",
                "content": block_text,
                "y_position": block["bbox"][1],
                "block": block
            })
            continue

        if not spans:
            text = block_text

            if text:
                elements.append({
                    "type": "text",
                    "content": text,
                    "y_position": block["bbox"][1],
                    "block": block
                })

            continue

        heading_spans = []
        content_spans = []

        for span in spans:
            text = span["text"].strip()

            if not text:
                continue

            is_bold = bool(span.get("flags", 0) & 16)
            is_bullet = bool(re.match(r"^[•▪➢●*\\-]", text))
            is_label = text.endswith(":")
            is_sentence_end = text.endswith((".", "!", "?", ";", ","))

            is_standalone_heading = (
                is_bold
                and 3 <= len(text) <= 120
                and not is_bullet
                and not is_label
                and not is_sentence_end
            )

            if is_standalone_heading:
                heading_spans.append(span)
            else:
                content_spans.append(span)

        # Add heading spans as separate elements.
        for span in heading_spans:
            text = span["text"].strip()

            synthetic_block = {
                "text": text,
                "bbox": span["bbox"],
                "max_font_size": span["size"],
                "spans": [span]
            }

            elements.append({
                "type": "text",
                "content": text,
                "y_position": span["bbox"][1],
                "block": synthetic_block
            })

        # Keep the remaining content together.
        if content_spans:
            content = "\n".join(
                span["text"].strip()
                for span in content_spans
                if span["text"].strip()
            )

            content_block = {
                "text": content,
                "bbox": block["bbox"],
                "max_font_size": max(
                    span["size"] for span in content_spans
                ),
                "spans": content_spans
            }

            elements.append({
                "type": "text",
                "content": content,
                "y_position": min(
                    span["bbox"][1] for span in content_spans
                ),
                "block": content_block
            })

    # Add tables.
    for table in page.get("tables", []):
        content = table_to_text(table)

        if content:
            elements.append({
                "type": "table",
                "content": content,
                "y_position": table["bbox"][1],
                "block": None
            })

    elements.sort(key=lambda element: element["y_position"])

    return elements




def build_document_sections(pages: list[dict]) -> list[dict]:
    repeated_elements = get_repeated_page_elements(pages)

    cleaned_pages = remove_repeated_page_elements(
        pages,
        repeated_elements
    )

    sections = []

    current_section = {
        "title": "Document content",
        "content": [],
        "page_start": None,
        "page_end": None
    }

    for page in cleaned_pages:
        page_number = page["page_number"]

        typical_font_size = get_typical_font_size(
            page["blocks"]
        )

        elements = get_page_elements(page)

        for element in elements:
            content = element["content"]

            is_heading_block = (
                element["type"] == "text"
                and is_heading(
                    element["block"],
                    typical_font_size
                )
            )

            if is_heading_block:
                if current_section["content"]:
                    sections.append(current_section)

                current_section = {
                    "title": content,
                    "content": [],
                    "page_start": page_number,
                    "page_end": page_number
                }

            else:
                if current_section["page_start"] is None:
                    current_section["page_start"] = page_number

                current_section["content"].append(content)
                current_section["page_end"] = page_number

    if current_section["content"]:
        sections.append(current_section)

    return sections

def is_heading(block: dict, typical_font_size: float) -> bool:
    text = block["text"].strip()

    if not text or typical_font_size <= 0:
        return False

    # Bullet points are content, not section headings.
    if re.match(r"^[•▪➢●\-*]", text):
        return False

    is_short = (
        len(text) <= 120
        and len(text.splitlines()) <= 2
    )

    font_size = block["max_font_size"]

    is_large = (
        typical_font_size * 1.2 <= font_size <= typical_font_size * 3
    )

    spans = block.get("spans", [])

    bold_characters = sum(
        len(span["text"])
        for span in spans
        if span["flags"] & 16
    )

    total_characters = sum(
        len(span["text"])
        for span in spans
    )

    is_bold = (
        total_characters > 0
        and bold_characters / total_characters >= 0.8
    )

    is_numbered = bool(
        re.match(r"^\d+(?:\.\d+)*\.?\s+\S", text)
    )

    return is_short and (is_large or is_numbered or is_bold)


def get_typical_font_size(blocks: list[dict]) -> float:
    font_sizes = [
        span["size"]
        for block in blocks
        for span in block["spans"]
        if span["size"] > 0
    ]

    if not font_sizes:
        return 0

    return median(font_sizes)



def split_structured_pdf_into_chunks(
    pages: list[dict],
    chunk_size: int = 1000,
    overlap: int = 100
) -> list[str]:
    """
    Convert structured PDF pages into section-aware text chunks.
    Keeps section headings with their content and splits oversized
    paragraphs while maintaining character overlap.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be non-negative and smaller than chunk_size"
        )

    sections = build_document_sections(pages)
    chunks = []

    for section in sections:
        title = section["title"]
        paragraphs = section["content"]

        if not paragraphs:
            continue

        heading = f"## {title}\n\n"
        available_size = chunk_size - len(heading)

        if available_size <= 0:
            raise ValueError(
                f"Section heading is too long for chunk_size: {title}"
            )

        current_chunk = heading

        for paragraph in paragraphs:
            paragraph = paragraph.strip()

            if not paragraph:
                continue

            # Handle paragraphs larger than the available chunk space.
            if len(paragraph) > available_size:

                # Save existing content before splitting the paragraph.
                if current_chunk.strip() != heading.strip():
                    chunks.append(current_chunk.strip())

                current_chunk = heading

                start = 0

                while start < len(paragraph):
                    end = min(start + available_size, len(paragraph))

                    # Prefer splitting at a word boundary.
                    if end < len(paragraph):
                        split_position = paragraph.rfind(" ", start, end)

                        if split_position > start:
                            end = split_position

                    part = paragraph[start:end].strip()

                    if part:
                        chunks.append((heading + part).strip())

                    if end >= len(paragraph):
                        break

                    # Move backwards to preserve overlap.
                    next_start = max(start + 1, end - overlap)

                    # Avoid starting in the middle of a word.
                    next_space = paragraph.find(" ", next_start, end)

                    if next_space != -1:
                        next_start = next_space + 1

                    start = next_start

                continue

            # Add normal paragraphs while they fit.
            if len(current_chunk) + len(paragraph) + 2 <= chunk_size:
                current_chunk += paragraph + "\n\n"

            else:
                if current_chunk.strip() != heading.strip():
                    chunks.append(current_chunk.strip())

                current_chunk = heading + paragraph + "\n\n"

        # Save the remaining content.
        if current_chunk.strip() != heading.strip():
            chunks.append(current_chunk.strip())

    return chunks



