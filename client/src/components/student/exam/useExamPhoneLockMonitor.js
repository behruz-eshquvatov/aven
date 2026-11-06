import { useEffect, useRef } from "react";

export function useExamPhoneLockMonitor({ sessionId, isActive = true, onPhoneConfirmed, onBreach }) {
  const socketRef = useRef(null);
  const onBreachRef = useRef(onBreach);
  const onPhoneConfirmedRef = useRef(onPhoneConfirmed);

  useEffect(() => {
    onBreachRef.current = onBreach;
  }, [onBreach]);

  useEffect(() => {
    onPhoneConfirmedRef.current = onPhoneConfirmed;
  }, [onPhoneConfirmed]);

  useEffect(() => {
    if (!sessionId || !isActive) {
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      return;
    }

    let isMounted = true;
    let wsUrl = "";
    if (window.location.hostname === "aven.courses" || window.location.hostname.includes("railway.app")) {
      wsUrl = "wss://aven-server-production.up.railway.app/ws/exam-phone-lock";
    } else {
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      const host = window.location.hostname;
      const port = window.location.port === "5173" ? "5000" : window.location.port;
      wsUrl = `${protocol}//${host}:${port}/ws/exam-phone-lock`;
    }

    const ws = new WebSocket(wsUrl);
    socketRef.current = ws;

    ws.onopen = () => {
      if (!isMounted) return;
      ws.send(
        JSON.stringify({
          type: "REGISTER",
          sessionId,
          role: "pc",
        })
      );
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "START_EXAM_NOW") {
          if (typeof onPhoneConfirmedRef.current === "function") {
            onPhoneConfirmedRef.current();
          }
        } else if (data.type === "PHONE_BREACH") {
          if (typeof onBreachRef.current === "function") {
            onBreachRef.current(data.reason || "Phone switched or left lock screen.");
          }
        } else if (data.type === "PHONE_DISCONNECTED") {
          // If phone was disconnected / closed during active exam
          if (typeof onBreachRef.current === "function") {
            onBreachRef.current("Phone connection was lost or closed.");
          }
        }
      } catch (err) {
        console.error("ws parse error in monitor", err);
      }
    };

    return () => {
      isMounted = false;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
      socketRef.current = null;
    };
  }, [sessionId, isActive]);

  return socketRef;
}
