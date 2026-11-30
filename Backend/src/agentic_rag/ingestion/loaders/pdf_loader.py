import re
from pathlib import Path

import logfire
import pdfplumber


def convert_table_to_markdown(rows: list[list[str | None]]) -> str:
    cleaned_rows = []
    for row in rows:
        cells = [
            re.sub(r"\s+", " ", (cell or "").strip()).replace("|", r"\|")
            for cell in row
        ]
        if any(cells):
            cleaned_rows.append(cells)

    if not cleaned_rows:
        return ""

    column_count = max(len(r) for r in cleaned_rows)
    cleaned_rows = [r + [""] * (column_count - len(r)) for r in cleaned_rows]

    header = cleaned_rows[0]
    markdown_table = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * column_count) + " |",
    ]
    for row in cleaned_rows[1:]:
        markdown_table.append("| " + " | ".join(row) + " |")

    return "\n".join(markdown_table)


def _clean_page_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def _extract_page_with_tables(page) -> str:
    tables = sorted(page.find_tables(), key=lambda t: t.bbox[1])
    if not tables:
        return _clean_page_text(page.extract_text() or "")

    blocks: list[str] = []
    cursor_y = 0.0

    for table in tables:
        top, bottom = table.bbox[1], table.bbox[3]

        if top > cursor_y:
            band = page.crop((0, cursor_y, page.width, top))
            band_text = _clean_page_text(band.extract_text() or "")
            if band_text:
                blocks.append(band_text)

        md_table = convert_table_to_markdown(table.extract())
        if md_table:
            blocks.append(md_table)

        cursor_y = max(cursor_y, bottom)

    if cursor_y < page.height:
        band = page.crop((0, cursor_y, page.width, page.height))
        band_text = _clean_page_text(band.extract_text() or "")
        if band_text:
            blocks.append(band_text)

    return "\n\n".join(blocks)


def parse_pdf(file_path: str) -> str:
    path = Path(file_path)

    with logfire.span("📁 PDF Parsing (local)", file_name=path.name):
        try:
            if not path.is_file():
                raise FileNotFoundError(f"File not found: {file_path}")

            text_parts: list[str] = []

            with pdfplumber.open(str(path)) as pdf:
                logfire.info(f"PDF has {len(pdf.pages)} pages.")

                for page in pdf.pages:
                    page_text = _extract_page_with_tables(page)
                    if page_text.strip():
                        text_parts.append(page_text)

            full_text = "\n\n".join(part.strip() for part in text_parts if part.strip())

            if not full_text.strip():
                logfire.warning(
                    f"No text extracted from {path.name}. File may be image-based."
                )
            else:
                logfire.info(
                    "PDF parsing completed",
                    file_name=path.name,
                    extracted_characters=len(full_text),
                )

            return full_text

        except Exception as e:
            logfire.error("PDF parsing failed", file_name=path.name, error=str(e))
            raise


if __name__ == "__main__":
    path = "tests/fixtures/leadership_team.pdf"
    print(parse_pdf(path))
