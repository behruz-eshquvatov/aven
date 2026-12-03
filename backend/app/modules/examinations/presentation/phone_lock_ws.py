import json
import secrets
import time
from dataclasses import dataclass, field

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.infrastructure.redis import redis_manager

SESSION_TTL_SECONDS = 15 * 60
router = APIRouter(tags=["Examination Phone Lock WS"])


@dataclass
class PhoneLockSession:
    pc_sockets: set[WebSocket] = field(default_factory=set)
    phone_socket: WebSocket | None = None
    is_locked: bool = False
    is_confirmed: bool = False
    phone_resume_token: str = ""
    breach_count: int = 0
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + SESSION_TTL_SECONDS)


_sessions: dict[str, PhoneLockSession] = {}


def _cleanup_expired_sessions() -> None:
    now = time.time()
    expired_ids = [
        sid
        for sid, session in _sessions.items()
        if now > session.expires_at and not (session.is_confirmed and session.pc_sockets)
    ]
    for sid in expired_ids:
        _sessions.pop(sid, None)


async def _persist_session_state(session_id: str, session: PhoneLockSession) -> None:
    if not redis_manager.is_connected:
        return
    try:
        client = redis_manager.get_client()
        ttl = max(1, int(session.expires_at - time.time()))
        await client.setex(
            f"exam_phone_lock:{session_id}",
            ttl,
            json.dumps(
                {
                    "isLocked": session.is_locked,
                    "isConfirmed": session.is_confirmed,
                    "expiresAt": session.expires_at,
                }
            ),
        )
    except Exception:
        pass


async def _broadcast_to_pc(session: PhoneLockSession, payload: dict) -> None:
    dead: list[WebSocket] = []
    msg = json.dumps(payload)
    for sock in list(session.pc_sockets):
        try:
            await sock.send_text(msg)
        except Exception:
            dead.append(sock)
    for sock in dead:
        session.pc_sockets.discard(sock)


@router.websocket("/ws/exam-phone-lock")
async def exam_phone_lock_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    client_session_id: str | None = None
    client_role: str | None = None

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict):
                continue

            msg_type = data.get("type")
            session_id = data.get("sessionId") or client_session_id
            role = data.get("role")
            now_ms = int(time.time() * 1000)

            _cleanup_expired_sessions()

            if msg_type == "REGISTER" and session_id and client_session_id is None:
                client_session_id = str(session_id)
                client_role = str(role or "")

                session = _sessions.get(client_session_id)
                if not session:
                    session = PhoneLockSession()
                    _sessions[client_session_id] = session

                if client_role == "pc":
                    session.pc_sockets.add(websocket)
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "SYNC_STATUS",
                                "phoneConnected": session.phone_socket is not None,
                                "isLocked": session.is_locked,
                                "isConfirmed": session.is_confirmed,
                                "breachCount": session.breach_count,
                                "isExpired": not session.is_confirmed
                                and time.time() > session.expires_at,
                            }
                        )
                    )
                elif client_role == "phone":
                    if session.is_confirmed:
                        token = data.get("resumeToken")
                        if isinstance(token, str) and secrets.compare_digest(
                            token.encode("utf-8"), session.phone_resume_token.encode("utf-8")
                        ):
                            session.phone_socket = websocket
                            if session.is_locked:
                                session.is_locked = False
                                session.breach_count += 1
                                await _broadcast_to_pc(
                                    session,
                                    {
                                        "type": "PHONE_DISCONNECTED",
                                        "timestamp": now_ms,
                                        "breachCount": session.breach_count,
                                    },
                                )
                            await websocket.send_json({"type": "PHONE_RECONNECTED"})
                            continue
                        await websocket.send_text(
                            json.dumps(
                                {
                                    "type": "SESSION_EXPIRED",
                                    "reason": "Ushbu QR-kod allaqachon ishlatilgan va eskirgan. Iltimos kompyuterdan yangi test boshlang.",
                                }
                            )
                        )
                        continue
                    if time.time() > session.expires_at:
                        await websocket.send_text(
                            json.dumps(
                                {
                                    "type": "SESSION_EXPIRED",
                                    "reason": "QR-kodning amal qilish muddati tugadi. Iltimos kompyuterdagi oynani yangilang.",
                                }
                            )
                        )
                        continue

                    session.phone_socket = websocket
                    await _broadcast_to_pc(
                        session,
                        {
                            "type": "PHONE_SCANNED",
                            "sessionId": client_session_id,
                            "timestamp": now_ms,
                        },
                    )
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "PHONE_REGISTERED",
                                "sessionId": client_session_id,
                            }
                        )
                    )

            elif msg_type == "PHONE_UNDERSTAND_CONFIRMED" and session_id:
                session = _sessions.get(str(session_id))
                if (
                    not session
                    or session_id != client_session_id
                    or session.phone_socket is not websocket
                ):
                    continue
                if session.is_confirmed:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "SESSION_EXPIRED",
                                "reason": "Ushbu QR-kod allaqachon tasdiqlangan.",
                            }
                        )
                    )
                    continue

                session.is_confirmed = True
                session.is_locked = True
                session.phone_resume_token = secrets.token_urlsafe(32)
                await _persist_session_state(str(session_id), session)
                await _broadcast_to_pc(
                    session,
                    {
                        "type": "START_EXAM_NOW",
                        "sessionId": str(session_id),
                        "timestamp": now_ms,
                    },
                )
                await websocket.send_text(
                    json.dumps(
                        {
                            "type": "PHONE_LOCK_ACTIVE",
                            "sessionId": str(session_id),
                            "resumeToken": session.phone_resume_token,
                        }
                    )
                )

            elif msg_type == "PHONE_BREACH" and session_id:
                session = _sessions.get(str(session_id))
                if (
                    session
                    and session_id == client_session_id
                    and session.phone_socket is websocket
                    and session.is_confirmed
                    and session.is_locked
                ):
                    session.is_locked = False
                    session.breach_count += 1
                    await _broadcast_to_pc(
                        session,
                        {
                            "type": "PHONE_BREACH",
                            "breachCount": session.breach_count,
                            "reason": data.get("reason")
                            or "Phone screen was minimized or switched away.",
                            "timestamp": now_ms,
                        },
                    )

            elif msg_type == "PHONE_RESUMED" and session_id:
                session = _sessions.get(str(session_id))
                if (
                    session
                    and session_id == client_session_id
                    and session.phone_socket is websocket
                    and session.is_confirmed
                    and not session.is_locked
                ):
                    session.is_locked = True
                    await _broadcast_to_pc(
                        session,
                        {
                            "type": "PHONE_RESUMED",
                            "phoneConnected": True,
                            "timestamp": now_ms,
                        },
                    )

            elif msg_type == "PING":
                await websocket.send_text(json.dumps({"type": "PONG"}))

    except WebSocketDisconnect:
        if client_session_id:
            session = _sessions.get(client_session_id)
            if session:
                if client_role == "phone" and session.phone_socket is websocket:
                    session.phone_socket = None
                    if session.is_confirmed and session.is_locked:
                        session.breach_count += 1
                    session.is_locked = False
                    await _broadcast_to_pc(
                        session,
                        {
                            "type": "PHONE_DISCONNECTED",
                            "breachCount": session.breach_count,
                            "timestamp": int(time.time() * 1000),
                        },
                    )
                elif client_role == "pc":
                    session.pc_sockets.discard(websocket)
                    if session.is_confirmed and not session.pc_sockets:
                        session.expires_at = time.time() + SESSION_TTL_SECONDS

                if not session.pc_sockets and session.phone_socket is None:
                    _sessions.pop(client_session_id, None)
