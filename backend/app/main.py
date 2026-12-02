import json
import logging
import os
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from uuid import UUID, uuid4
from psycopg.rows import dict_row

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from google import genai
    from google.genai import errors as genai_errors
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_errors = None
    genai_types = None

try:
    import firebase_admin
    from firebase_admin import auth as firebase_auth, credentials
except ImportError:
    firebase_admin = None
    firebase_auth = None
    credentials = None

RegulationVersion = Literal["2019", "2023", "official"]
EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
GENERATION_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FALLBACK_GENERATION_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
GEMINI_HTTP_TIMEOUT_MS = int(os.getenv("GEMINI_HTTP_TIMEOUT_MS", "12000"))
VECTOR_DIMENSIONS = 768
RETRIEVAL_COUNT = int(os.getenv("RAG_MATCH_COUNT", "5"))
SIMILARITY_THRESHOLD = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))

logger = logging.getLogger("smart_campus")

app = FastAPI(title="Smart Campus API", version="0.3.0")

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


class ChatTurn(BaseModel):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=4000)


class AskRequest(BaseModel):
    conversation_id: UUID | None = None
    question: str = Field(min_length=3, max_length=2000)
    regulation_version: RegulationVersion
    conversation_history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class Source(BaseModel):
    title: str
    page: int | None = None
    regulation_version: RegulationVersion
    url: str | None = None


class AskResponse(BaseModel):
    answer: str
    verified: bool
    sources: list[Source]


def get_database_url() -> str | None:
    return os.getenv("DATABASE_URL") or None


def get_db_connection():
    database_url = get_database_url()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(
        database_url,
        connect_timeout=8,
        sslmode=os.getenv("DB_SSLMODE", "require"),
        row_factory=dict_row,
    )


def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or genai is None:
        return None
    return genai.Client(
        api_key=api_key,
        http_options=genai_types.HttpOptions(
            timeout=GEMINI_HTTP_TIMEOUT_MS,
            retry_options=genai_types.HttpRetryOptions(attempts=1),
        ),
    )


def embed_text(client, text: str) -> list[float]:
    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text,
        config={"output_dimensionality": VECTOR_DIMENSIONS},
    )
    return result.embeddings[0].values


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(str(float(value)) for value in values) + "]"


def is_official_question(question: str) -> bool:
    """Route university policy and administrative questions through RAG."""
    text = question.lower()
    keywords = (
        "لائحة", "التقديم", "اوراق", "أوراق", "مستندات", "شؤون الطلاب",
        "تسجيل المواد", "حذف", "اضافة", "إضافة", "سحب", "اعتذار",
        "التحويل", "الانتقال", "النجاح", "الرسوب", "التخرج", "المصروفات",
        "المصاريف", "الرسوم", "الغياب", "الحضور", "الامتحان", "امتحان",
        "التنسيق", "القيد", "الفرقة", "المستوى", "ساعات معتمدة",
        "مواعيد", "قرار الكلية", "إدارة الكلية", "تقدير", "التقديرات", "gpa", "cgpa",
        "grade", "grades", "letter grade", "التقدير العام", "نقاط", "معدل تراكمي",
    )
    return any(term in text for term in keywords)


def retrieve_context(client, question: str, version: str) -> list[dict]:
    """Hybrid retrieval: semantic similarity plus PostgreSQL full-text matching."""
    embedding = vector_literal(embed_text(client, question))
    sql = """
        WITH query_data AS (
            SELECT %s::vector AS query_embedding,
                   websearch_to_tsquery('simple', regexp_replace(%s, '\\s+', ' OR ', 'g')) AS query_terms
        ),
        vector_hits AS (
            SELECT d.source_title, d.source_url, d.page, d.regulation_version,
                   d.content,
                   (1 - (d.embedding <=> q.query_embedding))::float AS similarity,
                   0.0::float AS lexical_score
            FROM public.documents d CROSS JOIN query_data q
            WHERE d.regulation_version IN (%s, 'official')
            ORDER BY d.embedding <=> q.query_embedding
            LIMIT 24
        ),
        lexical_hits AS (
            SELECT d.source_title, d.source_url, d.page, d.regulation_version,
                   d.content, 0.0::float AS similarity,
                   ts_rank(to_tsvector('simple', d.content), q.query_terms)::float AS lexical_score
            FROM public.documents d CROSS JOIN query_data q
            WHERE d.regulation_version IN (%s, 'official')
              AND numnode(q.query_terms) > 0
              AND to_tsvector('simple', d.content) @@ q.query_terms
            ORDER BY lexical_score DESC
            LIMIT 24
        ),
        combined AS (
            SELECT source_title, source_url, page, regulation_version, content,
                   MAX(similarity) AS similarity, MAX(lexical_score) AS lexical_score
            FROM (SELECT * FROM vector_hits UNION ALL SELECT * FROM lexical_hits) candidates
            GROUP BY source_title, source_url, page, regulation_version, content
        )
        SELECT source_title, source_url, page, regulation_version, content,
               similarity, lexical_score,
               (similarity * 0.75 + LEAST(lexical_score, 1.0) * 0.25)::float AS retrieval_score
        FROM combined
        WHERE similarity >= %s OR lexical_score > 0
        ORDER BY retrieval_score DESC LIMIT %s
    """
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, (embedding, question, version, version, SIMILARITY_THRESHOLD, max(1, min(RETRIEVAL_COUNT, 12))))
            return cursor.fetchall()


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="سجّل الدخول للمتابعة.")
    if firebase_admin is None:
        raise HTTPException(status_code=503, detail="Firebase Admin SDK غير مثبت على الخادم.")
    service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    try:
        if not firebase_admin._apps:
            credential = credentials.Certificate(json.loads(service_account_json)) if service_account_json else credentials.ApplicationDefault()
            firebase_admin.initialize_app(credential)
        decoded = firebase_auth.verify_id_token(authorization.split(" ", 1)[1])
        user = {"uid": decoded["uid"], "email": decoded.get("email") or "",
                "name": decoded.get("name") or "", "picture": decoded.get("picture") or ""}
        if not user["email"]:
            raise HTTPException(status_code=403, detail="حساب Google لا يحتوي على بريد إلكتروني.")
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO public.users (firebase_uid, email, display_name, photo_url)
                       VALUES (%s, %s, %s, %s)
                       ON CONFLICT (firebase_uid) DO UPDATE SET email = EXCLUDED.email,
                         display_name = EXCLUDED.display_name, photo_url = EXCLUDED.photo_url,
                         updated_at = now()""",
                    (user["uid"], user["email"], user["name"], user["picture"]),
                )
        return user
    except HTTPException:
        raise
    except Exception:
        logger.exception("Firebase token verification failed")
        raise HTTPException(status_code=401, detail="تعذر التحقق من تسجيل الدخول. سجّل الدخول مرة أخرى.")


class CreateConversationRequest(BaseModel):
    title: str = Field(default="محادثة جديدة", min_length=1, max_length=120)
    regulation_version: RegulationVersion = "2023"


@app.get("/api/conversations")
def list_conversations(user: dict = Depends(get_current_user)):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id, title, regulation_version, created_at, updated_at
                              FROM public.conversations WHERE firebase_uid = %s
                              ORDER BY updated_at DESC LIMIT 100""", (user["uid"],))
            return {"conversations": cursor.fetchall()}


@app.post("/api/conversations")
def create_conversation(payload: CreateConversationRequest, user: dict = Depends(get_current_user)):
    conversation_id = uuid4()
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""INSERT INTO public.conversations (id, firebase_uid, title, regulation_version)
                              VALUES (%s, %s, %s, %s)
                              RETURNING id, title, regulation_version, created_at, updated_at""",
                           (conversation_id, user["uid"], payload.title, payload.regulation_version))
            return cursor.fetchone()


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: UUID, user: dict = Depends(get_current_user)):
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id, title, regulation_version FROM public.conversations
                              WHERE id = %s AND firebase_uid = %s""", (conversation_id, user["uid"]))
            conversation = cursor.fetchone()
            if not conversation:
                raise HTTPException(status_code=404, detail="المحادثة غير موجودة.")
            cursor.execute("""SELECT role, content, created_at FROM public.conversation_messages
                              WHERE conversation_id = %s AND firebase_uid = %s ORDER BY id ASC""",
                           (conversation_id, user["uid"]))
            conversation["messages"] = cursor.fetchall()
            return conversation


class FeedbackRequest(BaseModel):
    rating: Literal["helpful", "not_helpful"]


@app.post("/api/assistant/feedback")
def submit_feedback(payload: FeedbackRequest):
    logger.info("Answer feedback received; rating=%s", payload.rating)
    return {"ok": True, "message": "شكرًا لتقييمك"}


@app.get("/health")
def health():
    database_configured = bool(get_database_url())
    database_connected = False
    if database_configured:
        try:
            with get_db_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    database_connected = cursor.fetchone() is not None
        except Exception:
            database_connected = False
    llm_configured = bool(os.getenv("GEMINI_API_KEY") and genai is not None)
    return {
        "status": "ok" if database_connected else "degraded",
        "service": "smart-campus-api",
        "llm_configured": llm_configured,
        "database_configured": database_configured,
        "database_connected": database_connected,
        "ready_for_rag": llm_configured and database_connected,
        "generation_model": GENERATION_MODEL,
        "embedding_model": EMBEDDING_MODEL,
    }


@app.post("/api/assistant/ask", response_model=AskResponse)
def ask_assistant(payload: AskRequest, user: dict = Depends(get_current_user)):
    conversation_id = payload.conversation_id
    if conversation_id is None:
        conversation_id = uuid4()
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""INSERT INTO public.conversations (id, firebase_uid, title, regulation_version)
                                  VALUES (%s, %s, %s, %s)""",
                               (conversation_id, user["uid"], payload.question[:80], payload.regulation_version))
    else:
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT id FROM public.conversations WHERE id = %s AND firebase_uid = %s",
                               (conversation_id, user["uid"]))
                if not cursor.fetchone():
                    raise HTTPException(status_code=404, detail="المحادثة غير موجودة.")
    with get_db_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""INSERT INTO public.conversation_messages (conversation_id, firebase_uid, role, content)
                              VALUES (%s, %s, 'user', %s)""", (conversation_id, user["uid"], payload.question))
            cursor.execute("""UPDATE public.conversations SET updated_at = now(),
                              title = CASE WHEN title = 'محادثة جديدة' THEN %s ELSE title END
                              WHERE id = %s AND firebase_uid = %s""",
                           (payload.question[:80], conversation_id, user["uid"]))
    client = get_gemini_client()
    if client is None:
        return AskResponse(
            answer="مفتاح Gemini غير مضبوط في إعدادات الخادم. أضف GEMINI_API_KEY ثم أعد تشغيل الخدمة.",
            verified=False,
            sources=[],
        )
    try:
        follow_up_markers = ("الفرق بينهم", "الفرق بينهما", "وضح أكتر", "اشرح أكتر", "طب", "طيب", "وكمان", "وده", "دي", "هم", "منهم")
        previous_user_questions = [turn.content for turn in payload.conversation_history[-10:] if turn.role == "user"]
        has_official_context = any(is_official_question(item) for item in previous_user_questions)
        is_contextual_follow_up = has_official_context and any(
            marker in payload.question.lower() for marker in follow_up_markers
        )
        official_question = is_official_question(payload.question) or is_contextual_follow_up
        retrieval_question = payload.question
        if official_question and previous_user_questions:
            retrieval_question = " ".join(previous_user_questions[-2:] + [payload.question])
        grade_terms = ("تقدير", "التقديرات", "gpa", "cgpa", "letter grade", "التقدير العام", "معدل تراكمي", "نقاط")
        is_grade_question = any(term in retrieval_question.lower() for term in grade_terms)
        if is_grade_question:
            retrieval_question += " GPA CGPA grade grades letter grades grade points grading scale cumulative grade point average تقدير المقرر التقدير العام نقاط المعدل التراكمي"
        passages = []
        if official_question:
            if not get_database_url():
                return AskResponse(
                    answer="قاعدة بيانات معلومات الكلية غير متاحة حاليًا. يمكنك طرح سؤال دراسي أو عام، أما الإجراءات الرسمية فتحقق منها لدى شؤون الطلاب.",
                    verified=False,
                    sources=[],
                )
            logger.info("Administrative question detected; running RAG; regulation_version=%s", payload.regulation_version)
            passages = retrieve_context(client, retrieval_question, payload.regulation_version)
            logger.info("RAG retrieval completed; passage_count=%s; top_scores=%s", len(passages), [round(item.get("retrieval_score", 0.0), 3) for item in passages[:5]])
        else:
            logger.info("General/educational question detected; skipping RAG for lower latency")
        evidence = "\n\n".join(
            f"[المصدر {i + 1}] {item['source_title']}، صفحة {item['page']}\n{item['content']}"
            for i, item in enumerate(passages)
        )
        history_text = "\n".join(f"{turn.role}: {turn.content}" for turn in payload.conversation_history[-10:])
        prompt = f"""
أنت مساعد ذكي متعدد الاستخدامات لطلاب كلية الحاسبات والمعلومات بجامعة طنطا.
أجب بالعربية الواضحة وبأسلوب ودود، وافهم السؤال باللهجة المصرية أو العربية الفصحى.

اللائحة المختارة للأسئلة التنظيمية: {payload.regulation_version}. تظهر أيضًا المصادر الرسمية العامة المصنفة official.
سياق المحادثة السابق:\n{history_text}\n\nسؤال الطالب الحالي: {payload.question}

مقاطع اللائحة المسترجعة (قد تكون غير مرتبطة بالسؤال):
{evidence}

قواعد التعامل مع الأسئلة:
1. تصنيف السؤال الحالي: {"إداري/جامعي يحتاج مصادر" if official_question else "عام/تعليمي لا يحتاج بحث قاعدة البيانات"}.
2. في السؤال الإداري/الجامعي: اعتمد حصريًا على المقاطع المسترجعة من اللائحة المختارة والمصادر الرسمية. إذا لم تدعم المقاطع الإجابة بوضوح، قل إن المعلومة غير متاحة ولا تخمّن. لا تفترض سنة الطالب أو نوعه أو حالته.
3. إذا كان السؤال عن التقديرات أو GPA أو CGPA أو درجات الحروف: ابحث داخل المقاطع عن جداول التقديرات، نقاط كل تقدير، حدود المعدل، وطريقة حساب المعدل التراكمي. استخرج الأرقام والحدود كما وردت حرفيًا في المقاطع فقط، واذكر رقم المادة والصفحة إذا كانا ظاهرين. لا تستنتج جدولًا من لائحة أخرى. إذا لم تظهر حدود الجدول في الأدلة، وضّح الجزء الناقص بدل إعطاء جدول من الذاكرة.
4. إذا كان السؤال متابعة قصيرة مثل "إيه الفرق بينهم؟"، اربطه بالسؤال الإداري السابق واستخدم أدلته المسترجعة، ولا تحوّله إلى سؤال عام.
5. في السؤال التعليمي أو التقني أو العام: أجب مباشرة من معرفتك العامة بإجابة مفيدة وواضحة، ولا تقل إن المعلومة غير متاحة لمجرد عدم وجود مقاطع من قاعدة البيانات.
6. لا تدّعِ أن الإجابة العامة قرار رسمي من الكلية.
7. لا تخلط بين لائحة 2019 ولائحة 2023، ولا تخترع مواد أو أرقام صفحات أو إجراءات.
8. ميّز بين معلومة مستندة إلى اللائحة ومعلومة عامة.
9. أعد JSON فقط بالشكل: {{"answer":"الإجابة","supported":true أو false}}.
اجعل supported=true فقط عندما تكون الإجابة الخاصة بالكلية مدعومة مباشرة بالمقاطع المسترجعة.
"""
        logger.info("Calling Gemini generation model=%s", GENERATION_MODEL)
        generation_config = genai_types.GenerateContentConfig(
            response_mime_type="application/json",
            max_output_tokens=700,
            thinking_config=genai_types.ThinkingConfig(thinking_level="low"),
        )
        try:
            logger.info("Gemini primary generation started; model=%s", GENERATION_MODEL)
            response = client.models.generate_content(
                model=GENERATION_MODEL,
                contents=prompt,
                config=generation_config,
            )
        except Exception as error:
            if FALLBACK_GENERATION_MODEL == GENERATION_MODEL:
                logger.exception("Primary Gemini model failed and fallback is configured to the same model: %s", GENERATION_MODEL)
                raise
            status_code = getattr(error, "code", None)
            logger.warning(
                "Primary Gemini model failed (status=%s); trying fallback model=%s",
                status_code,
                FALLBACK_GENERATION_MODEL,
                exc_info=True,
            )
            try:
                response = client.models.generate_content(
                    model=FALLBACK_GENERATION_MODEL,
                    contents=prompt,
                    config=generation_config,
                )
            except Exception:
                logger.exception("Gemini fallback generation failed; fallback_model=%s", FALLBACK_GENERATION_MODEL)
                raise
        result = json.loads(response.text or "{}")
        logger.info("Gemini response parsed successfully")
        supported = result.get("supported") is True and official_question
        sources_by_key = {}
        if supported and official_question:
            for item in passages:
                key = (item["source_title"], item["page"], item["regulation_version"], item.get("source_url"))
                sources_by_key[key] = Source(title=item["source_title"], page=item["page"], regulation_version=item["regulation_version"], url=item.get("source_url"))
        final_answer = str(result.get("answer") or "لم أتمكن من صياغة إجابة مناسبة.")
        with get_db_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""INSERT INTO public.conversation_messages (conversation_id, firebase_uid, role, content)
                                  VALUES (%s, %s, 'assistant', %s)""",
                               (conversation_id, user["uid"], final_answer))
                cursor.execute("UPDATE public.conversations SET updated_at = now() WHERE id = %s AND firebase_uid = %s",
                               (conversation_id, user["uid"]))
        return AskResponse(answer=final_answer, verified=supported, sources=list(sources_by_key.values()))
    except (psycopg.Error, ValueError, KeyError, TypeError):
        logger.exception("Database, retrieval, or response parsing failed")
        return AskResponse(
            answer="حصلت مشكلة أثناء البحث في قاعدة البيانات أو معالجة الإجابة. راجع إعدادات PostgreSQL وحاول مرة أخرى.",
            verified=False,
            sources=[],
        )
    except Exception:
        logger.exception("Unexpected Gemini/RAG service failure")
        return AskResponse(
            answer="تعذر الاتصال بخدمة الذكاء الاصطناعي حاليًا. راجع سجلات الخادم وحاول مرة أخرى.",
            verified=False,
            sources=[],
        )
