import { useState, useEffect } from "react";
import { MonitorX, Maximize2 } from "lucide-react";
import { useLanguage } from "../../../context/LanguageContext";
import { studentTranslations } from "../../../data/studentTranslations";

/**
 * Checks if the user is running the exam in split-screen, dual-app mode,
 * or with a Chrome/Edge AI side panel (Gemini / Copilot) open.
 *
 * Supports:
 * - Mobile Phones in normal view (ALLOWED)
 * - Mobile Phones in Split-Screen / Dual App mode with Telegram, WhatsApp, ChatGPT (BLOCKED)
 * - Desktops/Laptops in normal full view (ALLOWED)
 * - Desktops/Laptops with side-by-side split screen or Chrome Gemini Side Panel (BLOCKED)
 */
export function useExamScreenResolutionCheck() {
  const [isResolutionInvalid, setIsResolutionInvalid] = useState(() => {
    if (typeof window === "undefined") return false;
    return checkIsScreenSplitOrInvalid();
  });

  useEffect(() => {
    if (typeof window === "undefined") return;

    const runCheck = () => {
      setIsResolutionInvalid(checkIsScreenSplitOrInvalid());
    };

    runCheck();
    window.addEventListener("resize", runCheck, { passive: true });
    window.addEventListener("orientationchange", runCheck, { passive: true });

    // Also monitor DOM mutations to remove AI extension injection sidebars
    const observer = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        for (const node of mutation.addedNodes) {
          if (node.nodeType === 1) {
            const tagName = node.tagName.toLowerCase();
            const id = (node.id || "").toLowerCase();
            const className = (node.className || "").toString().toLowerCase();

            // Intercept and strip extension sidebars/popups that inject into page
            if (
              tagName === "iframe" &&
              (id.includes("ext") ||
                id.includes("monica") ||
                id.includes("chatgpt") ||
                id.includes("gemini") ||
                className.includes("ai-assistant"))
            ) {
              node.remove();
            }
          }
        }
      }
    });

    try {
      observer.observe(document.body, { childList: true, subtree: true });
    } catch {
      // Ignore observer errors in restricted sandboxes
    }

    return () => {
      window.removeEventListener("resize", runCheck);
      window.removeEventListener("orientationchange", runCheck);
      observer.disconnect();
    };
  }, []);

  return isResolutionInvalid;
}

function checkIsScreenSplitOrInvalid() {
  if (typeof window === "undefined") return false;

  const width = window.innerWidth;
  const height = window.innerHeight;

  // 1. Detect if the device is a mobile phone or tablet
  const isMobileOrTablet =
    /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(
      navigator.userAgent || ""
    ) ||
    (typeof navigator.maxTouchPoints === "number" &&
      navigator.maxTouchPoints > 1 &&
      width <= 1024);

  if (isMobileOrTablet) {
    // On mobile devices, check if split-screen is active
    const screenHeight =
      window.screen?.availHeight || window.screen?.height || height;
    const heightRatio = height / Math.max(1, screenHeight);

    // If the browser viewport height occupies less than 68% of the phone's physical screen,
    // or if the height is squeezed below 420px, split-screen / dual-app mode is active!
    if (heightRatio < 0.68 || height < 420) {
      return true;
    }

    // Normal full phone view is completely permitted
    return false;
  }

  // 2. On Desktop / Laptop:
  // Check if Chrome Side Panel (Gemini / Copilot) or OS split-screen is open.
  // In full screen or normal desktop usage, width should not be severely shrunk.
  const screenWidth =
    window.screen?.availWidth || window.screen?.width || width;

  // If window is split side-by-side (< 940px) or height is smaller than standard (< 520px)
  if (width < 940 || height < 520) {
    return true;
  }

  // Detect Chrome Gemini Side Panel or Edge Copilot sidebar while in full screen mode:
  // If the viewport width is significantly smaller than the physical screen width (> 350px missing)
  const isFullscreen = Boolean(
    document.fullscreenElement ||
      document.webkitFullscreenElement ||
      document.mozFullScreenElement ||
      document.msFullscreenElement
  );

  if (isFullscreen && screenWidth - width > 280) {
    // The student opened Chrome Gemini side panel or another sidebar during the exam!
    return true;
  }

  return false;
}

export default function ExamResolutionBlocker() {
  const { t } = useLanguage();
  const tr = studentTranslations.exam?.resolutionBlocker || {};

  return (
    <div
      className="fixed inset-0 z-[99999] flex flex-col items-center justify-center bg-white px-6 text-center select-none"
      role="alertdialog"
      aria-modal="true"
    >
      <div className="relative mx-auto flex h-20 w-20 items-center justify-center rounded-3xl border border-rose-200 bg-rose-50 text-rose-600 shadow-sm">
        <MonitorX className="h-10 w-10 text-rose-600" />
      </div>

      <div className="mx-auto mt-6 max-w-lg space-y-3">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-3 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-rose-700">
          <Maximize2 className="h-3.5 w-3.5" />
          {t(tr.badge) || "Full Screen Required"}
        </span>

        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          {t(tr.title) || "Screen Resolution Not Supported"}
        </h1>

        <p className="text-sm font-semibold uppercase tracking-[0.12em] text-slate-500">
          {t(tr.subtitle) || "Split-Screen or Small Window Detected"}
        </p>

        <p className="text-sm leading-relaxed text-slate-600 pt-2">
          {t(tr.description) ||
            "To preserve exam integrity and match the official IELTS computer-delivered format, tests cannot be taken in split-screen mode, dual-app mode, side panels, or on reduced windows."}
        </p>

        <p className="text-xs leading-relaxed text-slate-500">
          {t(tr.instruction) ||
            "Please maximize this browser window to full screen and close any side panels or dual-app splits to resume your test."}
        </p>
      </div>
    </div>
  );
}
