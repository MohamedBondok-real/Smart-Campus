"""Download and index the faculty regulation PDFs into PostgreSQL + pgvector.

Run from backend/: python scripts/ingest_regulations.py
Review source PDFs and confirm their effective regulation versions before indexing.
"""
import hashlib
import os
from html.parser import HTMLParser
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
    {
        "version": "official",
        "title": "الموقع الرسمي لكلية الحاسبات والمعلومات – متطلبات التقديم للطلاب الجدد",
        "url": "https://ci.tanta.edu.eg/stu-coord.aspx",
        "kind": "html",
    },
]
DIMENSIONS = 768
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 180
BATCH_SIZE = 16


def split_text(text: str):
    """Create page-local chunks while preserving line and table structure."""
    import re
    normalized_lines = []
    for raw_line in text.replace("\r", "\n").splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if line:
            normalized_lines.append(line)
        elif normalized_lines and normalized_lines[-1] != "":
            normalized_lines.append("")
    while normalized_lines and normalized_lines[-1] == "":
        normalized_lines.pop()
    if not normalized_lines:
        return []

    chunks = []
    current_lines = []
    current_length = 0
    for line in normalized_lines:
        line_length = len(line) + 1
        if current_lines and current_length + line_length > CHUNK_SIZE:
            chunk = "\n".join(current_lines).strip()
            if chunk:
                chunks.append(chunk)
            # Keep a short overlap, but never flatten line boundaries.
            overlap_lines = []
            overlap_length = 0
            for previous in reversed(current_lines):
                if overlap_length + len(previous) + 1 > CHUNK_OVERLAP:
                    break
                overlap_lines.insert(0, previous)
                overlap_length += len(previous) + 1
            current_lines = overlap_lines
            current_length = overlap_length
        current_lines.append(line)
        current_length += line_length
    final_chunk = "\n".join(current_lines).strip()
    if final_chunk:
        chunks.append(final_chunk)
    return chunks

class VisibleTextParser(HTMLParser):
    """Extract visible text from an official faculty HTML page."""
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1
        elif tag in ("p", "br", "li", "tr", "h1", "h2", "h3"):
            self.parts.append("\\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.hidden:
            self.hidden -= 1
        elif tag in ("p", "li", "tr", "h1", "h2", "h3"):
            self.parts.append("\\n")

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.parts.append(data.strip())


def vector_literal(values):
    return "[" + ",".join(str(float(value)) for value in values) + "]"


def embed_with_retry(client, model, contents):
    """Retry Gemini embedding quota responses after the free-tier window resets."""
    for attempt in range(6):
        try:
            return client.models.embed_content(
                model=model,
                contents=contents,
                config={"output_dimensionality": DIMENSIONS},
            )
        except Exception as exc:
            message = str(exc).lower()
            is_rate_limit = "429" in message or "resource_exhausted" in message or "quota" in message
            if not is_rate_limit or attempt == 5:
                raise
            wait_seconds = min(45 * (attempt + 1), 180)
            print(f"  Gemini embedding quota/rate limit reached; waiting {wait_seconds}s before retry ({attempt + 1}/5)...", flush=True)
            time.sleep(wait_seconds)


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
            cursor.execute("ALTER TABLE public.documents DROP CONSTRAINT IF EXISTS documents_regulation_version_check")
            cursor.execute("ALTER TABLE public.documents ADD CONSTRAINT documents_regulation_version_check CHECK (regulation_version IN ('2019', '2023', 'official'))")
            cursor.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'")
            if cursor.fetchone() is None:
                raise SystemExit("pgvector is not enabled. Run backend/sql/schema.sql in Neon SQL Editor first.")

        for source in SOURCES:
            print(f"Downloading/indexing {source['version']} source...")
            response = requests.get(source["url"], timeout=60)
            response.raise_for_status()
            records = []
            if source.get("kind") == "html":
                parser = VisibleTextParser()
                parser.feed(response.text)
                page_chunks = [(1, index, chunk) for index, chunk in enumerate(split_text(" ".join(parser.parts)))]
            else:
                if not response.content.startswith(b"%PDF"):
                    raise RuntimeError(f"URL did not return a PDF: {source['url']}")
                pdf_path = temp_dir / f"regulation-{source['version']}.pdf"
                pdf_path.write_bytes(response.content)
                pdf = fitz.open(pdf_path)
                page_chunks = []
                for page_index, page in enumerate(pdf):
                    page_chunks.extend((page_index + 1, index, chunk) for index, chunk in enumerate(split_text(page.get_text("text", sort=True))))
                pdf.close()

            for page_number, chunk_index, chunk in page_chunks:
                stable_id = hashlib.sha256(
                    f"{source['version']}|{source['url']}|{page_number}|{chunk_index}|{chunk}".encode("utf-8")
                ).hexdigest()
                records.append({
                    "id": stable_id,
                    "regulation_version": source["version"],
                    "source_title": source["title"],
                    "source_url": source["url"],
                    "page": page_number,
                    "content": chunk,
                })
            if not records:
                print(f"WARNING: no selectable text found in {source['version']} PDF. OCR/review is required.")
                continue

            print(f"Embedding {len(records)} chunks for {source['version']}...")
            for offset in range(0, len(records), BATCH_SIZE):
                batch = records[offset:offset + BATCH_SIZE]
                embedded = embed_with_retry(
                    client,
                    os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                    [item["content"] for item in batch],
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
                # A batch contains 16 inputs; keep below the Gemini free-tier
                # per-minute embedding request quota (100 inputs/minute).
                if offset + BATCH_SIZE < len(records):
                    time.sleep(10)
            print(f"Finished {source['version']}: {len(records)} chunks.")

    print("Ingestion complete. Review PDF extraction quality and test sample questions before relying on answers.")


if __name__ == "__main__":
    main()
