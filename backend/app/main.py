from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(title="Smart Campus API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RegulationVersion = Literal["2019", "2023"]

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    regulation_version: RegulationVersion

class Source(BaseModel):
    title: str
    page: int | None = None
    regulation_version: RegulationVersion

class AskResponse(BaseModel):
    answer: str
    verified: bool
    sources: list[Source]

@app.get("/health")
def health():
    return {"status": "ok", "service": "smart-campus-api"}

@app.post("/api/assistant/ask", response_model=AskResponse)
def ask_assistant(payload: AskRequest):
    # Retrieval and generation are intentionally not faked.
    # Connect the verified, version-filtered document pipeline here.
    return AskResponse(
        answer=(
            f"Your question was received for the {payload.regulation_version} regulation. "
            "The verified document collection has not been connected yet, so this prototype "
            "cannot safely provide an academic-rule answer. Please consult the official "
            "faculty source until the relevant document is indexed and cited."
        ),
        verified=False,
        sources=[],
    )
