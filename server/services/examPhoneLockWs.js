const { WebSocketServer } = require("ws");

// Map of sessionId -> { pcSocket, phoneSocket, isLocked, isConfirmed, createdAt, expiresAt }
const examSessions = new Map();
const SESSION_TTL_MS = 15 * 60 * 1000; // 15 minutes session TTL

// Periodically clean up stale sessions
setInterval(() => {
  const now = Date.now();
  for (const [id, session] of examSessions.entries()) {
    if (session.expiresAt && now > session.expiresAt) {
      examSessions.delete(id);
    }
  }
}, 60 * 1000);

function setupExamPhoneLockWs(server) {
  const wss = new WebSocketServer({ noServer: true });

  server.on("upgrade", (request, socket, head) => {
    try {
      const url = new URL(request.url, `http://${request.headers.host || "localhost"}`);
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

    // Ping / Pong heartbeat to keep connection alive across reverse proxies & cell networks
    ws.isAlive = true;
    ws.on("pong", () => {
      ws.isAlive = true;
    });

    ws.on("message", (message) => {
      try {
        const data = JSON.parse(message.toString());
        const { type, sessionId, role } = data;

        if (type === "REGISTER") {
          clientSessionId = sessionId;
          clientRole = role;

          let session = examSessions.get(sessionId);
          if (!session) {
            session = {
              pcSocket: null,
              pcSockets: new Set(),
              phoneSocket: null,
              isLocked: false,
              isConfirmed: false,
              createdAt: Date.now(),
              expiresAt: Date.now() + SESSION_TTL_MS,
            };
            examSessions.set(sessionId, session);
          } else if (!session.pcSockets) {
            session.pcSockets = new Set();
          }

          function sendToPc(payload) {
            if (!session?.pcSockets) return;
            const msg = JSON.stringify(payload);
            for (const s of session.pcSockets) {
              if (s && s.readyState === s.OPEN) {
                try {
                  s.send(msg);
                } catch (e) {
                  console.warn("[ws] sendToPc error:", e);
                }
              }
            }
          }

          if (role === "pc") {
            session.pcSocket = ws;
            session.pcSockets.add(ws);
            ws.send(
              JSON.stringify({
                type: "SYNC_STATUS",
                phoneConnected: Boolean(session.phoneSocket && session.phoneSocket.readyState === ws.OPEN),
                isLocked: session.isLocked,
                isConfirmed: session.isConfirmed,
                isExpired: Date.now() > session.expiresAt,
              })
            );
          } else if (role === "phone") {
            // Check if this session is already consumed/expired
            if (session.isConfirmed) {
              ws.send(
                JSON.stringify({
                  type: "SESSION_EXPIRED",
                  reason: "Ushbu QR-kod allaqachon ishlatilgan va eskirgan. Iltimos kompyuterdan yangi test boshlang.",
                })
              );
              return;
            }

            if (Date.now() > session.expiresAt) {
              ws.send(
                JSON.stringify({
                  type: "SESSION_EXPIRED",
                  reason: "QR-kodning amal qilish muddati tugadi. Iltimos kompyuterdagi oynani yangilang.",
                })
              );
              return;
            }

            session.phoneSocket = ws;

            // Notify PC that phone has scanned and opened the page
            sendToPc({
              type: "PHONE_SCANNED",
              sessionId,
              timestamp: Date.now(),
            });

            ws.send(
              JSON.stringify({
                type: "PHONE_REGISTERED",
                sessionId,
              })
            );
          }
        } else if (type === "PHONE_UNDERSTAND_CONFIRMED") {
          // Student scrolled through rules and tapped "I Understand" on phone
          const session = examSessions.get(sessionId || clientSessionId);
          if (session) {
            if (session.isConfirmed) {
              ws.send(
                JSON.stringify({
                  type: "SESSION_EXPIRED",
                  reason: "Ushbu QR-kod allaqachon tasdiqlangan.",
                })
              );
              return;
            }

            session.isConfirmed = true;
            session.isLocked = true;

            const msg = JSON.stringify({
              type: "START_EXAM_NOW",
              sessionId,
              timestamp: Date.now(),
            });
            if (session.pcSockets) {
              for (const s of session.pcSockets) {
                if (s && s.readyState === s.OPEN) s.send(msg);
              }
            } else if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(msg);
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
          if (session) {
            const breachMsg = JSON.stringify({
              type: "PHONE_BREACH",
              reason: data.reason || "Phone screen was minimized or switched away.",
              timestamp: Date.now(),
            });
            if (session.pcSockets) {
              for (const s of session.pcSockets) {
                if (s && s.readyState === s.OPEN) s.send(breachMsg);
              }
            } else if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(breachMsg);
            }
          }
        } else if (type === "PHONE_RESUMED") {
          const session = examSessions.get(sessionId || clientSessionId);
          if (session) {
            const resumeMsg = JSON.stringify({
              type: "PHONE_RESUMED",
              timestamp: Date.now(),
            });
            if (session.pcSockets) {
              for (const s of session.pcSockets) {
                if (s && s.readyState === s.OPEN) s.send(resumeMsg);
              }
            } else if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(resumeMsg);
            }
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
            if (!session.isConfirmed) {
              session.isLocked = false;
            }
            const discMsg = JSON.stringify({
              type: "PHONE_DISCONNECTED",
              timestamp: Date.now(),
            });
            if (session.pcSockets) {
              for (const s of session.pcSockets) {
                if (s && s.readyState === s.OPEN) s.send(discMsg);
              }
            } else if (session.pcSocket && session.pcSocket.readyState === ws.OPEN) {
              session.pcSocket.send(discMsg);
            }
          } else if (clientRole === "pc") {
            if (session.pcSockets) {
              session.pcSockets.delete(ws);
            }
            if (session.pcSocket === ws) {
              session.pcSocket = session.pcSockets && session.pcSockets.size > 0
                ? session.pcSockets.values().next().value
                : null;
            }
          }

          const hasPc = Boolean(session.pcSockets ? session.pcSockets.size > 0 : session.pcSocket);
          if (!hasPc && !session.phoneSocket) {
            examSessions.delete(clientSessionId);
          }
        }
      }
    });
  });

  // Heartbeat interval (every 25 seconds)
  const heartbeatInterval = setInterval(() => {
    wss.clients.forEach((ws) => {
      if (!ws.isAlive) {
        return ws.terminate();
      }
      ws.isAlive = false;
      ws.ping();
    });
  }, 25000);

  wss.on("close", () => {
    clearInterval(heartbeatInterval);
  });

  return wss;
}

module.exports = {
  setupExamPhoneLockWs,
};
