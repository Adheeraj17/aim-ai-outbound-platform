"""Editable Knowledge Base Management & Live RAG Retrieval Endpoint."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from ai_engine.knowledge_base import retrieve_knowledge
from backend.auth import get_current_user, log_audit, require_roles, sanitize_text
from backend.schemas import KBItemCreate, KBItemUpdate
from database.models import KnowledgeBaseItem, User
from database.session import get_db

router = APIRouter(prefix="/api/knowledge-base", tags=["Knowledge Base"])


def _serialize_kb(item: KnowledgeBaseItem) -> dict:
    return {
        "id": item.id,
        "category": item.category,
        "title": item.title,
        "content": item.content,
        "language": item.language,
        "tags": item.tags or [],
        "metadata_json": item.metadata_json or {},
        "is_active": item.is_active,
        "verified_by_owner": item.verified_by_owner,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


@router.get("")
def list_kb_items(
    category: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(KnowledgeBaseItem)
    if category:
        q = q.filter(KnowledgeBaseItem.category == category)
    items = q.order_by(KnowledgeBaseItem.category.asc(), KnowledgeBaseItem.id.asc()).all()
    if search:
        s = search.lower().strip()
        items = [i for i in items if s in i.title.lower() or s in i.content.lower() or any(s in str(t).lower() for t in (i.tags or []))]
    return [_serialize_kb(i) for i in items]


@router.get("/retrieve")
def test_kb_retrieval(
    q: str = Query(min_length=1),
    top_k: int = Query(default=3, ge=1, le=10),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    matches = retrieve_knowledge(db, q, top_k=top_k)
    return {
        "query": q,
        "matches": [
            {"id": m.id, "category": m.category, "title": m.title, "content": m.content, "score": m.score}
            for m in matches
        ],
    }


@router.post("", status_code=201)
def create_kb_item(
    payload: KBItemCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    item = KnowledgeBaseItem(
        category=payload.category.strip().lower(),
        title=sanitize_text(payload.title, 200) or payload.title,
        content=payload.content.strip(),
        language=payload.language,
        tags=[t.strip().lower() for t in payload.tags if t.strip()],
        metadata_json=payload.metadata_json,
        is_active=payload.is_active,
        verified_by_owner=payload.verified_by_owner,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    log_audit(db, "kb_item_created", "knowledge_base", str(item.id), {"title": item.title}, user=current_user, request=request)
    return _serialize_kb(item)


@router.put("/{item_id}")
def update_kb_item(
    item_id: int,
    payload: KBItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    item = db.query(KnowledgeBaseItem).filter(KnowledgeBaseItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Knowledge base entry not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        if k == "tags" and v is not None:
            v = [t.strip().lower() for t in v if t.strip()]
        setattr(item, k, v)
    db.commit()
    db.refresh(item)
    log_audit(db, "kb_item_updated", "knowledge_base", str(item.id), {"title": item.title}, user=current_user, request=request)
    return _serialize_kb(item)


@router.delete("/{item_id}")
def delete_kb_item(
    item_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "manager")),
):
    item = db.query(KnowledgeBaseItem).filter(KnowledgeBaseItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Knowledge base entry not found.")
    db.delete(item)
    db.commit()
    log_audit(db, "kb_item_deleted", "knowledge_base", str(item_id), user=current_user, request=request)
    return {"deleted": True, "id": item_id}
