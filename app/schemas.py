from typing import Annotated, Any

from pydantic import BaseModel, Field, HttpUrl


# Keep identifiers compact and URL-safe so they can be used in logs, paths,
# and future cache keys without extra escaping rules.
UserId = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.:-]+$")]
OptionalUserId = Annotated[
    str | None,
    Field(default=None, min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_.:-]+$"),
]


class UserCreate(BaseModel):
    user_id: UserId
    name: str = Field(default="Anonymous", min_length=1, max_length=100)
    role: str = Field(default="personal_user", min_length=1, max_length=50)
    preferences: dict[str, Any] = Field(default_factory=dict)


class IdeaParseRequest(BaseModel):
    user_id: UserId
    idea_text: str = Field(min_length=1, max_length=5000)


class ParsedIntent(BaseModel):
    raw_idea: str
    target_scene: str | None = None
    features: list[str] = Field(default_factory=list)
    styles: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    content_sources: list[str] = Field(default_factory=list)


class IdeaParseResponse(BaseModel):
    parsed_intent: ParsedIntent
    suggested_questions: list[str]


class CaseUploadRequest(BaseModel):
    user_id: UserId
    title: str = Field(min_length=1, max_length=200)
    url: HttpUrl
    source: str = Field(default="user_upload", min_length=1, max_length=100)
    skills: list[str] = Field(default_factory=list, max_length=50)
    summary: str = Field(min_length=1, max_length=20000)
    media: list[str] = Field(default_factory=list, max_length=20)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CaseUploadResponse(BaseModel):
    case_id: str
    status: str


class RecommendRequest(BaseModel):
    user_id: UserId
    parsed_intent: dict[str, Any]
    top_n: int = Field(default=10, ge=1, le=50)


class RecommendedCase(BaseModel):
    case_id: str
    title: str
    url: str
    summary: str
    media: list[str]
    skills: list[str]
    match_score: int
    score_breakdown: dict[str, int]


class FeedbackRequest(BaseModel):
    user_id: UserId
    case_id: str = Field(min_length=1, max_length=100)
    score: int = Field(ge=0, le=100)
    remark: str | None = Field(default=None, max_length=2000)


class StatusResponse(BaseModel):
    status: str


class AIQueryRequest(BaseModel):
    user_id: UserId
    input: str = Field(min_length=1, max_length=5000)
    model: str = Field(default="local-intent-parser", min_length=1, max_length=100)
    api_key: str | None = Field(default=None, max_length=500)
    api_url: str | None = Field(default=None, max_length=500)
    temperature: float = Field(default=0.7, ge=0, le=2)


class AIQueryResponse(BaseModel):
    parsed_intent: ParsedIntent
    summary_markdown: str
    skills: list[str]


class EventRequest(BaseModel):
    user_id: OptionalUserId = None
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
