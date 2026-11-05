import { useEffect } from "react";

/**
 * Layer 2 Anti-Cheat: DevTools & Inspection Detector
 *
 * Detects:
 * 1. DevTools keyboard shortcuts (F12, Ctrl+Shift+I, Ctrl+Shift+J, Ctrl+Shift+C, Ctrl+U, Cmd+Option+I, etc.)
 * 2. Right-click context menu (inspect element)
 * 3. DevTools window opening (detects difference between outer and inner window dimensions)
 * 4. Console getter/debugger timing trips
 *
 * When detected during an active exam:
 * Immediately triggers onDisqualify("DevTools / Developer inspection detected. Test auto-completed.")
 */
export function useExamDevToolsProtection({ isActive, onDisqualify }) {
  useEffect(() => {
    if (!isActive || typeof window === "undefined" || typeof onDisqualify !== "function") {
      return undefined;
    }

    let isTriggered = false;

    const triggerDisqualification = (reason) => {
      if (isTriggered) return;
      isTriggered = true;
      onDisqualify(reason || "Developer tools or page inspection was opened. Test auto-completed.");
    };

    // 1. Intercept keyboard shortcuts for DevTools
    const handleKeyDown = (event) => {
      const key = event.key || "";
      const keyCode = event.keyCode || event.which;
      const isCtrlOrMeta = event.ctrlKey || event.metaKey;
      const isShift = event.shiftKey;

      // F12
      if (key === "F12" || keyCode === 123) {
        event.preventDefault();
        event.stopPropagation();
        triggerDisqualification("F12 (Developer Tools) detected.");
        return;
      }

      // Ctrl+Shift+I (Chrome/Firefox Inspect) or Cmd+Option+I (Mac)
      // Ctrl+Shift+J (Chrome Console)
      // Ctrl+Shift+C (Chrome Element Inspector)
      // Ctrl+U (View Source)
      if (
        (isCtrlOrMeta && isShift && (key === "I" || key === "i" || keyCode === 73)) ||
        (isCtrlOrMeta && isShift && (key === "J" || key === "j" || keyCode === 74)) ||
        (isCtrlOrMeta && isShift && (key === "C" || key === "c" || keyCode === 67)) ||
        (isCtrlOrMeta && (key === "U" || key === "u" || keyCode === 85))
      ) {
        event.preventDefault();
        event.stopPropagation();
        triggerDisqualification("Developer inspection shortcut detected.");
        return;
      }
    };

    // 2. Disable right-click context menu during exam
    const handleContextMenu = (event) => {
      event.preventDefault();
      event.stopPropagation();
    };

    // 3. Dimension threshold check for docked DevTools
    const threshold = 160;
    const checkDimensions = () => {
      const widthDiff = window.outerWidth - window.innerWidth > threshold;
      const heightDiff = window.outerHeight - window.innerHeight > threshold;
      if (widthDiff || heightDiff) {
        triggerDisqualification("Developer Tools panel opened.");
      }
    };

    // 4. Console evaluation tripwire (fires when DevTools console evaluates)
    const element = new Image();
    Object.defineProperty(element, "id", {
      get() {
        triggerDisqualification("Developer console was opened.");
        return "exam-guard";
      },
    });

    const intervalId = window.setInterval(() => {
      checkDimensions();
      // Logging the object with custom getter triggers when devtools is active
      console.dir(element);
    }, 1000);

    window.addEventListener("keydown", handleKeyDown, { capture: true });
    window.addEventListener("contextmenu", handleContextMenu, { capture: true });

    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener("keydown", handleKeyDown, { capture: true });
      window.removeEventListener("contextmenu", handleContextMenu, { capture: true });
    };
  }, [isActive, onDisqualify]);
}
