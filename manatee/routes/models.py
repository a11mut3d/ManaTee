from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings
from ..provider import get_provider

router = APIRouter()

_FAKE_IDS = ["gpt-5-codex", "gpt-4.1", "gpt-4o", "gpt-4o-mini", "o4-mini"]


@router.get("/v1/models")
async def list_models() -> dict:
    s = get_settings()
    p = get_provider()

    ids: list[str] = [p.model]
    if p.is_local:
        ids.append(s.default_model)
    ids += _FAKE_IDS

    seen: set[str] = set()
    data = []
    for mid in ids:
        if mid in seen:
            continue
        seen.add(mid)
        data.append({"id": mid, "object": "model", "created": 0, "owned_by": "manatee"})
    return {"object": "list", "data": data}
