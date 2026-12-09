
import pymupdf


def extract_text_from_pdf(file_path: str) -> str:
    extracted_text = ""

    with pymupdf.open(file_path) as pdf:
        for page in pdf:
            extracted_text += page.get_text()

    print("\n--- EXTRACTED PDF TEXT ---")
    print(extracted_text)

    return extracted_text


def is_valid_table(table) -> bool:
    expected_cells = table.row_count * table.col_count
    actual_cells = len(table.cells)

    if expected_cells == 0:
        return False

    if actual_cells != expected_cells:
        return False

    rows = table.extract()

    non_empty_cells = sum(
        1
        for row in rows
        for cell in row
        if cell and str(cell).strip()
    )

    if non_empty_cells == 0:
        return False

    return True


def block_overlaps_table(
    block_bbox,
    table_bbox,
    min_overlap: float = 0.5
) -> bool:

    bx0, by0, bx1, by1 = block_bbox
    tx0, ty0, tx1, ty1 = table_bbox

    intersection_width = max(
        0,
        min(bx1, tx1) - max(bx0, tx0)
    )

    intersection_height = max(
        0,
        min(by1, ty1) - max(by0, ty0)
    )

    intersection_area = (
        intersection_width * intersection_height
    )

    block_area = (bx1 - bx0) * (by1 - by0)

    if block_area <= 0:
        return False

    overlap_ratio = intersection_area / block_area

    return overlap_ratio >= min_overlap


def extract_structured_pdf(file_path: str) -> list[dict]:
    pages = []

    with pymupdf.open(file_path) as pdf:

        for page_number, page in enumerate(pdf, start=1):

            page_data = page.get_text("dict")

            blocks = []
            tables = []

            # Detect and validate tables
            table_finder = page.find_tables()

            for table in table_finder.tables:

                if not is_valid_table(table):
                    continue

                tables.append({
                    "rows": table.extract(),
                    "bbox": table.bbox
                })

            # Extract regular text blocks
            for block in page_data["blocks"]:

                if block.get("type") != 0:
                    continue

                block_bbox = block["bbox"]

                # Skip text blocks that belong to detected tables
                overlaps_table = any(
                    block_overlaps_table(
                        block_bbox,
                        table["bbox"]
                    )
                    for table in tables
                )

                if overlaps_table:
                    continue

                lines = []

                for line in block["lines"]:

                    line_text = "".join(
                        span["text"]
                        for span in line["spans"]
                    )

                    if line_text.strip():
                        lines.append(line_text)

                block_text = "\n".join(lines).strip()

                if not block_text:
                    continue

                spans = [
                    span
                    for line in block["lines"]
                    for span in line["spans"]
                ]

                blocks.append({
                    "text": block_text,
                    "bbox": block_bbox,
                    "max_font_size": max(
                        (span["size"] for span in spans),
                        default=0
                    ),
                    "spans": [
                        {
                            "text": span["text"],
                            "font": span["font"],
                            "size": span["size"],
                            "flags": span["flags"],
                            "bbox": span["bbox"]
                        }
                        for span in spans
                    ]
                })

            pages.append({
                "page_number": page_number,
                "width": page.rect.width,
                "height": page.rect.height,
                "blocks": blocks,
                "tables": tables
            })

    return pages
