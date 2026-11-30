import uuid

from fastapi.testclient import TestClient

from app.main import app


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

                phone_ws.send_json(
                    {"type": "PHONE_UNDERSTAND_CONFIRMED", "sessionId": session_id}
                )
                lock_active = phone_ws.receive_json()
                assert lock_active == {"type": "PHONE_LOCK_ACTIVE", "sessionId": session_id}

                start_now = pc_ws.receive_json()
                assert start_now["type"] == "START_EXAM_NOW"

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

                phone_ws.send_json({"type": "PHONE_RESUMED", "sessionId": session_id})
                resumed = pc_ws.receive_json()
                assert resumed["type"] == "PHONE_RESUMED"

                phone_ws.send_json({"type": "PING"})
                assert phone_ws.receive_json() == {"type": "PONG"}

            disc = pc_ws.receive_json()
            assert disc["type"] == "PHONE_DISCONNECTED"
