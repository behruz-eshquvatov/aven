import time
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.modules.examinations.presentation.phone_lock_ws import _sessions


def test_exam_phone_lock_websocket_lifecycle():
    session_id = f"sess_{uuid.uuid4().hex[:8]}"
    with TestClient(app) as client:
        with client.websocket_connect("/ws/exam-phone-lock") as pc_ws:
            pc_ws.send_json({"type": "REGISTER", "sessionId": session_id, "role": "pc"})
            sync = pc_ws.receive_json()
            assert sync["type"] == "SYNC_STATUS"
            assert sync["phoneConnected"] is False
            assert sync["isLocked"] is False

            with client.websocket_connect("/ws/exam-phone-lock") as phone_ws:
                phone_ws.send_json({"type": "REGISTER", "sessionId": session_id, "role": "phone"})
                phone_reg = phone_ws.receive_json()
                assert phone_reg == {"type": "PHONE_REGISTERED", "sessionId": session_id}

                pc_scanned = pc_ws.receive_json()
                assert pc_scanned["type"] == "PHONE_SCANNED"
                assert pc_scanned["sessionId"] == session_id

                phone_ws.send_json({"type": "PHONE_UNDERSTAND_CONFIRMED", "sessionId": session_id})
                lock_active = phone_ws.receive_json()
                assert lock_active["type"] == "PHONE_LOCK_ACTIVE"
                assert lock_active["sessionId"] == session_id
                resume_token = lock_active["resumeToken"]
                assert resume_token

                start_now = pc_ws.receive_json()
                assert start_now["type"] == "START_EXAM_NOW"
                _sessions[session_id].expires_at = time.time() - 1

                phone_ws.send_json(
                    {
                        "type": "PHONE_BREACH",
                        "sessionId": session_id,
                        "reason": "tab_switch",
                    }
                )
                breach = pc_ws.receive_json()
                assert breach["type"] == "PHONE_BREACH"
                assert breach["reason"] == "tab_switch"
                assert breach["breachCount"] == 1
                pc_ws.send_json({"type": "PHONE_RESUMED", "sessionId": session_id})
                pc_ws.send_json({"type": "PING"})
                assert pc_ws.receive_json() == {"type": "PONG"}

                phone_ws.send_json({"type": "PHONE_RESUMED", "sessionId": session_id})
                resumed = pc_ws.receive_json()
                assert resumed["type"] == "PHONE_RESUMED"

                phone_ws.send_json({"type": "PHONE_BREACH", "sessionId": session_id})
                second_breach = pc_ws.receive_json()
                assert second_breach["type"] == "PHONE_BREACH"
                assert second_breach["breachCount"] == 2

                phone_ws.send_json({"type": "PING"})
                assert phone_ws.receive_json() == {"type": "PONG"}

            disc = pc_ws.receive_json()
            assert disc["type"] == "PHONE_DISCONNECTED"
            assert disc["breachCount"] == 2

            with client.websocket_connect("/ws/exam-phone-lock") as other_phone:
                other_phone.send_json(
                    {"type": "REGISTER", "sessionId": session_id, "role": "phone"}
                )
                assert other_phone.receive_json()["type"] == "SESSION_EXPIRED"

            with client.websocket_connect("/ws/exam-phone-lock") as reconnected_phone:
                reconnected_phone.send_json(
                    {
                        "type": "REGISTER",
                        "sessionId": session_id,
                        "role": "phone",
                        "resumeToken": resume_token,
                    }
                )
                assert reconnected_phone.receive_json()["type"] == "PHONE_RECONNECTED"
                reconnected_phone.send_json({"type": "PHONE_RESUMED", "sessionId": session_id})
                assert pc_ws.receive_json()["type"] == "PHONE_RESUMED"
