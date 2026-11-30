import urllib.parse

from fastapi import Request, Response
from pymongo.asynchronous.database import AsyncDatabase

from app.core.exceptions import EntityNotFoundException


async def stream_audio_response(audio_id: str, request: Request, db: AsyncDatabase) -> Response:
    """Stream audio from listening_audios collection supporting byte ranges."""
    doc = await db["listening_audios"].find_one({"_id": audio_id})
    if not doc:
        raise EntityNotFoundException("ListeningAudio", audio_id)

    raw_data = doc.get("audioData") or doc.get("data")
    if hasattr(raw_data, "to_bytes"):
        audio_bytes = bytes(raw_data)
    elif isinstance(raw_data, (bytes, bytearray)):
        audio_bytes = bytes(raw_data)
    else:
        audio_bytes = bytes(raw_data or b"")

    total_size = len(audio_bytes)
    mime_type = doc.get("mimeType") or "audio/mpeg"
    file_name = doc.get("originalFileName") or f"{audio_id}.mp3"
    safe_file_name = urllib.parse.quote(file_name)

    range_header = request.headers.get("Range")
    base_headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": mime_type,
        "Content-Disposition": f"inline; filename=\"{file_name}\"; filename*=UTF-8''{safe_file_name}",
    }

    if not range_header or not range_header.startswith("bytes="):
        return Response(
            content=audio_bytes,
            status_code=200,
            headers={
                **base_headers,
                "Content-Length": str(total_size),
            },
            media_type=mime_type,
        )

    # Process byte range request
    range_val = range_header.replace("bytes=", "").strip()
    parts = range_val.split("-")
    try:
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if parts[1] else total_size - 1
    except ValueError:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{total_size}"})

    if start >= total_size or end >= total_size or start > end:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{total_size}"})

    chunk = audio_bytes[start : end + 1]
    content_length = len(chunk)

    return Response(
        content=chunk,
        status_code=206,
        headers={
            **base_headers,
            "Content-Range": f"bytes {start}-{end}/{total_size}",
            "Content-Length": str(content_length),
        },
        media_type=mime_type,
    )
