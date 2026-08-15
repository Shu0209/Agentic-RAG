import logfire
from pypdf import PdfReader


def parse_pdf(file_path: str) -> str:
    """
    Extract text from a PDF locally using pypdf.

    Falls back to pdfplumber for pages that yield no text.
    This version preserves page order.
    """
    with logfire.span("PDF Parsing (local)", filename=file_path):
        try:
            reader = PdfReader(file_path)
            total_pages = len(reader.pages)

            logfire.info(f"PDF has {total_pages} pages.")

            text_parts: list[str] = [""] * total_pages
            blank_pages: list[int] = []

            for page_index, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                text_parts[page_index] = text

                if not text.strip():
                    blank_pages.append(page_index)

            # Fallback: use pdfplumber for pages where pypdf returned blank text
            if blank_pages:
                logfire.info(
                    f"pypdf returned blank on pages "
                    f"{[page + 1 for page in blank_pages]} - retrying with pdfplumber."
                )

                try:
                    import pdfplumber

                    with pdfplumber.open(file_path) as pdf:
                        for page_index in blank_pages:
                            if page_index >= len(pdf.pages):
                                continue

                            fallback_text = pdf.pages[page_index].extract_text() or ""

                            if fallback_text.strip():
                                text_parts[page_index] = fallback_text

                except Exception as plumber_err:
                    logfire.warning(f"pdfplumber fallback failed: {plumber_err}")

            full_text = "\n".join(part.strip() for part in text_parts if part.strip())

            if not full_text.strip():
                logfire.warning(
                    f"No text extracted from {file_path}. "
                    f"File may be fully image-based."
                )
            else:
                logfire.info(
                    f"Extracted {len(full_text)} characters from {file_path}."
                )

            return full_text

        except Exception as e:
            logfire.error(f"PDF parse failed for {file_path}: {e}")
            raise