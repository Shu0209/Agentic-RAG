# import logfire


# def chunk_text(text: str, chunk_size: int = 1500,chunk_overlap:int=200) -> list[str]:
#     """
#     Split text into chunks by paragraph.

#     If a paragraph is longer than chunk_size, it is hard-split as a fallback.
#     For better semantic chunking, consider sentence-based splitting.
#     """
#     with logfire.span("Text Chunking", text_length=len(text)):
#         if not text.strip():
#             return []

#         paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

#         chunks = []
#         current_chunk = ""

#         for paragraph in paragraphs:
#             pieces = [paragraph]

#             # Fallback for very long paragraphs
#             if len(paragraph) > chunk_size:
#                 pieces = [
#                     paragraph[i:i + chunk_size]
#                     for i in range(0, len(paragraph), chunk_size)
#                 ]

#             for piece in pieces:
#                 candidate = (
#                     f"{current_chunk}\n\n{piece}".strip()
#                     if current_chunk
#                     else piece
#                 )

#                 if len(candidate) <= chunk_size:
#                     current_chunk = candidate
#                 else:
#                     if current_chunk.strip():
#                         chunks.append(current_chunk.strip())
#                     current_chunk = piece

#         if current_chunk.strip():
#             chunks.append(current_chunk.strip())

#         valid_chunks = [chunk for chunk in chunks if chunk.strip()]

#         logfire.info(f"✅ Generated {len(valid_chunks)} chunks")
#         return valid_chunks






import logfire
from langchain_text_splitters import RecursiveCharacterTextSplitter


def chunk_text(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 100
) -> list[str]:
    """
    Split text into semantically coherent chunks.
    """

    with logfire.span(
        "Text Chunking",
        text_length=len(text)
    ):
        if not text.strip():
            return []

        if chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero")

        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError(
                "chunk_overlap must be smaller than chunk_size"
            )

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=[
                "\n\n",
                "\n",
                ". ",
                "? ",
                "! ",
                " ",
                ""
            ],
            keep_separator=True,
            length_function=len,
            is_separator_regex=False
        )

        #chunks = text_splitter.split_text(text)

        chunks = [c.strip() for c in text_splitter.split_text(text) if c.strip()]

        logfire.info(
            "Text chunking completed",
            total_chunks=len(chunks),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        return chunks


if __name__=="__main__":
 from agentic_rag.ingestion.loaders import parse_html, parse_text, parse_pdf, parse_office
 path="tests/fixtures/cloud_migration.html"
 loader=parse_html(path)

 print(chunk_text(loader))