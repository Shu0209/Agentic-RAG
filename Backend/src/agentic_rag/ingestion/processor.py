import os
import sys
import uuid
import json
import re
import logfire

from pathlib import Path
from typing import Optional

from qdrant_client import QdrantClient
from qdrant_client.http import models

from src.agentic_rag.config import settings
from src.agentic_rag.services.retrieval.embeddings import get_embedding_dim, embed_texts

# from src.agentic_rag.ingestion.loaders.html_loader import parse_html
# from src.agentic_rag.ingestion.loaders.office_loader import parse_office
# from src.agentic_rag.ingestion.loaders.pdf_loader import parse_pdf
# from src.agentic_rag.ingestion.loaders.text_loader import parse_text


from src.agentic_rag.ingestion.loaders import parse_text,parse_html,parse_office,parse_pdf

from src.agentic_rag.ingestion.chunking.splitter import chunk_text

logfire.configure(service_name="Data-Ingestion-service")

PROCESSED_DATA_DIR = "processed_data"
UPSERT_BATCH_SIZE = 128

# Namespace for deterministic Qdrant point IDs
POINT_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "app.ingestion.processor")

qdrant_client = QdrantClient(
    url=settings.qdrant_url,
    api_key=settings.qdrant_api_key,
)


def clean_text(text: str) -> str:
    """
    Remove invalid unicode characters like lone surrogates.
    These often appear when PDF parsers misinterpret math fonts or UTF-16 bytes.
    """
    # \ud800 to \udfff is the surrogate range
    return re.sub(r'[\ud800-\udfff]', '', text)


def save_processed_locally(data: dict, source_type: str, filename: str) -> str:
    folder = os.path.join(PROCESSED_DATA_DIR, source_type)
    os.makedirs(folder, exist_ok=True)
    
    # Make filename safe for the OS
    safe_filename = "".join(c for c in filename if c.isalnum() or c in (' ', '.', '_')).rstrip()
    dest = os.path.join(folder, f"{safe_filename}.json")
    
    # Added errors="replace" as a safety net for any other invalid UTF-8 characters
    with open(dest, "w", encoding="utf-8", errors="replace") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        
    return dest


def process_file(file_path: str, filename: str, source_type: str):
    """Parse -> chunk -> save locally -> embed -> index in Qdrant."""
    with logfire.span("Processing File", file=filename, source=source_type):
        try:
            # Robust extension parsing (fixes the ". " bug)
            ext = Path(filename).suffix.lower().lstrip(".")
            
            if ext == "pdf":
                full_text = parse_pdf(file_path)
            elif ext in ("html", "htm"):
                full_text = parse_html(file_path)
            elif ext in ("txt", "md"):
                full_text = parse_text(file_path)
            elif ext in ("docx", "pptx"):
                full_text = parse_office(file_path)
            else:
                logfire.warning(f"Skipping unsupported file type: {filename}")
                return

            if not full_text or not full_text.strip():
                logfire.warning(f"No text extracted from {filename} - skipping")
                return

            # 🛡️ Clean invalid unicode characters (like surrogates from PDF math fonts)
            full_text = clean_text(full_text)

            # Chunking
            chunks = chunk_text(full_text)
            if not chunks:
                return

            # Save process metadata locally
            processed_data = {
                "filename": filename,
                "source_type": source_type,
                "chunks": chunks
            }
            
            local_path = save_processed_locally(processed_data, source_type, filename)
            logfire.info(f"Saved process data -> {local_path}")

            with logfire.span("Vectorizing and Indexing"):
                embeddings = embed_texts(chunks)
                
                points = [
                    models.PointStruct(
                        # Deterministic IDs prevent duplicates on re-run
                        id=str(uuid.uuid5(POINT_NAMESPACE, f"{file_path}:{i}")), 
                        vector=vector,
                        payload={
                            "text": chunk,
                            "source": filename,
                            "source_type": source_type,
                            "chunk_index": i,
                        },
                    )
                    for i, (chunk, vector) in enumerate(zip(chunks, embeddings))
                ]
                
                # Batch upserts to prevent timeouts on large documents (like your 564-page PDF)
                for start in range(0, len(points), UPSERT_BATCH_SIZE):
                    qdrant_client.upsert(
                        collection_name=settings.qdrant_collection,
                        points=points[start:start + UPSERT_BATCH_SIZE],
                    )
                    
                logfire.info(f"Indexed {len(points)} points to Qdrant from {filename}.")
                
        except Exception as e:
            logfire.error(f"Failed to process {filename}: {e}")


def process_directory(dir_path: str, source_type: str):
    """Process every file in a directory"""
    with logfire.span("Scanning Directory", path=dir_path, source=source_type):
        files = [
            f for f in os.listdir(dir_path) 
            if os.path.isfile(os.path.join(dir_path, f)) and not f.startswith(".")
        ]
        logfire.info(f"Found {len(files)} files in {dir_path}.")
        
        for filename in files:
            process_file(os.path.join(dir_path, filename), filename, source_type)


def ensure_qdrant_collection(wipe: bool = False) -> None:
    """Create or wipe the Qdrant collection based on CLI flags."""
    collection_name = settings.qdrant_collection
    
    if wipe and qdrant_client.collection_exists(collection_name):
        qdrant_client.delete_collection(collection_name)
        logfire.info(f"Deleted existing collection '{collection_name}'.")
        
    if not qdrant_client.collection_exists(collection_name):
        dim = get_embedding_dim()
        qdrant_client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=dim,
                distance=models.Distance.COSINE,
            ),
        )
        logfire.info(f"Created collection '{collection_name}' ({dim}-dim, Cosine).")


def run_universal_ingestion(base_dir: str, explicit_source_type: str = None, wipe: bool = False):
    with logfire.span("Universal Ingestion Started", base_directory=base_dir):
        ensure_qdrant_collection(wipe=wipe)
        
        subdirs = [
            d for d in os.listdir(base_dir)
            if os.path.isdir(os.path.join(base_dir, d)) and not d.startswith(".")
        ]
        
        if not subdirs:
            if explicit_source_type:
                source_type = explicit_source_type
            else:
                base_name = os.path.basename(os.path.normpath(base_dir)).lower()
                source_type = (
                    "true" if "true" in base_name
                    else "noisy" if "noisy" in base_name
                    else "general"
                )
            logfire.info(f"No sub-folder found - processing '{base_dir}' as '{source_type}'.")
            process_directory(base_dir, source_type)
        else:
            for subdir in subdirs:
                source_type = (
                    "true" if "true" in subdir.lower()
                    else "noisy" if "noisy" in subdir.lower()
                    else subdir
                )
                process_directory(os.path.join(base_dir, subdir), source_type)




def ingest_uploaded_file(file_path: str, filename: str, source_type: str = "admin_upload") -> dict:
    """
    Unified wrapper for backend (FastAPI) and CLI single-file uploads.
    Ensures the Qdrant collection exists before processing to prevent crashes
    on fresh databases, and returns a structured result.
    """
    client = qdrant_client()
    try:
        # 1. Ensure Collection Exists
        if not client.collection_exists(settings.qdrant_collection):
            dim = get_embedding_dim()
            client.create_collection(
                collection_name=settings.qdrant_collection,
                vectors_config=models.VectorParams(
                    size=dim,
                    distance=models.Distance.COSINE,
                ),
            )
            # Add payload index for instant Admin Panel deletions
            client.create_payload_index(
                collection_name=settings.qdrant_collection,
                field_name="source",
                field_schema=models.PayloadSchemaType.KEYWORD,
            )
            logfire.info(f"Created collection '{settings.qdrant_collection}' ({dim}-dim, Cosine) + payload index.")
            
        # 2. Process the file
        process_file(file_path, filename, source_type)
        return {"status": "success", "message": f"'{filename}' ingested successfully."}
        
    except Exception as e:
        logfire.error(f"Ingestion failed for {filename}: {e}")
        return {"status": "error", "message": str(e)}






if __name__ == "__main__":
    # Fixed CLI argument parsing
    wipe_requested = "--wipe" in sys.argv
    clean_args = [a for a in sys.argv if a != "--wipe"]
    
    target_dir = clean_args[1] if len(clean_args) > 1 else "DATA"
    explicit_type = clean_args[2] if len(clean_args) > 2 else None
    
    if not os.path.exists(target_dir):
        print(f"Error: path '{target_dir}' does not exist.")
        sys.exit(1)
        
    run_universal_ingestion(target_dir, explicit_source_type=explicit_type, wipe=wipe_requested)
    logfire.info("Ingestion job complete")