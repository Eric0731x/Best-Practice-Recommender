from collections.abc import Iterator
import sqlite3
from contextlib import asynccontextmanager
from sqlite3 import Connection

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import connect, init_db, session
from app import repositories as repo
from app.schemas import (
    AIQueryRequest,
    AIQueryResponse,
    CaseUploadRequest,
    CaseUploadResponse,
    EventRequest,
    FeedbackRequest,
    IdeaParseRequest,
    IdeaParseResponse,
    RecommendRequest,
    RecommendedCase,
    StatusResponse,
)
from app.services import LocalIntentParser, MemoryService, RecommendationService, suggested_questions


@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect(get_settings().database_path) as connection:
        init_db(connection)
    yield


app = FastAPI(title="Best Practice Recommender API", version="0.1.0", lifespan=lifespan)


def get_intent_parser() -> LocalIntentParser:
    # Parsers are stateless; dependency construction keeps request state explicit.
    return LocalIntentParser()


def get_memory_service() -> MemoryService:
    return MemoryService()


def get_recommendation_service() -> RecommendationService:
    return RecommendationService()


def get_db() -> Iterator[Connection]:
    with session(get_settings().database_path) as connection:
        yield connection


@app.exception_handler(sqlite3.Error)
async def sqlite_error_handler(request: Request, exc: sqlite3.Error) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={"status": "error", "detail": "Database error"},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/idea/parse", response_model=IdeaParseResponse)
def parse_idea(
    payload: IdeaParseRequest,
    db: Connection = Depends(get_db),
    intent_parser: LocalIntentParser = Depends(get_intent_parser),
    memory_service: MemoryService = Depends(get_memory_service),
) -> IdeaParseResponse:
    intent = intent_parser.parse(payload.idea_text)
    memory = repo.get_memory(db, payload.user_id)
    repo.update_memory(db, payload.user_id, memory_service.merge_intent(memory, intent))
    repo.create_event(db, "idea_input", {"idea_text": payload.idea_text}, payload.user_id)
    return IdeaParseResponse(parsed_intent=intent, suggested_questions=suggested_questions(intent))


@app.post("/api/recommend", response_model=list[RecommendedCase])
def recommend(
    payload: RecommendRequest,
    db: Connection = Depends(get_db),
    recommendation_service: RecommendationService = Depends(get_recommendation_service),
) -> list[RecommendedCase]:
    repo.ensure_user(db, payload.user_id)
    memory = repo.get_memory(db, payload.user_id)
    cases = repo.list_cases(db)
    feedback_scores = repo.feedback_score_by_case(db, payload.user_id)
    results = recommendation_service.rank(
        cases=cases,
        parsed_intent=payload.parsed_intent,
        memory=memory,
        feedback_scores=feedback_scores,
        top_n=payload.top_n,
    )
    repo.create_event(db, "recommendation_requested", {"top_n": payload.top_n}, payload.user_id)
    return [RecommendedCase(**item) for item in results]


@app.post("/api/feedback", response_model=StatusResponse)
def feedback(
    payload: FeedbackRequest,
    db: Connection = Depends(get_db),
    memory_service: MemoryService = Depends(get_memory_service),
) -> StatusResponse:
    repo.create_feedback(db, payload.user_id, payload.case_id, payload.score, payload.remark)
    memory = repo.get_memory(db, payload.user_id)
    repo.update_memory(
        db,
        payload.user_id,
        memory_service.append_feedback(memory, payload.case_id, payload.score, payload.remark),
    )
    repo.create_event(
        db,
        "feedback_submitted",
        {"case_id": payload.case_id, "score": payload.score},
        payload.user_id,
    )
    return StatusResponse(status="ok")


@app.post("/api/case/upload", response_model=CaseUploadResponse)
def upload_case(payload: CaseUploadRequest, db: Connection = Depends(get_db)) -> CaseUploadResponse:
    case_id = repo.create_case(db, payload)
    repo.create_event(db, "case_uploaded", {"case_id": case_id}, payload.user_id)
    return CaseUploadResponse(case_id=case_id, status="uploaded")


@app.post("/api/ai/query", response_model=AIQueryResponse)
def ai_query(
    payload: AIQueryRequest,
    db: Connection = Depends(get_db),
    intent_parser: LocalIntentParser = Depends(get_intent_parser),
) -> AIQueryResponse:
    # External model calls plug in here. The local parser keeps tests deterministic.
    intent = intent_parser.parse(payload.input)
    repo.ensure_user(db, payload.user_id)
    repo.create_event(
        db,
        "ai_call",
        {"model": payload.model, "temperature": payload.temperature},
        payload.user_id,
    )
    summary = f"### Recommendation Direction\n\nPrioritize cases for `{payload.input}` with {', '.join(intent.skills or ['reusable skills'])}."
    return AIQueryResponse(parsed_intent=intent, summary_markdown=summary, skills=intent.skills)


@app.post("/api/events", response_model=StatusResponse)
def create_event(payload: EventRequest, db: Connection = Depends(get_db)) -> StatusResponse:
    repo.create_event(db, payload.event_type, payload.payload, payload.user_id)
    return StatusResponse(status="ok")
