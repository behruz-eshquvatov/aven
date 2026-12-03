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
    let isPhoneAway = false;
    let latestBreachCount = 0;

    function reportBreach(reason, count) {
      if (Number.isInteger(count)) {
        if (count <= latestBreachCount) return;
        latestBreachCount = count;
      } else if (isPhoneAway) {
        return;
      }
      isPhoneAway = true;
      onBreachRef.current?.(reason, count);
    }

    function resumePhone() {
      if (!isPhoneAway) return;
      isPhoneAway = false;
      if (latestBreachCount < 2) onPhoneResumedRef.current?.();
    }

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
        if (!isMounted || socketRef.current !== ws) return;
        try {
          const data = JSON.parse(event.data);
          if (data.type === "SYNC_STATUS") {
            setIsPhoneConnected(Boolean(data.phoneConnected));
            if (data.isConfirmed) {
              setIsPhoneConfirmed(true);
              if (data.breachCount >= 2 || !data.phoneConnected || !data.isLocked) {
                reportBreach("Phone left the lock screen or disconnected.", data.breachCount);
              } else {
                resumePhone();
              }
            }
          } else if (data.type === "PHONE_SCANNED") {
            setIsPhoneConnected(true);
          } else if (data.type === "START_EXAM_NOW") {
            setIsPhoneConfirmed(true);
            if (typeof onPhoneConfirmedRef.current === "function") {
              onPhoneConfirmedRef.current();
            }
          } else if (data.type === "PHONE_BREACH") {
            reportBreach(data.reason || "Phone switched or left lock screen.", data.breachCount);
          } else if (data.type === "PHONE_RESUMED") {
            setIsPhoneConnected(true);
            resumePhone();
          } else if (data.type === "PHONE_DISCONNECTED") {
            setIsPhoneConnected(false);
            reportBreach("Phone connection was lost or closed.", data.breachCount);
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
