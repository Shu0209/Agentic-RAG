import logfire


def chunk_text(text: str, chunk_size: int = 1500) -> list[str]:
    """
    Split text into chunks by paragraph.

    If a paragraph is longer than chunk_size, it is hard-split as a fallback.
    For better semantic chunking, consider sentence-based splitting.
    """
    with logfire.span("Text Chunking", text_length=len(text)):
        if not text.strip():
            return []

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

        chunks = []
        current_chunk = ""

        for paragraph in paragraphs:
            pieces = [paragraph]

            # Fallback for very long paragraphs
            if len(paragraph) > chunk_size:
                pieces = [
                    paragraph[i:i + chunk_size]
                    for i in range(0, len(paragraph), chunk_size)
                ]

            for piece in pieces:
                candidate = (
                    f"{current_chunk}\n\n{piece}".strip()
                    if current_chunk
                    else piece
                )

                if len(candidate) <= chunk_size:
                    current_chunk = candidate
                else:
                    if current_chunk.strip():
                        chunks.append(current_chunk.strip())
                    current_chunk = piece

        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        valid_chunks = [chunk for chunk in chunks if chunk.strip()]

        logfire.info(f"✅ Generated {len(valid_chunks)} chunks")
        return valid_chunks