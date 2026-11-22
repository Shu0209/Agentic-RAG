import logfire
from unstructured.partition.auto import partition


def parse_office(file_path: str) -> str:
    """
    Parse Office documents using Unstructured.
    """
    with logfire.span("Office document parsing", file_name=file_path):
        try:
            elements = partition(filename=file_path)
            full_text = "\n".join(str(element) for element in elements)

            if not full_text.strip():
                logfire.warning(
                    f"⚠️ Unstructured returned empty text for {file_path}"
                )
            else:
                logfire.info(
                    f"✅ Successfully parsed {len(full_text)} characters"
                )

            return full_text

        except Exception as e:
            logfire.error(f"❌ Office parsing failed: {e}")
            raise