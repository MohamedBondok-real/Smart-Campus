import json
import os
from typing import Literal

import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from google import genai
except ImportError:
    genai = None

RegulationVersion = Literal["2019", "2023"]
EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
GENERATION_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
VECTOR_DIMENSIONS = 768
RETRIEVAL_COUNT = int(os.getenv("RAG_MATCH_COUNT", "7"))
SIMILARITY_THRESHOLD = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))

app = FastAPI(title="Smart Campus API", version="0.2.0")

origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    regulation_version: RegulationVersion

class Source(BaseModel):
    title: str
    page: int | None = None
    regulation_version: RegulationVersion
    url: str | None = None

class AskResponse(BaseModel):
    answer: str
    verified: bool
    sources: list[Source]

def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None:
        return None
    return genai.Client(api_key=api_key)

def supabase_config():
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        return None
    return url, key

def embed_text(client, text: str) -> list[float]:
    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config={"output_dimensionality": VECTOR_DIMENSIONS},
    )
    return result.embeddings[0].values

def retrieve_context(client, question: str, version: str) -> list[dict]:
    config = supabase_config()
    if not config:
        return []
    url, key = config
    embedding = embed_text(client, question)
    response = requests.post(
        f"{url}/rest/v1/rpc/match_documents",
        headers={
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        json={
            "query_embedding": embedding,
            "filter_regulation_version": version,
            "match_threshold": SIMILARITY_THRESHOLD,
            "match_count": RETRIEVAL_COUNT,
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()

@app.get("/health")
def health():
    configured = bool(get_gemini_client() and supabase_config())
    return {
        "status": "ok",
        "service": "smart-campus-api",
        "llm_configured": bool(os.getenv("GEMINI_API_KEY")),
        "knowledge_base_configured": bool(supabase_config()),
        "ready_for_rag": configured,
    }

@app.post("/api/assistant/ask", response_model=AskResponse)
def ask_assistant(payload: AskRequest):
    client = get_gemini_client()
    if client is None:
        return AskResponse(
            answer="مفتاح Gemini غير مضبوط في إعدادات الخادم بعد. أضف GEMINI_API_KEY ثم أعد تشغيل الخدمة.",
            verified=False,
            sources=[],
        )
    if not supabase_config():
        return AskResponse(
            answer="تم ربط نموذج الذكاء الاصطناعي، لكن قاعدة المعرفة لم تُضبط بعد. يلزم إعداد Supabase وفهرسة ملفات اللائحة قبل تقديم إجابات أكاديمية موثقة.",
            verified=False,
            sources=[],
        )

    try:
        passages = retrieve_context(client, payload.question, payload.regulation_version)
        if not passages:
            return AskResponse(
                answer=f"لم أعثر على نص مناسب في مستندات لائحة {payload.regulation_version} المفهرسة. لا أستطيع تأكيد الإجابة؛ راجع شؤون الطلاب أو المصدر الرسمي للكلية.",
                verified=False,
                sources=[],
            )

        evidence = "\n\n".join(
            f"[المصدر {i + 1}] {item['source_title']}، صفحة {item['page']}\n{item['content']}"
            for i, item in enumerate(passages)
        )
        prompt = f"""
أنت المساعد الأكاديمي لمشروع Smart Campus بكلية الحاسبات والمعلومات، جامعة طنطا.
أجب بالعربية الواضحة وباختصار مفيد.

اللائحة المختارة حصريًا: {payload.regulation_version}
سؤال الطالب: {payload.question}

النصوص المسترجعة من المستندات الرسمية:
{evidence}

قواعد إلزامية:
1. استخدم النصوص أعلاه فقط. لا تستخدم معلوماتك العامة ولا تستنتج قاعدة غير مكتوبة.
2. لا تخلط بين اللوائح أو الإصدارات.
3. إذا كانت النصوص لا تجيب السؤال بوضوح، أعد supported=false وقل إن المعلومة غير متاحة في المستندات المفهرسة.
4. إذا وجدت تعارضًا أو نقصًا، وضّحه ولا تحسمه من عندك.
5. لا تخترع أرقام صفحات أو أسماء مستندات أو إجراءات.
6. أعد JSON فقط بالشكل: {{"answer":"الإجابة","supported":true أو false}}.
اجعل supported=true فقط إذا كانت الإجابة مدعومة مباشرة بالنصوص المسترجعة.
"""
        response = client.models.generate_content(
            model=GENERATION_MODEL,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        result = json.loads(response.text or "{}")
        supported = result.get("supported") is True
        sources_by_key = {}
        for item in passages:
            key = (item["source_title"], item["page"], item["regulation_version"], item.get("source_url"))
            sources_by_key[key] = Source(
                title=item["source_title"],
                page=item["page"],
                regulation_version=item["regulation_version"],
                url=item.get("source_url"),
            )
        return AskResponse(
            answer=str(result.get("answer") or "لم أتمكن من صياغة إجابة موثوقة من المصادر المتاحة."),
            verified=supported,
            sources=list(sources_by_key.values()),
        )
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return AskResponse(
            answer="حصلت مشكلة أثناء البحث في المصادر أو معالجة الإجابة. جرّب مرة أخرى لاحقًا.",
            verified=False,
            sources=[],
        )
    except Exception:
        return AskResponse(
            answer="تعذر الاتصال بخدمة الذكاء الاصطناعي حاليًا. حاول مرة أخرى بعد قليل.",
            verified=False,
            sources=[],
        )
