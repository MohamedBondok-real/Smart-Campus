"""Download and index the two official faculty regulation PDFs into Supabase.

Run from backend/: python scripts/ingest_regulations.py
Review each source PDF and its applicable regulation version before indexing.
"""
import hashlib
import os
import sys
import time
from pathlib import Path

import fitz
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


def main():
    api_key = os.getenv("GEMINI_API_KEY")
    supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not api_key or not supabase_url or not supabase_key:
        raise SystemExit("Set GEMINI_API_KEY, SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in backend/.env first.")

    client = genai.Client(api_key=api_key)
    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }
    temp_dir = Path(".regulation_cache")
    temp_dir.mkdir(exist_ok=True)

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

        # Remove only the previous indexed copy of this exact source/version.
        delete_response = requests.delete(
            f"{supabase_url}/rest/v1/documents",
            headers=headers,
            params={"regulation_version": f"eq.{source['version']}", "source_url": f"eq.{source['url']}"},
            timeout=30,
        )
        delete_response.raise_for_status()

        print(f"Embedding {len(records)} chunks for {source['version']}...")
        for offset in range(0, len(records), BATCH_SIZE):
            batch = records[offset:offset + BATCH_SIZE]
            embedded = client.models.embed_content(
                model=os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                contents=[item["content"] for item in batch],
                config={"output_dimensionality": DIMENSIONS},
            )
            for item, vector in zip(batch, embedded.embeddings):
                item["embedding"] = vector.values
            upsert = requests.post(
                f"{supabase_url}/rest/v1/documents?on_conflict=id",
                headers=headers,
                json=batch,
                timeout=60,
            )
            upsert.raise_for_status()
            print(f"  Indexed {min(offset + len(batch), len(records))}/{len(records)}")
            time.sleep(0.2)
        print(f"Finished {source['version']}: {len(records)} chunks.")

    print("Ingestion complete. Review PDF extraction quality and test sample questions before relying on answers.")


if __name__ == "__main__":
    main()
