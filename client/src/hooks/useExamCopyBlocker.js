import { useEffect } from "react";

function isEditableTarget(target) {
  if (!target || typeof target.closest !== "function") {
    return false;
  }

  return Boolean(target.closest("input, textarea, [contenteditable='true']"));
}

function useExamCopyBlocker(isEnabled) {
  useEffect(() => {
    if (!isEnabled) {
      return undefined;
    }

    const handleCopy = (event) => {
      event.preventDefault();
    };

    const handleCut = (event) => {
      event.preventDefault();
    };

    const handlePaste = (event) => {
      event.preventDefault();
    };

    const handleDrop = (event) => {
      event.preventDefault();
    };

    const handleKeyDown = (event) => {
      if (event.defaultPrevented) {
        return;
      }

      const isCtrlOrMeta = event.ctrlKey || event.metaKey;
      const key = String(event.key || "").toLowerCase();

      // Block Ctrl+C (Copy), Ctrl+V (Paste), Ctrl+X (Cut), Ctrl+A if unwanted
      if (isCtrlOrMeta && !event.altKey && ["c", "v", "x"].includes(key)) {
        event.preventDefault();
      }
    };

    const handleContextMenu = (event) => {
      event.preventDefault();
    };

    document.addEventListener("copy", handleCopy, true);
    document.addEventListener("cut", handleCut, true);
    document.addEventListener("paste", handlePaste, true);
    document.addEventListener("drop", handleDrop, true);
    document.addEventListener("keydown", handleKeyDown, true);
    document.addEventListener("contextmenu", handleContextMenu, true);

    return () => {
      document.removeEventListener("copy", handleCopy, true);
      document.removeEventListener("cut", handleCut, true);
      document.removeEventListener("paste", handlePaste, true);
      document.removeEventListener("drop", handleDrop, true);
      document.removeEventListener("keydown", handleKeyDown, true);
      document.removeEventListener("contextmenu", handleContextMenu, true);
    };
  }, [isEnabled]);
}

export default useExamCopyBlocker;
