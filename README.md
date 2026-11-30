# Smart Campus — Intelligent Student Journey

Arabic-first student-support prototype for the Faculty of Computers and Information, Tanta University.

## Stack
- React + TypeScript + Vite frontend
- FastAPI backend
- Gemini LLM + Gemini embeddings
- Neon PostgreSQL + pgvector for version-filtered RAG

## Database setup

1. Create a Neon PostgreSQL project.
2. Open Neon SQL Editor and run the complete script in [backend/sql/schema.sql](backend/sql/schema.sql). This enables pgvector and creates the documents table and vector index.
3. Keep the Neon connection string private.

## Ingest regulations (GitHub Actions)

The repository includes a manual workflow at **Actions → Ingest faculty regulations → Run workflow**. It downloads the configured faculty PDFs, extracts text page-by-page, generates Gemini embeddings, and inserts chunks into Neon PostgreSQL.

Before running it, add these repository secrets in **Settings → Secrets and variables → Actions → New repository secret**:

- `GEMINI_API_KEY`: Google AI Studio API key.
- `DATABASE_URL`: Neon PostgreSQL connection string (use the connection string for the intended database/branch).

Then:
1. Confirm the `documents` table exists by running [backend/sql/schema.sql](backend/sql/schema.sql) in Neon SQL Editor.
2. Open the repository's **Actions** tab.
3. Select **Ingest faculty regulations**.
4. Click **Run workflow** and wait for the job to finish successfully.
5. In Neon SQL Editor, verify the indexed chunks:

```sql
SELECT regulation_version, COUNT(*) AS documents_count
FROM public.documents
GROUP BY regulation_version
ORDER BY regulation_version;
```

The workflow does not store credentials in the repository and is not triggered on every deployment. Do not add API keys or database connection strings to source files or commit `backend/.env`.

## Local setup (alternative)

Copy `backend/.env.example` to `backend/.env` and fill in `GEMINI_API_KEY` and `DATABASE_URL`. Then:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_regulations.py
```

## Run locally

Backend:
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Health check: `http://localhost:8000/health`

Frontend:
```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL=http://localhost:8000` in `frontend/.env` if needed.

## Vercel deployment

Set these environment variables for the backend service in Vercel:
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`
- `DATABASE_URL` (Neon connection string)
- `DB_SSLMODE=require`
- `CORS_ORIGINS` (include the deployed frontend origin)

Redeploy after changing environment variables. Ingestion is a separate one-time/manual task through GitHub Actions or the local script; it should not run on every Vercel request.

## Source and accuracy safeguards

- The configured source PDFs are hosted on the faculty website. Their effective regulation versions and extracted text must be checked against the official documents before relying on academic answers.
- Scanned pages may need OCR; text extraction quality must be reviewed.
- 2019 and 2023 chunks are stored and queried separately. The selected version is enforced in the PostgreSQL query.
- The LLM receives retrieved passages only and must mark unsupported answers as unverified.
- No matching passages means no academic answer is generated.
- Source title, source URL, and PDF page are returned with each answer.
- The prototype does not issue official university decisions or claim integration with university systems.
- Do not upload real student personal data or confidential records.
