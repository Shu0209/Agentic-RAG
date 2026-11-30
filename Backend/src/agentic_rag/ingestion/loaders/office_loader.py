
from pathlib import Path

import logfire
from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from unstructured.partition.auto import partition





def convert_table_to_markdown(table) -> str:
    rows = []

    for row in table.rows:
        cells = [
            cell.text.strip().replace("\n", " ").replace("|", r"\|")
            for cell in row.cells
        ]
        rows.append(cells)

    if not rows:
        return ""

    markdown = [
        "| " + " | ".join(rows[0]) + " |",
        "| " + " | ".join(["---"] * len(rows[0])) + " |"
    ]

    for row in rows[1:]:
        markdown.append("| " + " | ".join(row) + " |")

    return "\n".join(markdown)


def _parse_pptx(file_path: str) -> str:
    prs = Presentation(file_path)
    slides_text = []


    for slide in prs.slides:
        content = []

        for shape in slide.shapes:

            if shape.is_placeholder:
                if shape.placeholder_format.type ==PP_PLACEHOLDER.SLIDE_NUMBER :
                    continue

            if shape.has_table:
                markdown_table = convert_table_to_markdown(shape.table)

                if markdown_table:
                    content.append(markdown_table)

            elif shape.has_text_frame:

                is_title = (
                    shape.is_placeholder
                    and shape.placeholder_format.type
                    in (
                        PP_PLACEHOLDER.TITLE,
                        PP_PLACEHOLDER.CENTER_TITLE
                    )
                )


                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()

                    if not text:
                        continue


                    if is_title:
                        text = f"# {text}"

                    elif paragraph.level == 0 and paragraph.font.size:
                        font_size = paragraph.font.size.pt

                        if font_size >= 24:
                            text = f"# {text}"
                        elif font_size >= 18:
                            text = f"## {text}"

                    content.append(text)

        if content:
            slides_text.append("\n\n".join(content))


    return "\n\n".join(slides_text)


def parse_office(file_path: str) -> str:

    path = Path(file_path)

    with logfire.span("📁 Office document parsing", file_name=path.name):
        try:
            if not path.is_file():
                raise FileNotFoundError(f"File not found: {file_path}")

            

            # Parse PowerPoint separately
            if path.suffix.lower() == ".pptx":
                full_text = _parse_pptx(str(path))

            # Parse other Office documents
            else:
                elements = partition(filename=str(path))

                full_text = "\n\n".join(
                    str(element).strip()
                    for element in elements
                    if str(element).strip()
                )

            if not full_text.strip():
                logfire.warning(
                    "Empty Office document",
                    file_name=path.name
                )
            else:
                logfire.info(
                    "Office parsing completed",
                    file_name=path.name,
                    extracted_characters=len(full_text)
                )

            return full_text

        except Exception as e:
            logfire.error(
                "Office parsing failed",
                file_name=path.name,
                error=str(e)
            )
            raise


if __name__=="__main__":
     path="tests/fixtures/company_culture.pptx"
     print(parse_office(path))









# from pathlib import Path
# import logfire
# from pptx import Presentation
# from unstructured.partition.auto import partition



# def _parse_pptx(file_path: str) -> str:
#     prs = Presentation(file_path)
#     slides_text = []

#     for i, slide in enumerate(prs.slides, 1):
#         content = [f"## Slide {i}"]

#         for shape in slide.shapes:
#             if shape.has_table:
#                 for row in shape.table.rows:
#                     content.append(" | ".join(
#                         cell.text.strip().replace("\n", " ")
#                         for cell in row.cells
#                     ))

#             elif shape.has_text_frame:
#                 text = shape.text.strip()

#                 if text and text != str(i):
#                     content.append(text)

#         if len(content) > 1:
#             slides_text.append("\n".join(content))

#     return "\n\n".join(slides_text)



# def parse_office(file_path: str) -> str:
#     """Parse .pptx with python-pptx and other Office files with Unstructured."""
#     with logfire.span("Office document parsing", file_name=file_path):
#         try:
#             if Path(file_path).suffix.lower() == ".pptx":
#                 full_text = _parse_pptx(file_path)
#             else:
#                 elements = partition(filename=file_path)
#                 full_text = "\n\n".join(str(el).strip() for el in elements if str(el).strip())

#             if not full_text.strip():
#                 logfire.warning(f"⚠️ Empty text for {file_path}")
#             else:
#                 logfire.info(f"✅ Parsed {len(full_text)} characters")

#             return full_text

#         except Exception as e:
#             logfire.error(f"❌ Office parsing failed: {e}")
#             raise