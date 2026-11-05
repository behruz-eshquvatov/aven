import React, { useState, useEffect } from "react";
import { RefreshCw, Sparkles, X } from "lucide-react";
import { useLanguage } from "../../context/LanguageContext";

export default function PwaUpdatePrompt() {
  const { language } = useLanguage();
  const [waitingWorker, setWaitingWorker] = useState(null);
  const [showPrompt, setShowPrompt] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || !("serviceWorker" in navigator)) {
      return;
    }

    // Check if running in standalone (PWA installed) or regular browser
    const isStandalone =
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone ||
      document.referrer.includes("android-app://");

    navigator.serviceWorker.getRegistration().then((reg) => {
      if (!reg) return;

      // If a service worker is already waiting to activate
      if (reg.waiting) {
        setWaitingWorker(reg.waiting);
        setShowPrompt(true);
      }

      // Detect when a new update is found & installed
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

    // When the controller changes (new service worker took control), reload the page
    let refreshing = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (!refreshing && window.__pwaUserRequestedUpdate) {
        refreshing = true;
        window.location.reload();
      }
    });

    // Proactively check for updates every 15 minutes when app is active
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
      tag: "NEW VERSION AVAILABLE",
      title: "Update AVEN to the latest release",
      updateBtn: "UPDATE NOW",
      dismiss: "Later",
    },
    uz: {
      tag: "YANGI TALQIN MAVJUD",
      title: "AVEN ilovasini eng so'nggi versiyasiga yangilang",
      updateBtn: "HOZIROQ YANGILASH",
      dismiss: "Keyinroq",
    },
    "uz-latn": {
      tag: "YANGI TALQIN MAVJUD",
      title: "AVEN ilovasini eng sönggi versiyasiga yangilang",
      updateBtn: "HOZIROQ YANGILAŞ",
      dismiss: "Keyinroq",
    },
    ru: {
      tag: "ДОСТУПНА НОВАЯ ВЕРСИЯ",
      title: "Обновите AVEN до последней версии",
      updateBtn: "ОБНОВИТЬ СЕЙЧАС",
      dismiss: "Позже",
    },
  };

  const text = content[language] || content.en;

  return (
    <aside
      aria-label="PWA Update Notification"
      className="fixed inset-x-3 bottom-4 z-[99999] mx-auto max-w-md rounded-2xl border border-slate-200 bg-white/95 p-4 shadow-[0_20px_60px_-15px_rgba(15,23,42,0.3)] backdrop-blur-xl animate-in slide-in-from-bottom-5 duration-300 sm:bottom-6"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 border border-emerald-200">
          <Sparkles className="h-5 w-5" />
        </div>

        <div className="flex-1 min-w-0 pr-1">
          <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-emerald-700">
            {text.tag}
          </p>
          <p className="mt-0.5 text-xs font-semibold text-slate-800 leading-snug">
            {text.title}
          </p>

          <div className="mt-3 flex items-center gap-2">
            <button
              type="button"
              onClick={handleUpdate}
              className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500 bg-emerald-500 px-4 py-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-white transition-all hover:bg-emerald-600 active:scale-95 shadow-sm"
            >
              <RefreshCw className="h-3 w-3" />
              <span>{text.updateBtn}</span>
            </button>
            <button
              type="button"
              onClick={() => setShowPrompt(false)}
              className="px-3 py-1.5 text-[11px] font-semibold text-slate-500 hover:text-slate-800 transition-colors"
            >
              {text.dismiss}
            </button>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setShowPrompt(false)}
          className="p-1 text-slate-400 hover:text-slate-600 transition-colors"
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </aside>
  );
}
