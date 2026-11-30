import { useCallback, useEffect, useRef, useState } from "react";
import { enterExamFullscreen, isExamFullscreen } from "../../../utils/fullscreen";

const VIOLATION_COOLDOWN_MS = 600;

/**
 * Shared proctoring hook that issues warnings on fullscreen exit, tab switch,
 * or window blur and only auto-completes the exam after `maxWarnings` strikes.
 */
export function useExamProctoringWarnings({
  isActive,
  isMobile = false,
  maxWarnings = 3,
  onAutoComplete,
}) {
  const [warningCount, setWarningCount] = useState(0);
  const [isFullscreenRequired, setIsFullscreenRequired] = useState(false);
  const [ruleWarning, setRuleWarning] = useState(null);

  const warningCountRef = useRef(0);
  const lastViolationAtRef = useRef(0);
  const isFullscreenRequiredRef = useRef(false);
  const onAutoCompleteRef = useRef(onAutoComplete);

  useEffect(() => {
    onAutoCompleteRef.current = onAutoComplete;
  }, [onAutoComplete]);

  useEffect(() => {
    isFullscreenRequiredRef.current = isFullscreenRequired;
  }, [isFullscreenRequired]);

  useEffect(() => {
    if (!isActive) {
      warningCountRef.current = 0;
      lastViolationAtRef.current = 0;
      setWarningCount(0);
      setIsFullscreenRequired(false);
      setRuleWarning(null);
    }
  }, [isActive]);

  const recordStrike = useCallback(
    (autoSubmitMessage, reasonCode) => {
      const now = Date.now();
      if (now - lastViolationAtRef.current < VIOLATION_COOLDOWN_MS) {
        return { ignored: true, exceeded: false, count: warningCountRef.current };
      }
      lastViolationAtRef.current = now;
      const nextCount = warningCountRef.current + 1;
      warningCountRef.current = nextCount;
      setWarningCount(nextCount);

      if (nextCount >= maxWarnings) {
        setIsFullscreenRequired(false);
        setRuleWarning(null);
        if (typeof onAutoCompleteRef.current === "function") {
          onAutoCompleteRef.current(autoSubmitMessage, reasonCode);
        }
        return { ignored: false, exceeded: true, count: nextCount };
      }
      return { ignored: false, exceeded: false, count: nextCount };
    },
    [maxWarnings],
  );

  useEffect(() => {
    if (!isActive) {
      return undefined;
    }

    const handleVisibilityChange = () => {
      if (document.visibilityState !== "hidden") {
        return;
      }
      const res = recordStrike(
        "Repeated tab switches detected. This task was auto-submitted.",
        "visibility-hidden",
      );
      if (!res.ignored && !res.exceeded) {
        setRuleWarning({
          count: res.count,
          reason: "You switched away from the exam tab.",
        });
      }
    };

    const handleWindowBlur = () => {
      if (isFullscreenRequiredRef.current) {
        return;
      }
      const res = recordStrike(
        "Repeated focus loss detected. This task was auto-submitted.",
        "window-blur",
      );
      if (!res.ignored && !res.exceeded) {
        setRuleWarning({
          count: res.count,
          reason: "Exam window lost focus. Please stay on the exam screen.",
        });
      }
    };

    const handleFullscreenChange = () => {
      if (isMobile || isExamFullscreen()) {
        if (isExamFullscreen()) {
          setIsFullscreenRequired(false);
        }
        return;
      }
      const res = recordStrike(
        "Repeated fullscreen exits detected. This task was auto-submitted.",
        "fullscreen-exit",
      );
      if (!res.exceeded) {
        setRuleWarning(null);
        setIsFullscreenRequired(true);
      }
    };

    const handlePageHide = () => {
      if (typeof onAutoCompleteRef.current === "function") {
        onAutoCompleteRef.current(
          "You refreshed or left the page. This task was auto-submitted.",
          "page-hide",
        );
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    document.addEventListener("webkitfullscreenchange", handleFullscreenChange);
    document.addEventListener("mozfullscreenchange", handleFullscreenChange);
    document.addEventListener("MSFullscreenChange", handleFullscreenChange);
    window.addEventListener("blur", handleWindowBlur);
    window.addEventListener("pagehide", handlePageHide);

    return () => {
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
      document.removeEventListener("webkitfullscreenchange", handleFullscreenChange);
      document.removeEventListener("mozfullscreenchange", handleFullscreenChange);
      document.removeEventListener("MSFullscreenChange", handleFullscreenChange);
      window.removeEventListener("blur", handleWindowBlur);
      window.removeEventListener("pagehide", handlePageHide);
    };
  }, [isActive, isMobile, recordStrike]);

  const handleContinueFullscreen = useCallback(async () => {
    await enterExamFullscreen();
    if (isMobile || isExamFullscreen()) {
      setIsFullscreenRequired(false);
    }
  }, [isMobile]);

  const handleDismissRuleWarning = useCallback(async () => {
    setRuleWarning(null);
    if (!isMobile && !isExamFullscreen()) {
      await enterExamFullscreen();
    }
  }, [isMobile]);

  return {
    warningCount,
    maxWarnings,
    isFullscreenRequired,
    ruleWarning,
    handleContinueFullscreen,
    handleDismissRuleWarning,
  };
}
