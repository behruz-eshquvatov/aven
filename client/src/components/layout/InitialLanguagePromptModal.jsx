import React, { useState, useEffect } from "react";
import { Check } from "lucide-react";
import { useLanguage } from "../../context/LanguageContext";
import MagneticButton from "../ui/MagneticButton";

const LANGUAGE_PROMPT_STORAGE_KEY = "aven:language_prompt_seen";
const LANGUAGE_STORAGE_KEY = "aven:language";

// Exact 4 languages requested: 1 col, 4 rows, no flag emojis, no code badges, just clean labels
const PROMPT_LANGUAGES = [
  { code: "en", label: "ENGLISH" },
  { code: "uz", label: "O'ZBEK TILI" },
  { code: "uz-latn", label: "ÖZBEK TILI" },
  { code: "ru", label: "РУССКИЙ ЯЗЫК" },
];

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
      category: "PREFERENCES",
      title: "CHOOSE YOUR PREFERRED LANGUAGE",
      subtitle: "SELECT THE LANGUAGE YOU WANT TO USE ACROSS AVEN IELTS",
      confirm: "CONTINUE",
    },
    uz: {
      category: "SOZLAMALAR",
      title: "AFZAL KO'RGAN TILINGIZNI TANLANG",
      subtitle: "AVEN IELTS TIZIMIDAN FOYDALANISH UCHUN TILNI BELGILANG",
      confirm: "DAVOM ETISH",
    },
    "uz-latn": {
      category: "SOZLAMALAR",
      title: "AFZAL KÖRGAN TILINGIZNI TANLANG",
      subtitle: "AVEN IELTS TIZIMIDAN FOYDALANIŞ UÇUN TILNI BELGILANG",
      confirm: "DAVOM ETIŞ",
    },
    ru: {
      category: "НАСТРОЙКИ",
      title: "ВЫБЕРИТЕ ПРЕДПОЧИТАЕМЫЙ ЯЗЫК",
      subtitle: "ВЫБЕРИТЕ ЯЗЫК ИНТЕРФЕЙСА ДЛЯ РАБОТЫ В СИСТЕМЕ AVEN IELTS",
      confirm: "ПРОДОЛЖИТЬ",
    },
  };

  const text = content[selectedLang] || content.en;

  return (
    <div className="fixed inset-0 z-[100000] flex items-center justify-center bg-slate-950/60 backdrop-blur-xl px-4 animate-in fade-in duration-300">
      <div className="w-full max-w-sm rounded-none border border-slate-200 bg-white p-6 sm:p-8 shadow-2xl text-center">
        {/* Category Header */}
        <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
          {text.category}
        </p>

        {/* Title */}
        <h2 className="mt-3 text-sm sm:text-base font-bold uppercase tracking-[0.12em] text-slate-900 leading-snug">
          {text.title}
        </h2>

        {/* Subtitle */}
        <p className="mt-1.5 text-[11px] font-medium uppercase tracking-[0.08em] text-slate-400 leading-relaxed">
          {text.subtitle}
        </p>

        {/* 1 Column x 4 Rows Language List */}
        <div className="mt-6 flex flex-col gap-2.5">
          {PROMPT_LANGUAGES.map((lang) => {
            const isSelected = selectedLang === lang.code;
            return (
              <button
                key={lang.code}
                type="button"
                onClick={() => {
                  setSelectedLang(lang.code);
                  setLanguage(lang.code);
                }}
                className={`group flex items-center justify-between border px-4 py-3.5 text-left transition-all duration-150 ${
                  isSelected
                    ? "border-emerald-600 bg-emerald-50/60 shadow-xs"
                    : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <span
                  className={`text-xs font-bold uppercase tracking-[0.14em] transition-colors ${
                    isSelected ? "text-emerald-950" : "text-slate-800 group-hover:text-slate-950"
                  }`}
                >
                  {lang.label}
                </span>

                <div
                  className={`flex h-4 w-4 items-center justify-center rounded-full border transition-all ${
                    isSelected
                      ? "border-emerald-600 bg-emerald-600 text-white"
                      : "border-slate-300 bg-transparent opacity-0 group-hover:opacity-40"
                  }`}
                >
                  {isSelected && <Check className="h-2.5 w-2.5 stroke-[3]" />}
                </div>
              </button>
            );
          })}
        </div>

        {/* Centered Rounded Magnetic Continue Button */}
        <div className="mt-7 flex justify-center">
          <MagneticButton
            onClick={handleConfirm}
            type="button"
            className="rounded-full"
            innerClassName="emerald-gradient-fill group relative inline-flex items-center justify-center overflow-hidden rounded-full border border-emerald-300/20 px-8 py-3.5 text-xs font-bold uppercase tracking-[0.16em] text-white shadow-[0_18px_45px_-20px_rgba(16,185,129,0.7)]"
          >
            <span className="absolute inset-0 flex h-full w-full justify-center [transform:skew(-12deg)_translateX(-150%)] group-hover:duration-1000 group-hover:[transform:skew(-12deg)_translateX(150%)]">
              <span className="h-full w-8 bg-white/30 blur-sm" />
            </span>
            <span className="relative">{text.confirm}</span>
          </MagneticButton>
        </div>
      </div>
    </div>
  );
}
