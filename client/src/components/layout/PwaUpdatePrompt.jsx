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
    },
    uz: {
      text: "YANGILANISHLAR MAVJUD",
      updateBtn: "YANGILASH",
    },
    "uz-latn": {
      text: "YANGILANIŞLAR MAVJUD",
      updateBtn: "YANGILAŞ",
    },
    ru: {
      text: "ДОСТУПНЫ ОБНОВЛЕНИЯ",
      updateBtn: "ОБНОВИТЬ",
    },
  };

  const text = content[language] || content.en;

  return (
    <aside
      aria-label="PWA Update Notification"
      className="fixed inset-x-4 bottom-4 z-[99999] rounded-none border border-slate-200 bg-white p-5 shadow-[0_20px_60px_-15px_rgba(15,23,42,0.3)] animate-in slide-in-from-bottom-5 duration-300 md:inset-x-auto md:right-6 md:bottom-6 md:max-w-xs"
    >
      <div className="flex flex-col items-stretch text-left">
        <div className="flex items-start justify-between gap-3">
          <p className="text-xs sm:text-sm font-bold uppercase tracking-[0.16em] text-slate-900 leading-snug">
            {text.text}
          </p>
          <button
            type="button"
            onClick={() => setShowPrompt(false)}
            aria-label="Close"
            className="text-slate-400 hover:text-slate-700 transition-colors -mr-1 -mt-1 p-1 text-base leading-none"
          >
            ×
          </button>
        </div>

        <div className="mt-4 flex items-center justify-end">
          <MagneticButton
            onClick={handleUpdate}
            type="button"
            className="rounded-full w-full md:w-auto"
            innerClassName="emerald-gradient-fill group relative inline-flex w-full md:w-auto items-center justify-center overflow-hidden rounded-full border border-emerald-300/20 px-6 py-2.5 text-[11px] font-bold uppercase tracking-[0.16em] text-white shadow-[0_12px_30px_-10px_rgba(16,185,129,0.7)]"
          >
            <span className="relative">{text.updateBtn}</span>
          </MagneticButton>
        </div>
      </div>
    </aside>
  );
}
