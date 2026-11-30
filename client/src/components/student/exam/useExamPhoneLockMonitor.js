import { useEffect, useRef, useState } from "react";
import { isMobileDevice } from "../../../utils/device";

function getExamPhoneLockWsUrl() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname;
  if (window.location.port === "5173") {
    return `${protocol}//${host}:5000/ws/exam-phone-lock`;
  }
  const port = window.location.port ? `:${window.location.port}` : "";
  return `${protocol}//${host}${port}/ws/exam-phone-lock`;
}

export function useExamPhoneLockMonitor({ sessionId, isActive = true, onPhoneConfirmed, onBreach, onPhoneResumed }) {
  const socketRef = useRef(null);
  const onBreachRef = useRef(onBreach);
  const onPhoneConfirmedRef = useRef(onPhoneConfirmed);
  const onPhoneResumedRef = useRef(onPhoneResumed);
  const reconnectTimeoutRef = useRef(null);
  const [isPhoneConnected, setIsPhoneConnected] = useState(false);
  const [isPhoneConfirmed, setIsPhoneConfirmed] = useState(false);

  useEffect(() => {
    onBreachRef.current = onBreach;
  }, [onBreach]);

  useEffect(() => {
    onPhoneConfirmedRef.current = onPhoneConfirmed;
  }, [onPhoneConfirmed]);

  useEffect(() => {
    onPhoneResumedRef.current = onPhoneResumed;
  }, [onPhoneResumed]);

  useEffect(() => {
    if (!sessionId || !isActive || isMobileDevice()) {
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      return;
    }

    let isMounted = true;

    function connect() {
      if (!isMounted) return;

      const wsUrl = getExamPhoneLockWsUrl();
      let ws;
      try {
        ws = new WebSocket(wsUrl);
      } catch (err) {
        console.warn("[phone-monitor] WebSocket constructor error:", err);
        scheduleReconnect();
        return;
      }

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
          if (data.type === "SYNC_STATUS") {
            setIsPhoneConnected(Boolean(data.phoneConnected));
            if (data.isConfirmed) {
              setIsPhoneConfirmed(true);
            }
          } else if (data.type === "PHONE_SCANNED") {
            setIsPhoneConnected(true);
          } else if (data.type === "START_EXAM_NOW") {
            setIsPhoneConfirmed(true);
            if (typeof onPhoneConfirmedRef.current === "function") {
              onPhoneConfirmedRef.current();
            }
          } else if (data.type === "PHONE_BREACH") {
            if (typeof onBreachRef.current === "function") {
              onBreachRef.current(data.reason || "Phone switched or left lock screen.");
            }
          } else if (data.type === "PHONE_RESUMED") {
            if (typeof onPhoneResumedRef.current === "function") {
              onPhoneResumedRef.current();
            }
          } else if (data.type === "PHONE_DISCONNECTED") {
            setIsPhoneConnected(false);
            if (typeof onBreachRef.current === "function") {
              onBreachRef.current("Phone connection was lost or closed.");
            }
          }
        } catch (err) {
          console.error("ws parse error in monitor", err);
        }
      };

      ws.onerror = (err) => {
        console.warn("[phone-monitor] WebSocket error:", err);
      };

      ws.onclose = () => {
        if (!isMounted) return;
        scheduleReconnect();
      };
    }

    function scheduleReconnect() {
      if (!isMounted) return;
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
      }
      reconnectTimeoutRef.current = window.setTimeout(() => {
        connect();
      }, 3000);
    }

    connect();

    return () => {
      isMounted = false;
      if (reconnectTimeoutRef.current) {
        window.clearTimeout(reconnectTimeoutRef.current);
        reconnectTimeoutRef.current = null;
      }
      if (socketRef.current) {
        if (socketRef.current.readyState === WebSocket.OPEN || socketRef.current.readyState === WebSocket.CONNECTING) {
          socketRef.current.close();
        }
        socketRef.current = null;
      }
    };
  }, [sessionId, isActive]);

  return {
    socketRef,
    isPhoneConnected,
    isPhoneConfirmed,
  };
}
