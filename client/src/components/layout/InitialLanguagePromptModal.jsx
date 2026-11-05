import React, { useState, useEffect } from "react";
import { Globe, Check } from "lucide-react";
import { useLanguage, SUPPORTED_LANGUAGES } from "../../context/LanguageContext";

const LANGUAGE_PROMPT_STORAGE_KEY = "aven:language_prompt_seen";
const LANGUAGE_STORAGE_KEY = "aven:language";

export default function InitialLanguagePromptModal() {
  const { language, setLanguage } = useLanguage();
  const [isOpen, setIsOpen] = useState(false);
  const [selectedLang, setSelectedLang] = useState(language);

  useEffect(() => {
    if (typeof window === "undefined") return;

    try {
      const hasChosenBefore = localStorage.getItem(LANGUAGE_STORAGE_KEY);
      const hasSeenPrompt = localStorage.getItem(LANGUAGE_PROMPT_STORAGE_KEY);

      // If user hasn't chosen a language or hasn't seen the initial prompt
      if (!hasChosenBefore && !hasSeenPrompt) {
        // Auto-detect browser preferred language if applicable
        const browserLang = (navigator.language || "").toLowerCase();
        let defaultChoice = "en";
        if (browserLang.startsWith("ru")) {
          defaultChoice = "ru";
        } else if (browserLang.startsWith("uz")) {
          defaultChoice = "uz";
        }

        setSelectedLang(defaultChoice);
        setLanguage(defaultChoice);
        setIsOpen(true);
      }
    } catch {
      // localStorage may be disabled
    }
  }, [setLanguage]);

  const handleConfirm = () => {
    try {
      localStorage.setItem(LANGUAGE_PROMPT_STORAGE_KEY, "true");
      setLanguage(selectedLang);
    } catch {
      // storage unavailable
    }
    setIsOpen(false);
  };

  if (!isOpen) return null;

  const content = {
    en: {
      title: "Choose Your Preferred Language",
      subtitle: "Select the language you want to use across AVEN IELTS",
      confirm: "Continue",
    },
    uz: {
      title: "Afzal ko'rgan tilingizni tanlang",
      subtitle: "AVEN IELTS tizimidan foydalanish uchun tilni tanlang",
      confirm: "Davom etish",
    },
    "uz-latn": {
      title: "Afzal körgan tilingizni tanlang",
      subtitle: "AVEN IELTS tizimidan foydalaniş uçun tilni tanlang",
      confirm: "Davom etiş",
    },
    ru: {
      title: "Выберите предпочитаемый язык",
      subtitle: "Выберите язык интерфейса для работы в AVEN IELTS",
      confirm: "Продолжить",
    },
  };

  const text = content[selectedLang] || content.en;

  return (
    <div className="fixed inset-0 z-[100000] flex items-center justify-center bg-slate-950/60 backdrop-blur-xl px-4 animate-in fade-in duration-300">
      <div className="w-full max-w-md border border-slate-200 bg-white p-6 shadow-2xl sm:p-7 text-center">
        {/* Top Icon */}
        <div className="mx-auto flex h-14 w-14 items-center justify-center border-2 border-emerald-600 bg-emerald-50 text-emerald-600">
          <Globe className="h-7 w-7" />
        </div>

        <h2 className="mt-4 text-xl font-bold tracking-tight text-slate-900">
          {text.title}
        </h2>
        <p className="mt-1.5 text-xs text-slate-500">
          {text.subtitle}
        </p>

        {/* Language Options Grid */}
        <div className="mt-6 grid grid-cols-2 gap-2.5">
          {SUPPORTED_LANGUAGES.map((lang) => {
            const isSelected = selectedLang === lang.code;
            return (
              <button
                key={lang.code}
                type="button"
                onClick={() => {
                  setSelectedLang(lang.code);
                  setLanguage(lang.code);
                }}
                className={`flex items-center justify-between border p-3 text-left transition-all ${
                  isSelected
                    ? "border-emerald-600 bg-emerald-50/60 shadow-xs"
                    : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <span className="text-xl" role="img" aria-label={lang.label}>
                    {lang.flag}
                  </span>
                  <div>
                    <p className={`text-xs font-bold ${isSelected ? "text-emerald-950" : "text-slate-900"}`}>
                      {lang.label}
                    </p>
                    <p className="text-[10px] text-slate-400 uppercase tracking-wider">
                      {lang.code}
                    </p>
                  </div>
                </div>
                {isSelected ? (
                  <Check className="h-4 w-4 text-emerald-600 shrink-0" />
                ) : null}
              </button>
            );
          })}
        </div>

        {/* Continue Button */}
        <div className="mt-6">
          <button
            type="button"
            onClick={handleConfirm}
            className="w-full border border-emerald-600 bg-emerald-600 py-3 text-xs font-bold uppercase tracking-[0.18em] text-white transition-colors hover:bg-emerald-700 shadow-sm"
          >
            {text.confirm}
          </button>
        </div>
      </div>
    </div>
  );
}
