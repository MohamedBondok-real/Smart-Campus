# Smart Campus — Intelligent Student Journey

A student-support platform for the Faculty of Computers and Information, Tanta University.

## Current scope
- React + TypeScript student interface.
- FastAPI backend with version-aware student context.
- Regulation-aware knowledge retrieval API boundary.
- Student plan tracking API.
- Clear distinction between verified source-backed answers and unverified information.

## Important safeguards
- Supports both 2019 and 2023 regulations as separate knowledge collections.
- Never silently mixes regulation versions. If the applicable version is unknown, the app asks the student to select it.
- Answers must include source references before being presented as verified.
- This prototype does not issue official university decisions or claim integration with university systems.
- Do not upload real student personal data or confidential records.

## Repository layout
```
frontend/   React + TypeScript + Vite
backend/    FastAPI application
docs/       architecture and source-ingestion notes
```

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL=http://localhost:8000` in `frontend/.env` if needed.

## Regulation documents
Place legally shareable official PDFs in the appropriate version-specific source folder before ingestion. Do not treat a document as authoritative until its origin, version, and effective date have been checked.
