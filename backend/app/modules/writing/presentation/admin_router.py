import base64
import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import httpx
from bson.binary import Binary
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, UploadFile, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.dependencies import get_db, require_persisted_platform_admin

router = APIRouter(
    prefix="/admin",
    tags=["Admin Writing"],
    dependencies=[Depends(require_persisted_platform_admin)],
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Platform administrator role required"},
    },
)


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out["_id"])
        out["_id"] = str(out["_id"])
    out.pop("imageData", None)
    out.pop("binaryData", None)
    return out


async def _openrouter_json(messages: list[dict[str, Any]]) -> dict[str, Any]:
    api_key = (settings.OPENROUTER_API_KEY_V2 or "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API key is not configured.",
        )
    payload = {
        "model": settings.OPENROUTER_MODEL,
        "max_tokens": settings.OPENROUTER_MAX_TOKENS,
        "response_format": {"type": "json_object"},
        "messages": messages,
    }
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "HTTP-Referer": settings.OPENROUTER_SITE_URL,
                "X-Title": settings.OPENROUTER_APP_NAME,
            },
            json=payload,
        )
    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI upstream error ({resp.status_code}).",
        )
    return json.loads(resp.json()["choices"][0]["message"]["content"])


# ---------------- Writing Task 1 Admin ---------------- #


@router.get("/writing-task1")
async def get_admin_writing_task1_overview(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    items_count = await db["writing_task1_items"].count_documents({})
    visuals_count = await db["writing_task1_visuals"].count_documents({})
    return {"counts": {"items": items_count, "visuals": visuals_count}}


@router.get("/writing-task1/items")
async def list_admin_writing_task1_items(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["writing_task1_items"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "count": len(items)}


@router.post("/writing-task1/items")
async def save_admin_writing_task1_item(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    item_id = str(body.get("_id") or body.get("id") or body.get("itemId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["writing_task1_items"].update_one(
        {"_id": item_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["writing_task1_items"].find_one({"_id": item_id})
    return {"item": _serialize_doc(saved or {"_id": item_id})}


@router.get("/writing-task1/visuals")
async def list_admin_writing_task1_visuals(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["writing_task1_visuals"].find(
        {}, {"imageData": 0, "binaryData": 0}
    ).sort([("createdAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "visuals": items, "count": len(items)}


@router.post("/writing-task1/visuals", status_code=status.HTTP_201_CREATED)
async def upload_admin_writing_task1_visual(
    image: UploadFile = File(...),
    imageId: str | None = Form(None),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image file is empty.")
    target_id = (imageId or "").strip() or str(uuid4())
    now = datetime.now(UTC)
    doc = {
        "_id": target_id,
        "originalFileName": image.filename or f"{target_id}.png",
        "mimeType": image.content_type or "image/png",
        "sizeBytes": len(raw_bytes),
        "imageData": Binary(raw_bytes),
        "updatedAt": now,
    }
    await db["writing_task1_visuals"].update_one(
        {"_id": target_id},
        {"$set": doc, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["writing_task1_visuals"].find_one(
        {"_id": target_id}, {"imageData": 0, "binaryData": 0}
    )
    return {"visual": _serialize_doc(saved or {"_id": target_id})}


@router.delete("/writing-task1/visuals/{image_id}")
async def delete_admin_writing_task1_visual(
    image_id: str,
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await db["writing_task1_visuals"].delete_one({"_id": image_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Writing Task 1 visual '{image_id}' not found.",
        )
    return {"message": "Visual deleted.", "imageId": image_id}


@router.post("/writing-task1/extract-question-topic")
async def extract_admin_writing_task1_question_topic(
    image: UploadFile = File(...),
) -> dict[str, Any]:
    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image file is empty.")
    mime = image.content_type or "image/png"
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    extracted = await _openrouter_json(
        [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Extract IELTS Writing Task 1 prompt as JSON with keys: topic, questionText, visualType.",
                    },
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        ]
    )
    return {"extracted": extracted}


# ---------------- Writing Task 2 Admin ---------------- #


@router.get("/writing-task2")
async def get_admin_writing_task2_overview(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    items_count = await db["writing_task2_items"].count_documents({})
    return {"counts": {"items": items_count}}


@router.get("/writing-task2/items")
async def list_admin_writing_task2_items(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["writing_task2_items"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "count": len(items)}


@router.get("/writing-task2/items/{item_id}")
async def get_admin_writing_task2_item(
    item_id: str,
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    doc = await db["writing_task2_items"].find_one({"_id": item_id})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Writing Task 2 item '{item_id}' not found.",
        )
    return {"item": _serialize_doc(doc)}


@router.post("/writing-task2/items")
async def save_admin_writing_task2_item(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    item_id = str(body.get("_id") or body.get("id") or body.get("itemId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["writing_task2_items"].update_one(
        {"_id": item_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["writing_task2_items"].find_one({"_id": item_id})
    return {"item": _serialize_doc(saved or {"_id": item_id})}


@router.delete("/writing-task2/items/{item_id}")
async def delete_admin_writing_task2_item(
    item_id: str,
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await db["writing_task2_items"].delete_one({"_id": item_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Writing Task 2 item '{item_id}' not found.",
        )
    return {"message": "Writing Task 2 item deleted.", "itemId": item_id}


@router.post("/writing-task2/extract-image")
async def extract_admin_writing_task2_image(image: UploadFile = File(...)) -> dict[str, Any]:
    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image file is empty.")
    mime = image.content_type or "image/png"
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    extracted = await _openrouter_json(
        [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Extract IELTS Writing Task 2 prompt as JSON with keys: topic, questionText, essayType.",
                    },
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        ]
    )
    return {"extracted": extracted}


@router.post("/writing-task2/extract-text")
async def extract_admin_writing_task2_text(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    raw_text = str(body.get("text") or "").strip()
    if not raw_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Text is required.")
    extracted = await _openrouter_json(
        [
            {
                "role": "user",
                "content": (
                    "Normalize this IELTS Writing Task 2 prompt as JSON with keys: "
                    f"topic, questionText, essayType.\n\n{raw_text}"
                ),
            }
        ]
    )
    return {"extracted": extracted}
