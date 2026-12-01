/**
 * Checks if document is currently in fullscreen mode.
 */
export function isExamFullscreen() {
  if (typeof document === "undefined") {
    return false;
  }

  return Boolean(
    document.fullscreenElement ||
    document.webkitFullscreenElement ||
    document.mozFullScreenElement ||
    document.msFullscreenElement
  );
}

/**
 * Enter browser fullscreen mode with cross-browser compatibility.
 * Safely ignores rejections (e.g. if blocked by browser policy).
 */
export async function enterExamFullscreen() {
  if (typeof document === "undefined") {
    return;
  }

  try {
    if (!isExamFullscreen()) {
      const el = document.documentElement;
      if (el.requestFullscreen) {
        await el.requestFullscreen();
      } else if (el.webkitRequestFullscreen) {
        await el.webkitRequestFullscreen();
      } else if (el.mozRequestFullScreen) {
        await el.mozRequestFullScreen();
      } else if (el.msRequestFullscreen) {
        await el.msRequestFullscreen();
      }
    }
  } catch (err) {
    // Non-blocking: fullscreen may be denied by browser or environment
    console.debug("Fullscreen request:", err);
  }
}

/**
 * Exit browser fullscreen mode if currently in fullscreen.
 */
export async function exitExamFullscreen() {
  if (typeof document === "undefined") {
    return;
  }

  try {
    if (isExamFullscreen()) {
      if (document.exitFullscreen) {
        await document.exitFullscreen();
      } else if (document.webkitExitFullscreen) {
        await document.webkitExitFullscreen();
      } else if (document.mozCancelFullScreen) {
        await document.mozCancelFullScreen();
      } else if (document.msExitFullscreen) {
        await document.msExitFullscreen();
      }
    }
  } catch (err) {
    console.debug("Fullscreen exit:", err);
  }
}
