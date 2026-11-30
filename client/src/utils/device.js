/**
 * Detects if the current client is a mobile device (smartphone or tablet).
 * Checks User Agent, touch capabilities, and screen characteristics.
 */
export function isMobileDevice() {
  if (typeof window === "undefined" || typeof navigator === "undefined") {
    return false;
  }

  const userAgent = navigator.userAgent || navigator.vendor || window.opera || "";

  // 1. Common mobile UA signatures (iOS, Android, etc.)
  if (/Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(userAgent)) {
    return true;
  }

  // 2. Modern iPad Safari (reports as MacIntel with multi-touch points)
  if (navigator.platform === "MacIntel" && typeof navigator.maxTouchPoints === "number" && navigator.maxTouchPoints > 1) {
    return true;
  }

  // 3. Touch device with phone/tablet screen dimension (DevTools mobile emulation / mobile browsers)
  const width = window.innerWidth || (typeof window.screen !== "undefined" ? window.screen.width : 0);
  const hasTouch = typeof navigator.maxTouchPoints === "number" && navigator.maxTouchPoints > 0;
  if (hasTouch && width <= 1024) {
    return true;
  }

  // 4. Coarse pointer (touchscreen) with mobile viewport
  if (
    typeof window.matchMedia === "function" &&
    window.matchMedia("(pointer: coarse) and (max-width: 1024px)").matches
  ) {
    return true;
  }

  return false;
}
