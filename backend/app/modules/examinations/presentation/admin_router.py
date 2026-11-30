import base64
import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import httpx
from bson.binary import Binary
from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.dependencies import get_db, require_persisted_platform_admin
from app.modules.examinations.presentation.audio import stream_audio_response

router = APIRouter(
    prefix="/admin",
    tags=["Admin Examinations"],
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
    out.pop("audioData", None)
    return out


async def _extract_json_from_image(file: UploadFile, prompt: str) -> dict[str, Any]:
    api_key = (settings.OPENROUTER_API_KEY_V2 or "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API key is not configured for OCR extraction.",
        )
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image file is empty.")
    mime = file.content_type or "image/png"
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    payload = {
        "model": settings.OPENROUTER_MODEL,
        "max_tokens": settings.OPENROUTER_MAX_TOKENS,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                ],
            }
        ],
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
            detail=f"OCR upstream error ({resp.status_code}).",
        )
    content = resp.json()["choices"][0]["message"]["content"]
    return json.loads(content)


# ---------------- Listening Admin ---------------- #


@router.get("/listening")
async def list_admin_listening_audios(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    cursor = db["listening_audios"].find(
        {}, {"audioData": 0}
    ).sort([("createdAt", -1), ("_id", 1)])
    items = [_serialize_doc(doc) for doc in await cursor.to_list()]
    return {"items": items, "count": len(items)}


@router.post("/listening", status_code=status.HTTP_201_CREATED)
async def upload_admin_listening_audio(
    audio: UploadFile = File(...),
    audioId: str | None = Form(None),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    raw_bytes = await audio.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Audio file is empty.")
    target_id = (audioId or "").strip() or str(uuid4())
    now = datetime.now(UTC)
    doc = {
        "_id": target_id,
        "originalFileName": audio.filename or f"{target_id}.mp3",
        "mimeType": audio.content_type or "audio/mpeg",
        "sizeBytes": len(raw_bytes),
        "audioData": Binary(raw_bytes),
        "updatedAt": now,
    }
    await db["listening_audios"].update_one(
        {"_id": target_id},
        {"$set": doc, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["listening_audios"].find_one({"_id": target_id}, {"audioData": 0})
    return {"audio": _serialize_doc(saved or {"_id": target_id})}


@router.get("/listening/{audio_id}/stream")
async def stream_admin_listening_audio(
    audio_id: str,
    request: Request,
    db: AsyncDatabase = Depends(get_db),
):
    return await stream_audio_response(audio_id, request, db)


@router.delete("/listening/{audio_id}")
async def delete_admin_listening_audio(
    audio_id: str,
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    result = await db["listening_audios"].delete_one({"_id": audio_id})
    if result.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Listening audio '{audio_id}' not found.",
        )
    return {"message": "Listening audio deleted.", "audioId": audio_id}


@router.get("/listening/blocks")
async def list_admin_listening_blocks(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["listening_blocks"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "blocks": items, "count": len(items)}


@router.post("/listening/blocks")
async def save_admin_listening_block(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    block_id = str(body.get("_id") or body.get("id") or body.get("blockId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["listening_blocks"].update_one(
        {"_id": block_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["listening_blocks"].find_one({"_id": block_id})
    return {"block": _serialize_doc(saved or {"_id": block_id})}


@router.post("/listening/blocks/extract")
async def extract_admin_listening_block(image: UploadFile = File(...)) -> dict[str, Any]:
    extracted = await _extract_json_from_image(
        image,
        "Extract IELTS Listening question block as JSON with keys: blockType, questionFamily, instruction, questions.",
    )
    return {"extracted": extracted}


@router.get("/listening/tests")
async def list_admin_listening_tests(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["listening_tests"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "tests": items, "count": len(items)}


@router.post("/listening/tests")
async def save_admin_listening_test(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    test_id = str(body.get("_id") or body.get("id") or body.get("testId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["listening_tests"].update_one(
        {"_id": test_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["listening_tests"].find_one({"_id": test_id})
    return {"test": _serialize_doc(saved or {"_id": test_id})}


# ---------------- Reading Admin ---------------- #


@router.get("/reading")
async def get_admin_reading_overview(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    passages_count = await db["reading_passages"].count_documents({})
    blocks_count = await db["reading_blocks"].count_documents({})
    tests_count = await db["reading_tests"].count_documents({})
    return {
        "counts": {
            "passages": passages_count,
            "blocks": blocks_count,
            "tests": tests_count,
        }
    }


@router.get("/reading/passages")
async def list_admin_reading_passages(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["reading_passages"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "passages": items, "count": len(items)}


@router.post("/reading/passages")
async def save_admin_reading_passage(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    passage_id = str(body.get("_id") or body.get("id") or body.get("passageId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["reading_passages"].update_one(
        {"_id": passage_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["reading_passages"].find_one({"_id": passage_id})
    return {"passage": _serialize_doc(saved or {"_id": passage_id})}


@router.post("/reading/passages/extract")
async def extract_admin_reading_passage(image: UploadFile = File(...)) -> dict[str, Any]:
    extracted = await _extract_json_from_image(
        image,
        "Extract IELTS Reading passage from this image as JSON with keys: title, subtitle, paragraphs.",
    )
    return {"extracted": extracted}


@router.get("/reading/blocks")
async def list_admin_reading_blocks(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["reading_blocks"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "blocks": items, "count": len(items)}


@router.post("/reading/blocks")
async def save_admin_reading_block(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    block_id = str(body.get("_id") or body.get("id") or body.get("blockId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["reading_blocks"].update_one(
        {"_id": block_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["reading_blocks"].find_one({"_id": block_id})
    return {"block": _serialize_doc(saved or {"_id": block_id})}


@router.post("/reading/blocks/extract")
async def extract_admin_reading_block(image: UploadFile = File(...)) -> dict[str, Any]:
    extracted = await _extract_json_from_image(
        image,
        "Extract IELTS Reading question block as JSON with keys: blockType, questionFamily, instruction, questions.",
    )
    return {"extracted": extracted}


@router.get("/reading/tests")
async def list_admin_reading_tests(db: AsyncDatabase = Depends(get_db)) -> dict[str, Any]:
    docs = await db["reading_tests"].find({}).sort([("updatedAt", -1), ("_id", 1)]).to_list()
    items = [_serialize_doc(d) for d in docs]
    return {"items": items, "tests": items, "count": len(items)}


@router.post("/reading/tests")
async def save_admin_reading_test(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    test_id = str(body.get("_id") or body.get("id") or body.get("testId") or uuid4()).strip()
    now = datetime.now(UTC)
    payload = {k: v for k, v in body.items() if k not in ("_id", "id")}
    payload["updatedAt"] = now
    await db["reading_tests"].update_one(
        {"_id": test_id},
        {"$set": payload, "$setOnInsert": {"createdAt": now}},
        upsert=True,
    )
    saved = await db["reading_tests"].find_one({"_id": test_id})
    return {"test": _serialize_doc(saved or {"_id": test_id})}
