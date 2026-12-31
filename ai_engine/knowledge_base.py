"""Grounded Knowledge Base retrieval for AIM COMPUTERS.

Ensures Alex only answers using verified owner-maintained KB items.
"""
import re
from dataclasses import dataclass
from typing import List
from sqlalchemy.orm import Session

from database.models import KnowledgeBaseItem


TOKEN_RE = re.compile(r"[a-zA-Z0-9\+\#]+|[\u0C00-\u0C7F]+")

STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "in", "on", "at", "for", "to",
    "of", "and", "or", "with", "what", "where", "how", "can", "you", "your",
    "me", "my", "about", "please", "tell", "give", "do", "does", "have", "has",
}

SYNONYM_MAP = {
    "fees": ["fee", "fees", "cost", "price", "charges", "ఫీజు"],
    "address": ["address", "location", "where", "tanuku", "bhashyam", "ఎక్కడ", "అడ్రస్"],
    "contact": ["phone", "contact", "number", "website", "url"],
    "ms": ["office", "word", "excel", "powerpoint"],
    "software": ["billing", "inventory", "website", "mobile", "automation", "business", "custom"],
    "python": ["python", "programming"],
    "java": ["java", "oop", "core"],
    "c++": ["c++", "cpp", "oop"],
}


@dataclass
class KBMatch:
    id: int
    category: str
    title: str
    content: str
    score: float


def _tokenize(text: str) -> set[str]:
    tokens = {t.lower() for t in TOKEN_RE.findall(text or "") if len(t) > 1 or t.lower() == "c"}
    expanded = set(tokens - STOPWORDS)
    for key, syns in SYNONYM_MAP.items():
        if any(s in expanded for s in syns):
            expanded.add(key)
    return expanded


def retrieve_knowledge(db: Session, query: str, top_k: int = 3) -> List[KBMatch]:
    """Retrieve the most relevant active Knowledge Base entries for a query."""
    items = (
        db.query(KnowledgeBaseItem)
        .filter(KnowledgeBaseItem.is_active.is_(True))
        .all()
    )
    if not items:
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    scored: List[KBMatch] = []
    q_lower = query.lower()

    for item in items:
        title_tokens = _tokenize(item.title)
        tag_tokens = set()
        for t in (item.tags or []):
            tag_tokens.update(_tokenize(str(t)))
        content_tokens = _tokenize(item.content)

        title_overlap = len(query_tokens & title_tokens)
        tag_overlap = len(query_tokens & tag_tokens)
        content_overlap = len(query_tokens & content_tokens)

        score = (title_overlap * 3.5) + (tag_overlap * 2.5) + (content_overlap * 1.0)
        if item.title.lower() in q_lower:
            score += 5.0
        for tag in (item.tags or []):
            t_str = str(tag).lower().strip()
            if not t_str:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(t_str)}(?![a-z0-9])", q_lower):
                score += 3.0 if len(t_str) >= 3 else 1.5

        if score > 0:
            scored.append(
                KBMatch(
                    id=item.id,
                    category=item.category,
                    title=item.title,
                    content=item.content,
                    score=round(score, 2),
                )
            )

    scored.sort(key=lambda m: m.score, reverse=True)
    return scored[:top_k]


def format_kb_context(matches: List[KBMatch]) -> str:
    if not matches:
        return "NO MATCHING KNOWLEDGE BASE ENTRY FOUND. Do NOT invent an answer; offer a team callback."
    lines = ["VERIFIED AIM COMPUTERS KNOWLEDGE BASE FACTS (use ONLY these facts):"]
    for m in matches:
        lines.append(f"- [{m.category.upper()}] {m.title}: {m.content}")
    return "\n".join(lines)
