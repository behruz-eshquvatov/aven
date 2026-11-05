const { WebSocketServer } = require("ws");

// Map of sessionId -> { pcSocket, phoneSocket, isLocked, isConfirmed }
const examSessions = new Map();

function setupExamPhoneLockWs(server) {
  const wss = new WebSocketServer({ noServer: true });

  server.on("upgrade", (request, socket, head) => {
    try {
      const url = new URL(request.url, `http://${request.headers.host}`);
      if (url.pathname === "/ws/exam-phone-lock") {
        wss.handleUpgrade(request, socket, head, (ws) => {
          wss.emit("connection", ws, request);
        });
      }
    } catch {
      socket.destroy();
    }
  });

  wss.on("connection", (ws) => {
    let clientSessionId = null;
    let clientRole = null; // "pc" or "phone"

    ws.on("message", (message) => {
      try {
        const data = JSON.parse(message.toString());
        const { type, sessionId, role } = data;

        if (type === "REGISTER") {
          clientSessionId = sessionId;
          clientRole = role;

          let session = examSessions.get(sessionId);
          if (!session) {
            session = { pcSocket: null, phoneSocket: null, isLocked: false, isConfirmed: false };
            examSessions.set(sessionId, session);
          }

          if (role === "pc") {
            session.pcSocket = ws;
            ws.send(
              JSON.stringify({
                type: "SYNC_STATUS",
                phoneConnected: Boolean(session.phoneSocket && session.phoneSocket.readyState === ws.OPEN),
                isLocked: session.isLocked,
                isConfirmed: session.isConfirmed,
              })
            );
          } else if (role === "phone") {
            session.phoneSocket = ws;

            // Notify PC that phone has opened the QR page
            if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(
                JSON.stringify({
                  type: "PHONE_SCANNED",
                  sessionId,
                  timestamp: Date.now(),
                })
              );
            }

            ws.send(
              JSON.stringify({
                type: "PHONE_REGISTERED",
                sessionId,
              })
            );
          }
        } else if (type === "PHONE_UNDERSTAND_CONFIRMED") {
          // Student scrolled through the rules on their phone and tapped "I Understand"
          const session = examSessions.get(sessionId || clientSessionId);
          if (session) {
            session.isConfirmed = true;
            session.isLocked = true;

            // Signal PC to launch F11 full screen and begin exam countdown
            if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(
                JSON.stringify({
                  type: "START_EXAM_NOW",
                  sessionId,
                  timestamp: Date.now(),
                })
              );
            }

            ws.send(
              JSON.stringify({
                type: "PHONE_LOCK_ACTIVE",
                sessionId,
              })
            );
          }
        } else if (type === "PHONE_BREACH") {
          // Phone reported focus loss, minimize, tab switch, or split screen
          const session = examSessions.get(sessionId || clientSessionId);
          if (session?.pcSocket && session.pcSocket.readyState === ws.OPEN) {
            session.pcSocket.send(
              JSON.stringify({
                type: "PHONE_BREACH",
                reason: data.reason || "Phone screen was minimized or switched away.",
                timestamp: Date.now(),
              })
            );
          }
        } else if (type === "PHONE_RESUMED") {
          const session = examSessions.get(sessionId || clientSessionId);
          if (session?.pcSocket && session.pcSocket.readyState === ws.OPEN) {
            session.pcSocket.send(
              JSON.stringify({
                type: "PHONE_RESUMED",
                timestamp: Date.now(),
              })
            );
          }
        } else if (type === "PING") {
          ws.send(JSON.stringify({ type: "PONG" }));
        }
      } catch (err) {
        console.error("[ws error]", err);
      }
    });

    ws.on("close", () => {
      if (clientSessionId) {
        const session = examSessions.get(clientSessionId);
        if (session) {
          if (clientRole === "phone") {
            session.phoneSocket = null;
            // Only mark unlocked & notify disconnect if the session hasn't already confirmed starting
            if (!session.isConfirmed) {
              session.isLocked = false;
            }
            if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(
                JSON.stringify({
                  type: "PHONE_DISCONNECTED",
                  timestamp: Date.now(),
                })
              );
            }
          } else if (clientRole === "pc") {
            session.pcSocket = null;
          }

          if (!session.pcSocket && !session.phoneSocket) {
            examSessions.delete(clientSessionId);
          }
        }
      }
    });
  });

  return wss;
}

module.exports = {
  setupExamPhoneLockWs,
};
