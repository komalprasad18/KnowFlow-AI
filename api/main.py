import os
import re
import json
import hmac
import time
import logging
import sqlite3

from pathlib import Path
from threading import Lock
from functools import lru_cache
from contextlib import asynccontextmanager, closing

from dotenv import load_dotenv

from fastapi import (
    FastAPI,
    HTTPException,
    Depends,
    Response
)

from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware

from pydantic import (
    BaseModel,
    Field,
    ConfigDict
)

from database.db_manager import DatabaseManager

from intelligence.rag_pipeline import RAGPipeline

from intelligence.answer_generator import (
    AnswerGenerationError
)

from intelligence.query_router import (
    route_query,
    DIRECT_RESPONSES
)

from intelligence.resilience import (
    TemporaryFailure,
    excerpts
)


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

load_dotenv(ROOT_DIR / ".env")

logger = logging.getLogger(__name__)

ROLE_KEYS = json.loads(
    os.getenv("KNOWFLOW_API_KEYS", "{}")
)

pipeline_lock = Lock()


# =========================================================
# SINGLETON RAG PIPELINE
# =========================================================

@lru_cache(maxsize=1)
def get_pipeline():

    return RAGPipeline()


# =========================================================
# APPLICATION LIFECYCLE
# =========================================================

@asynccontextmanager
async def lifespan(app):

    try:

        yield

    finally:

        if get_pipeline.cache_info().currsize:

            get_pipeline().close()

            get_pipeline.cache_clear()


# =========================================================
# FASTAPI APPLICATION
# =========================================================

app = FastAPI(

    title="KnowFlow AI",

    description=(
        "Secure, Temporal and Conflict-Aware "
        "Enterprise Knowledge Assistant"
    ),

    version="2.1.0",

    lifespan=lifespan
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

app.add_middleware(

    CORSMiddleware,

    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],

    allow_credentials=False,

    allow_methods=[
        "GET",
        "POST",
        "OPTIONS"
    ],

    allow_headers=[
        "Content-Type",
        "X-API-Key"
    ]
)


# =========================================================
# API AUTHENTICATION
# =========================================================

api_key_header = APIKeyHeader(

    name="X-API-Key",

    auto_error=False
)


def get_user_role(
    api_key: str | None = Depends(api_key_header)
):

    if not ROLE_KEYS:

        raise HTTPException(

            status_code=503,

            detail="API authentication is not configured."
        )

    if not api_key:

        raise HTTPException(

            status_code=401,

            detail="Authentication required."
        )

    for role, expected_key in ROLE_KEYS.items():

        if not isinstance(expected_key, str):

            continue

        if not expected_key:

            continue

        if hmac.compare_digest(

            api_key.encode(),

            expected_key.encode()
        ):

            return role

    raise HTTPException(

        status_code=401,

        detail="Invalid credentials."
    )


# =========================================================
# REQUEST SCHEMA
# =========================================================

class QueryRequest(BaseModel):

    model_config = ConfigDict(

        extra="forbid"
    )

    question: str = Field(

        min_length=1,

        max_length=2000
    )

    top_k: int = Field(

        default=5,

        ge=1,

        le=10
    )


# =========================================================
# SAFE CITATION FILTERING
# =========================================================

def cited_sources(answer, sources):

    citation_ids = set(

        re.findall(

            r"\[(S\d+)\]",

            str(answer)
        )
    )

    if not citation_ids:

        return []

    selected = []

    allowed_fields = [

        "chunk_id",

        "record_id",

        "policy_id",

        "version",

        "section_title",

        "section_number",

        "page_number",

        "text",

        "source_file",

        "valid_from",

        "valid_to"
    ]

    for index, source in enumerate(

        sources,

        start=1
    ):

        if not isinstance(source, dict):

            continue

        label = f"S{index}"

        if label not in citation_ids:

            continue

        safe_source = {

            key: source[key]

            for key in allowed_fields

            if key in source
        }

        safe_source["citation_id"] = label

        selected.append(safe_source)

    return selected


# =========================================================
# ROOT ENDPOINT
# =========================================================

@app.get("/")
def root():

    return {

        "application": "KnowFlow AI",

        "version": "2.1.0",

        "status": "running",

        "description": "Enterprise Knowledge Assistant"
    }


# =========================================================
# HEALTH ENDPOINT
# =========================================================

@app.get("/health")
def health():

    return {

        "status": "healthy",

        "pipeline_initialized": bool(

            get_pipeline.cache_info().currsize
        )
    }


# =========================================================
# DOCUMENT LIBRARY ENDPOINT
# =========================================================

@app.get("/documents")
def documents(

    response: Response,

    user_role: str = Depends(get_user_role)
):

    """
    Return only document sections accessible
    to the authenticated user role.
    """

    # Prevent caching of authorized document content.

    response.headers["Cache-Control"] = (
        "private, no-store"
    )

    try:

        with closing(
            DatabaseManager().connect()
        ) as db:

            rows = db.execute(

                """
                SELECT

                    v.source_file,
                    v.policy_id,
                    v.record_id,
                    v.version,
                    v.category,
                    v.valid_from,
                    v.valid_to,

                    c.chunk_id,
                    c.page_number,
                    c.section_number,
                    c.section_title,
                    c.text

                FROM chunk_permissions AS p

                JOIN policy_chunks AS c
                    ON c.chunk_id = p.chunk_id

                JOIN policy_versions AS v
                    ON v.record_id = c.record_id

                WHERE p.role = ?

                ORDER BY
                    v.source_file,
                    c.page_number,
                    c.section_number
                """,

                (user_role,)

            ).fetchall()

    except sqlite3.Error as exc:

        logger.error(

            "Document library failure: %s",

            type(exc).__name__
        )

        raise HTTPException(

            status_code=503,

            detail="Document library unavailable."

        ) from None

    return [

        dict(row)

        for row in rows
    ]


# =========================================================
# QUESTION ANSWERING ENDPOINT
# =========================================================

@app.post("/ask")
def ask_question(

    request: QueryRequest,

    user_role: str = Depends(get_user_role)
):

    start = time.perf_counter()

    question = request.question.strip()

    if not question:

        raise HTTPException(

            status_code=422,

            detail="Question cannot be empty."
        )


    # =====================================================
    # SECURITY AND CONVERSATIONAL ROUTING
    # =====================================================

    route = route_query(question)

    if route in DIRECT_RESPONSES:

        return {

            "question": question,

            "answer": DIRECT_RESPONSES[route],

            "answer_method": "direct",

            "sources": [],

            "resolution_status": route,

            "retrieval_time": 0.0,

            "generation_time": 0.0,

            "total_time": round(

                (time.perf_counter() - start) * 1000,

                2
            )
        }


    # =====================================================
    # REQUEST LOCK
    # =====================================================

    if not pipeline_lock.acquire(timeout=3):

        raise HTTPException(

            status_code=503,

            detail=(
                "The assistant is busy. "
                "Please try again shortly."
            )
        )

    try:

        pipeline = get_pipeline()


        # =================================================
        # MAIN RAG PIPELINE
        # =================================================

        result = pipeline.ask(

            question=question,

            configuration="C",

            user_role=user_role,

            top_k=request.top_k
        )


    # =====================================================
    # TEMPORARY GEMINI FAILURE AND EVIDENCE FALLBACK
    # =====================================================

    except TemporaryFailure as exc:

        logger.warning(

            "Gemini temporarily unavailable. "
            "Checking authorized policy evidence."
        )

        fallback = excerpts(

            question,

            exc.chunks,

            user_role
        )

        if fallback is None:

            raise HTTPException(

                status_code=exc.status,

                detail=(
                    "Answer generation is temporarily "
                    "unavailable. Please try again shortly."
                )

            ) from None

        fallback["sources"] = cited_sources(

            fallback["answer"],

            fallback["sources"]
        )

        fallback["question"] = question

        fallback["total_time"] = round(

            (time.perf_counter() - start) * 1000,

            4
        )

        return fallback


    # =====================================================
    # ANSWER GENERATION ERRORS
    # =====================================================

    except AnswerGenerationError as exc:

        raise HTTPException(

            status_code=exc.status_code,

            detail=str(exc)

        ) from None


    # =====================================================
    # OTHER PIPELINE ERRORS
    # =====================================================

    except Exception as exc:

        logger.error(

            "Pipeline failure: %s",

            type(exc).__name__
        )

        raise HTTPException(

            status_code=500,

            detail="Unable to process the question."

        ) from None

    finally:

        pipeline_lock.release()


    # =====================================================
    # FINAL RESPONSE
    # =====================================================

    return {

        "question": question,

        "answer": result["answer"],

        "answer_method": result["answer_method"],

        "sources": cited_sources(

            result["answer"],

            result.get("sources") or []
        ),

        "resolution_status": result["resolution_status"],

        "retrieval_time": result["retrieval_time"],

        "generation_time": result["generation_time"],

        "total_time": round(

            (time.perf_counter() - start) * 1000,

            4
        )
    }

# =========================================================
# PROTECTED EVALUATION DASHBOARD
# =========================================================

from api.review import router as review_router

app.include_router(review_router)
