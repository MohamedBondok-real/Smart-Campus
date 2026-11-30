# Smart Campus — Intelligent Student Journey

Arabic-first student-support prototype for the Faculty of Computers and Information, Tanta University.

## Stack
- React + TypeScript + Vite frontend
- FastAPI backend
- Gemini LLM + Gemini embeddings
- Supabase Postgres + pgvector for version-filtered RAG

## Local setup

### 1. Configure backend secrets
Copy `backend/.env.example` to `backend/.env` and fill in:
- `GEMINI_API_KEY`: create a key in [Google AI Studio](https://aistudio.google.com/apikey)
- `SUPABASE_URL`: your Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY`: backend-only service role key; never expose it in frontend code or commit it.

### 2. Create the vector database
Open Supabase SQL Editor and run the complete script in `backend/sql/schema.sql`.

### 3. Install and ingest official PDFs
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_regulations.py
```

The ingestion script downloads the two faculty-hosted PDF URLs configured in the script, extracts text page-by-page, embeds chunks, and stores page/source metadata. Inspect both PDFs and confirm their effective regulation versions before treating the data as authoritative. Scanned pages may need OCR; extraction quality must be reviewed.

### 4. Run the API
```bash
uvicorn app.main:app --reload --port 8000
```
Health check: `http://localhost:8000/health`

### 5. Run the frontend
```bash
cd frontend
npm install
npm run dev
```
Set `VITE_API_URL=http://localhost:8000` in `frontend/.env` if needed.

## Vercel deployment
Set these environment variables for the backend service in Vercel:
- `GEMINI_API_KEY`
- `GEMINI_MODEL` (default: `gemini-3.8-flash`)
- `GEMINI_EMBEDDING_MODEL` (default: `gemini-embedding-001`)
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`
- `CORS_ORIGINS` (include the deployed frontend origin)

Redeploy after changing environment variables. Run the ingestion script once from a trusted local machine after the Supabase schema is created; do not run ingestion on every Vercel request.

## Important safeguards
- 2019 and 2023 are stored and queried separately. The selected version is enforced in the database RPC.
- The LLM receives retrieved passages only and must return whether the evidence supports its answer.
- No matching passages means no academic answer is generated.
- Source title, source URL, and PDF page are returned with each answer.
- The prototype does not issue official university decisions or claim integration with university systems.
- Do not upload real student personal data or confidential records.
