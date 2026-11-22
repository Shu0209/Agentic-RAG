import logfire
from bs4 import BeautifulSoup


def parse_html(file_path: str) -> str:
    """
    Parse HTML files and remove non-content tags.
    """
    
    with logfire.span("📁 HTML parsing", file_name=file_path):
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
                content = file.read()

            soup = BeautifulSoup(content, "html.parser")

            # Remove non-content elements
            for tag in soup(["script", "style", "meta", "noscript"]):
                tag.decompose()

            text = soup.get_text(separator="\n", strip=True)

            lines = [line.strip() for line in text.splitlines()]
            cleaned_text = "\n".join(line for line in lines if line)

            return cleaned_text

        except Exception as e:
            logfire.error(f"❌ HTML parsing failed: {e}")
            raise