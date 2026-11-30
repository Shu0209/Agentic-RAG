import logfire
from bs4 import BeautifulSoup



def convert_table_to_markdown(table) -> str:
    
    rows = []

    for tr in table.find_all("tr"):
        cells = tr.find_all(["th", "td"], recursive=False)

        if not cells:
            continue

        row = [
            cell.get_text(" ", strip=True).replace("|", r"\|")
            for cell in cells
        ]

        rows.append(row)

    if not rows:
        return ""
   
    column_count = max(len(row) for row in rows)

    rows = [
        row + [""] * (column_count - len(row))
        for row in rows
    ]   
    header = rows[0]
    markdown_table = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * column_count) + " |"
    ]
    for row in rows[1:]:
        markdown_table.append(
            "| " + " | ".join(row) + " |"
        )
    return "\n".join(markdown_table)

def parse_html(file_path: str) -> str:
    
    
    with logfire.span("📁 HTML parsing", file_name=file_path):
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as file:
                content = file.read()

            soup = BeautifulSoup(content, "html.parser")

            
            for tag in soup(["head", "script", "style", "meta", "noscript", "iframe", "svg", "nav"]):
                tag.decompose()



            for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
                level = int(heading.name[1])
                heading_text = heading.get_text(strip=True)

                heading.replace_with(f"\n{'#' * level} {heading_text}\n")


            for table in soup.find_all("table"):
                markdown_table = convert_table_to_markdown(table)

                table.replace_with(
                    f"\n{markdown_table}\n"
                )

            text = soup.get_text(separator="\n", strip=True)

            # Clear White space

            lines = [line.strip() for line in text.splitlines()]
            cleaned_text = "\n".join(line for line in lines if line)

            logfire.info("✅HTML Parsing Completed")

            return cleaned_text

        except Exception as e:
            logfire.error(f"❌ HTML parsing failed: {e}")
            raise

if __name__=="__main__":
    path="tests/fixtures/cloud_migration.html"
    print(parse_html(path))