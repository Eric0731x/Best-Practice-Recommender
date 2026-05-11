from typing import Any

from app.schemas import ParsedIntent


STYLE_KEYWORDS = {
    "minimal": ["minimal", "minimalism", "极简"],
    "tech": ["tech", "cyber", "futuristic", "科技", "赛博"],
    "editorial": ["editorial", "magazine", "文艺"],
}

SKILL_KEYWORDS = {
    "React": ["react"],
    "Three.js": ["three", "3d", "webgl"],
    "Figma": ["figma"],
    "TypeScript": ["typescript", "ts"],
    "TailwindCSS": ["tailwind"],
}

FEATURE_KEYWORDS = {
    "3d_motion": ["3d", "three", "webgl", "motion", "动效"],
    "interactive_showcase": ["interactive", "interaction", "交互"],
    "product_showcase": ["product", "showcase", "产品展示", "展示"],
    "indie_site": ["landing", "website", "独立站", "官网"],
}

SCORE_WEIGHTS = {
    "semantic_match": 0.40,
    "skill_match": 0.25,
    "memory_match": 0.20,
    "feedback_score": 0.15,
}


class LocalIntentParser:
    """Small deterministic parser used before a real LLM adapter is configured."""

    def parse(self, idea_text: str) -> ParsedIntent:
        normalized = idea_text.lower()
        styles = _match_keywords(normalized, STYLE_KEYWORDS)
        skills = _match_keywords(normalized, SKILL_KEYWORDS)
        features = _match_keywords(normalized, FEATURE_KEYWORDS)
        target_scene = "indie_site" if "indie_site" in features else "web_showcase"

        if "国内" in idea_text or "china" in normalized:
            sources = ["Zhihu", "Xiaohongshu", "Bilibili", "CSDN"]
        elif "国外" in idea_text or "global" in normalized:
            sources = ["GitHub", "Behance", "Dribbble"]
        else:
            sources = ["GitHub", "Behance", "Dribbble", "Zhihu"]

        return ParsedIntent(
            raw_idea=idea_text,
            target_scene=target_scene,
            features=features,
            styles=styles,
            skills=skills,
            content_sources=sources,
        )


def suggested_questions(intent: ParsedIntent) -> list[str]:
    questions: list[str] = []
    if not intent.features:
        questions.append("Which outcome matters most: product showcase, interaction, or implementation reference?")
    if not intent.styles:
        questions.append("Which visual style should be prioritized: minimal, tech, or editorial?")
    if not intent.skills:
        questions.append("Which stack should be prioritized, such as React, Three.js, or Figma?")
    return questions or ["Should reusable code or source design files be prioritized?"]


class MemoryService:
    """Local Memory0-compatible behavior for session, profile and feedback loops."""

    def merge_intent(self, memory: dict[str, Any], intent: ParsedIntent) -> dict[str, Any]:
        short_term = memory.get("short_term_session", {})
        short_term["last_intent"] = intent.model_dump()

        preference = memory.get("preference_memory", {})
        preference["skills"] = sorted(set(preference.get("skills", []) + intent.skills))
        preference["styles"] = sorted(set(preference.get("styles", []) + intent.styles))

        memory["short_term_session"] = short_term
        memory["preference_memory"] = preference
        return memory

    def append_feedback(
        self,
        memory: dict[str, Any],
        case_id: str,
        score: int,
        remark: str | None,
    ) -> dict[str, Any]:
        feedback_memory = memory.get("feedback_memory", [])
        feedback_memory.append({"case_id": case_id, "score": score, "remark": remark})
        memory["feedback_memory"] = feedback_memory[-100:]
        return memory


class RecommendationService:
    """Scores cases with semantic, skill, memory and feedback signals."""

    def rank(
        self,
        cases: list[dict[str, Any]],
        parsed_intent: dict[str, Any],
        memory: dict[str, Any],
        feedback_scores: dict[str, int],
        top_n: int,
    ) -> list[dict[str, Any]]:
        ranked = []
        for case in cases:
            breakdown = self.score_case(case, parsed_intent, memory, feedback_scores)
            match_score = round(
                sum(breakdown[key] * weight for key, weight in SCORE_WEIGHTS.items())
            )
            ranked.append(
                {
                    "case_id": case["case_id"],
                    "title": case["title"],
                    "url": case["url"],
                    "summary": case["summary"],
                    "media": case["media"],
                    "skills": case["skills"],
                    "match_score": match_score,
                    "score_breakdown": breakdown,
                }
            )
        return sorted(ranked, key=lambda item: item["match_score"], reverse=True)[:top_n]

    def score_case(
        self,
        case: dict[str, Any],
        parsed_intent: dict[str, Any],
        memory: dict[str, Any],
        feedback_scores: dict[str, int],
    ) -> dict[str, int]:
        intent_terms = _terms_from_intent(parsed_intent)
        case_terms = _terms_from_case(case)
        semantic = _overlap_score(intent_terms, case_terms)
        skill = _overlap_score(
            set(parsed_intent.get("skills", [])),
            set(case.get("skills", [])),
        )
        preference = memory.get("preference_memory", {})
        memory_terms = set(preference.get("skills", [])) | set(preference.get("styles", []))
        memory_match = _overlap_score(memory_terms, case_terms | set(case.get("skills", [])))
        feedback = feedback_scores.get(case["case_id"], 50)
        return {
            "semantic_match": semantic,
            "skill_match": skill,
            "memory_match": memory_match,
            "feedback_score": feedback,
        }


def _match_keywords(text: str, mapping: dict[str, list[str]]) -> list[str]:
    return [label for label, keywords in mapping.items() if any(keyword in text for keyword in keywords)]


def _terms_from_intent(parsed_intent: dict[str, Any]) -> set[str]:
    terms = {str(parsed_intent.get("target_scene", ""))}
    for key in ("features", "styles", "skills", "content_sources"):
        terms.update(str(value) for value in parsed_intent.get(key, []))
    return {term for term in terms if term}


def _terms_from_case(case: dict[str, Any]) -> set[str]:
    metadata = case.get("metadata", {})
    terms = set(case.get("skills", []))
    terms.update(str(value) for value in metadata.values() if not isinstance(value, list))
    for value in metadata.values():
        if isinstance(value, list):
            terms.update(str(item) for item in value)
    terms.update(str(case.get("source", "")).split())
    return {term for term in terms if term}


def _overlap_score(left: set[str], right: set[str]) -> int:
    if not left:
        return 50
    overlap = left & right
    return min(100, round(len(overlap) / len(left) * 100))
