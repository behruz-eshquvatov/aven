import { useEffect } from "react";

function useExamCopyBlocker(isEnabled) {
  useEffect(() => {
    if (!isEnabled) {
      return undefined;
    }

    const handleCopy = (event) => {
      event.preventDefault();
      event.stopPropagation();
    };

    const handleCut = (event) => {
      event.preventDefault();
      event.stopPropagation();
    };

    const handlePaste = (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (event.clipboardData) {
        event.clipboardData.clearData();
      }
    };

    const handleDrop = (event) => {
      event.preventDefault();
      event.stopPropagation();
    };

    const handleKeyDown = (event) => {
      const isCtrlOrMeta = event.ctrlKey || event.metaKey;
      const key = String(event.key || "").toLowerCase();
      const code = String(event.code || "").toLowerCase();

      // Block Ctrl/Cmd + V, C, X, Insert, Shift+Insert
      if (
        (isCtrlOrMeta && ["c", "v", "x", "insert"].includes(key)) ||
        (isCtrlOrMeta && ["keyc", "keyv", "keyx"].includes(code)) ||
        (event.shiftKey && (key === "insert" || code === "insert"))
      ) {
        event.preventDefault();
        event.stopPropagation();
      }
    };

    const handleContextMenu = (event) => {
      event.preventDefault();
      event.stopPropagation();
    };

    // Capture phase on both window and document to guarantee no listener bypass
    window.addEventListener("paste", handlePaste, true);
    document.addEventListener("paste", handlePaste, true);
    window.addEventListener("copy", handleCopy, true);
    document.addEventListener("copy", handleCopy, true);
    window.addEventListener("cut", handleCut, true);
    document.addEventListener("cut", handleCut, true);
    window.addEventListener("drop", handleDrop, true);
    document.addEventListener("drop", handleDrop, true);
    window.addEventListener("keydown", handleKeyDown, true);
    document.addEventListener("keydown", handleKeyDown, true);
    window.addEventListener("contextmenu", handleContextMenu, true);
    document.addEventListener("contextmenu", handleContextMenu, true);

    return () => {
      window.removeEventListener("paste", handlePaste, true);
      document.removeEventListener("paste", handlePaste, true);
      window.removeEventListener("copy", handleCopy, true);
      document.removeEventListener("copy", handleCopy, true);
      window.removeEventListener("cut", handleCut, true);
      document.removeEventListener("cut", handleCut, true);
      window.removeEventListener("drop", handleDrop, true);
      document.removeEventListener("drop", handleDrop, true);
      window.removeEventListener("keydown", handleKeyDown, true);
      document.removeEventListener("keydown", handleKeyDown, true);
      window.removeEventListener("contextmenu", handleContextMenu, true);
      document.removeEventListener("contextmenu", handleContextMenu, true);
    };
  }, [isEnabled]);
}

export default useExamCopyBlocker;
