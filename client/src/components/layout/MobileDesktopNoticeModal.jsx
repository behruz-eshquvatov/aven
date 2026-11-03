import { useEffect, useState } from "react";
import { Monitor, X, ArrowRight } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import useBodyScrollLock from "../../hooks/useBodyScrollLock";

const NOTICE_SESSION_KEY = "aven:desktop_notice_seen";
const NOTICE_PERMANENT_KEY = "aven:desktop_notice_registered";

export function markRegisteredOnMobile() {
  if (typeof window === "undefined") return;
  try {
    const isMobileViewport = window.innerWidth < 1024;
    if (isMobileViewport) {
      window.sessionStorage.setItem(NOTICE_SESSION_KEY, "pending");
      window.localStorage.setItem(NOTICE_PERMANENT_KEY, "true");
    }
  } catch {
    // Ignore storage errors
  }
}

export default function MobileDesktopNoticeModal() {
  const [isOpen, setIsOpen] = useState(false);
  useBodyScrollLock(isOpen);

  useEffect(() => {
    if (typeof window === "undefined") return;
    try {
      const isMobileViewport = window.innerWidth < 1024;
      const pendingNotice = window.sessionStorage.getItem(NOTICE_SESSION_KEY);
      
      if (isMobileViewport && pendingNotice === "pending") {
        setIsOpen(true);
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  const handleDismiss = () => {
    setIsOpen(false);
    try {
      window.sessionStorage.removeItem(NOTICE_SESSION_KEY);
    } catch {
      // Ignore storage errors
    }
  };

  return (
    <AnimatePresence>
      {isOpen ? (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.94, y: 14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.94, y: 14 }}
            transition={{ duration: 0.24, ease: "easeOut" }}
            className="relative w-full max-w-sm overflow-hidden border border-slate-200 bg-[#fbf8f2] p-6 shadow-[0_28px_80px_-28px_rgba(15,23,42,0.45)] text-slate-900"
          >
            {/* Close button */}
            <button
              type="button"
              onClick={handleDismiss}
              aria-label="Close"
              className="absolute right-4 top-4 rounded-none p-1.5 text-slate-400 hover:text-slate-700 transition-colors"
            >
              <X className="h-4 w-4" />
            </button>

            {/* Icon */}
            <div className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-emerald-500/20 bg-emerald-500/10 text-emerald-700">
              <Monitor className="h-6 w-6 text-emerald-600" />
            </div>

            {/* Content */}
            <h3 className="text-lg font-bold tracking-tight text-slate-950">
              Designed for Desktop
            </h3>

            <p className="mt-2 text-xs font-semibold uppercase tracking-[0.14em] text-emerald-700">
              Best IELTS Experience
            </p>

            <p className="mt-3 text-sm leading-relaxed text-slate-600">
              Aven is crafted specifically for desktop screens to mirror the official IELTS exam environment with full reading passages, audio controls, and typing workflows.
            </p>

            <p className="mt-2 text-xs leading-relaxed text-slate-500">
              For full access to practice tests and optimal learning, please open Aven on your computer next time.
            </p>

            {/* Action */}
            <div className="mt-6 flex">
              <button
                type="button"
                onClick={handleDismiss}
                className="w-full flex items-center justify-center gap-2 rounded-full emerald-gradient-fill px-5 py-3 text-xs font-bold uppercase tracking-[0.18em] text-white shadow-[0_14px_28px_-20px_rgba(16,185,129,0.5)] active:scale-[0.98] transition-transform"
              >
                <span>Continue to workspace</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </motion.div>
        </div>
      ) : null}
    </AnimatePresence>
  );
}
