import React, { useState, useEffect } from "react";
import { useLanguage } from "../../context/LanguageContext";
import MagneticButton from "../ui/MagneticButton";

export default function PwaUpdatePrompt() {
  const { language } = useLanguage();
  const [waitingWorker, setWaitingWorker] = useState(null);
  const [showPrompt, setShowPrompt] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || !("serviceWorker" in navigator)) {
      return;
    }

    navigator.serviceWorker.getRegistration().then((reg) => {
      if (!reg) return;

      if (reg.waiting) {
        setWaitingWorker(reg.waiting);
        setShowPrompt(true);
      }

      reg.addEventListener("updatefound", () => {
        const newWorker = reg.installing;
        if (!newWorker) return;

        newWorker.addEventListener("statechange", () => {
          if (newWorker.state === "installed" && navigator.serviceWorker.controller) {
            setWaitingWorker(newWorker);
            setShowPrompt(true);
          }
        });
      });
    });

    let refreshing = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (!refreshing && window.__pwaUserRequestedUpdate) {
        refreshing = true;
        window.location.reload();
      }
    });

    const interval = setInterval(() => {
      navigator.serviceWorker.getRegistration().then((reg) => {
        if (reg) {
          reg.update().catch(() => {});
        }
      });
    }, 15 * 60 * 1000);

    return () => clearInterval(interval);
  }, []);

  const handleUpdate = () => {
    window.__pwaUserRequestedUpdate = true;
    if (waitingWorker) {
      waitingWorker.postMessage({ type: "SKIP_WAITING" });
    } else {
      window.location.reload();
    }
    setShowPrompt(false);
  };

  if (!showPrompt) return null;

  const content = {
    en: {
      text: "WE HAVE NEW UPDATES",
      updateBtn: "UPDATE",
      dismiss: "LATER",
    },
    uz: {
      text: "YANGILANISHLAR MAVJUD",
      updateBtn: "YANGILASH",
      dismiss: "KEYINROQ",
    },
    "uz-latn": {
      text: "YANGILANIŞLAR MAVJUD",
      updateBtn: "YANGILAŞ",
      dismiss: "KEYINROQ",
    },
    ru: {
      text: "ДОСТУПНЫ ОБНОВЛЕНИЯ",
      updateBtn: "ОБНОВИТЬ",
      dismiss: "ПОЗЖЕ",
    },
  };

  const text = content[language] || content.en;

  return (
    <aside
      aria-label="PWA Update Notification"
      className="fixed inset-x-4 bottom-4 z-[99999] mx-auto max-w-sm border border-slate-200 bg-white p-5 shadow-[0_20px_60px_-15px_rgba(15,23,42,0.3)] animate-in slide-in-from-bottom-5 duration-300 sm:bottom-6"
    >
      <div className="text-center">
        <p className="text-xs sm:text-sm font-bold uppercase tracking-[0.16em] text-slate-900 leading-snug">
          {text.text}
        </p>

        <div className="mt-4 flex items-center justify-center gap-3">
          <MagneticButton
            onClick={handleUpdate}
            type="button"
            className="rounded-full"
            innerClassName="emerald-gradient-fill group relative inline-flex items-center justify-center overflow-hidden rounded-full border border-emerald-300/20 px-6 py-2.5 text-[11px] font-bold uppercase tracking-[0.16em] text-white shadow-[0_12px_30px_-10px_rgba(16,185,129,0.7)]"
          >
            <span className="relative">{text.updateBtn}</span>
          </MagneticButton>

          <button
            type="button"
            onClick={() => setShowPrompt(false)}
            className="px-4 py-2 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500 hover:text-slate-900 transition-colors"
          >
            {text.dismiss}
          </button>
        </div>
      </div>
    </aside>
  );
}
