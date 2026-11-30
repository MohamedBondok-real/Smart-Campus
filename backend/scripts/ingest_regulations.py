"""Download and index the faculty regulation PDFs into PostgreSQL + pgvector.

Run from backend/: python scripts/ingest_regulations.py
Review source PDFs and confirm their effective regulation versions before indexing.
"""
import hashlib
import os
import time
from pathlib import Path

import fitz
import psycopg
import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

SOURCES = [
    {
        "version": "2019",
        "title": "اللائحة الداخلية – إصدار 2019 (ملف الكلية tu-bylaw.pdf)",
        "url": "https://ci.tanta.edu.eg/files/tu-bylaw.pdf",
    },
    {
        "version": "2023",
        "title": "اللائحة الداخلية – إصدار 2023 (ملف الكلية bylaw-2024.pdf)",
        "url": "https://ci.tanta.edu.eg/files/bylaw-2024.pdf",
    },
]
DIMENSIONS = 768
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 180
BATCH_SIZE = 16


def split_text(text: str):
    text = " ".join(text.split())
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + CHUNK_SIZE // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def vector_literal(values):
    return "[" + ",".join(str(float(value)) for value in values) + "]"


def main():
    api_key = os.getenv("GEMINI_API_KEY")
    database_url = os.getenv("DATABASE_URL")
    if not api_key or not database_url:
        raise SystemExit("Set GEMINI_API_KEY and DATABASE_URL in backend/.env first.")

    client = genai.Client(api_key=api_key)
    temp_dir = Path(".regulation_cache")
    temp_dir.mkdir(exist_ok=True)

    with psycopg.connect(
        database_url,
        connect_timeout=10,
        sslmode=os.getenv("DB_SSLMODE", "require"),
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            if cursor.fetchone() is None:
                raise SystemExit("pgvector is not enabled. Run backend/sql/schema.sql in Neon SQL Editor first.")

        for source in SOURCES:
            print(f"Downloading {source['version']} regulation...")
            response = requests.get(source["url"], timeout=60)
            response.raise_for_status()
            if not response.content.startswith(b"%PDF"):
                raise RuntimeError(f"URL did not return a PDF: {source['url']}")
            pdf_path = temp_dir / f"regulation-{source['version']}.pdf"
            pdf_path.write_bytes(response.content)

            pdf = fitz.open(pdf_path)
            records = []
            for page_index, page in enumerate(pdf):
                page_text = page.get_text("text")
                for chunk_index, chunk in enumerate(split_text(page_text)):
                    stable_id = hashlib.sha256(
                        f"{source['version']}|{source['url']}|{page_index + 1}|{chunk_index}|{chunk}".encode("utf-8")
                    ).hexdigest()
                    records.append({
                        "id": stable_id,
                        "regulation_version": source["version"],
                        "source_title": source["title"],
                        "source_url": source["url"],
                        "page": page_index + 1,
                        "content": chunk,
                    })
            pdf.close()
            if not records:
                print(f"WARNING: no selectable text found in {source['version']} PDF. OCR/review is required.")
                continue

            print(f"Embedding {len(records)} chunks for {source['version']}...")
            for offset in range(0, len(records), BATCH_SIZE):
                batch = records[offset:offset + BATCH_SIZE]
                embedded = client.models.embed_content(
                    model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                    contents=[item["content"] for item in batch],
                    config={"output_dimensionality": DIMENSIONS},
                )
                with connection.cursor() as cursor:
                    # Replace only chunks from this exact source/version.
                    if offset == 0:
                        cursor.execute(
                            "DELETE FROM public.documents WHERE regulation_version = %s AND source_url = %s",
                            (source["version"], source["url"]),
                        )
                    for item, vector in zip(batch, embedded.embeddings):
                        cursor.execute(
                            """
                            INSERT INTO public.documents
                                (id, regulation_version, source_title, source_url, page, content, embedding)
                            VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                            ON CONFLICT (id) DO UPDATE SET
                                source_title = EXCLUDED.source_title,
                                source_url = EXCLUDED.source_url,
                                page = EXCLUDED.page,
                                content = EXCLUDED.content,
                                embedding = EXCLUDED.embedding
                            """,
                            (
                                item["id"],
                                item["regulation_version"],
                                item["source_title"],
                                item["source_url"],
                                item["page"],
                                item["content"],
                                vector_literal(vector.values),
                            ),
                        )
                connection.commit()
                print(f"  Indexed {min(offset + len(batch), len(records))}/{len(records)}")
                time.sleep(0.2)
            print(f"Finished {source['version']}: {len(records)} chunks.")

    print("Ingestion complete. Review PDF extraction quality and test sample questions before relying on answers.")


if __name__ == "__main__":
    main()
