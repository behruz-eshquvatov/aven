import React, { useRef, useState } from "react";
import { Globe, Check } from "lucide-react";
import { useLanguage } from "../../context/LanguageContext";

export function LanguageSelector({ tone = "light", className = "" }) {
  const { language, setLanguage, availableLanguages } = useLanguage();
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);

  const activeLang =
    availableLanguages.find((item) => item.code === language) ||
    availableLanguages[0];

  const isOverlay = tone === "overlay";

  // Match the notification bell icon styling exactly:
  // - Size h-9 w-9, rounded-none
  // - Icon size h-5 w-5
  // - No background fill on hover
  // - Hover color transition: text-slate-600 hover:text-emerald-700
  // (or white/80 hover:text-white if on dark image overlay)
  const buttonStyle = isOverlay
    ? "text-white/80 hover:text-white"
    : "text-slate-600 hover:text-emerald-700";

  return (
    <div
      className={`relative flex items-center ${className}`}
      ref={containerRef}
      onMouseEnter={() => setIsOpen(true)}
      onMouseLeave={(event) => {
        if (!containerRef.current?.contains(event.relatedTarget)) {
          setIsOpen(false);
        }
      }}
    >
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        aria-label={`Change language (currently ${activeLang.label})`}
        className={`group relative flex h-9 w-9 items-center justify-center rounded-none bg-transparent transition-colors duration-150 ${buttonStyle}`}
      >
        <Globe className="h-5 w-5 shrink-0" />
      </button>

      <div
        role="listbox"
        aria-label="Languages"
        className={`absolute right-0 top-12 z-50 min-w-[140px] max-w-[calc(100vw-24px)] origin-top-right rounded-none border border-slate-200 bg-white p-0 text-sm text-slate-600 shadow-[0_20px_60px_-40px_rgba(15,23,42,0.45)] transition-all duration-150 ${
          isOpen
            ? "scale-100 opacity-100"
            : "pointer-events-none scale-95 opacity-0"
        }`}
      >
        {/* Invisible bridge over gap between button and dropdown to prevent mouseleave jitter */}
        <span className="absolute -top-3 left-0 h-3 w-full" />

        <div className="space-y-0">
          {availableLanguages.map((item) => {
            const isSelected = item.code === language;
            return (
              <button
                key={item.code}
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => {
                  setLanguage(item.code);
                  setIsOpen(false);
                }}
                className={`flex w-full items-center justify-between rounded-none px-3.5 py-2 text-left text-xs font-medium transition-colors ${
                  isSelected
                    ? "bg-slate-100 font-semibold text-emerald-700"
                    : "text-slate-700 hover:bg-slate-50 hover:text-slate-950"
                }`}
              >
                <span>{item.label}</span>
                {isSelected && (
                  <Check className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                )}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default LanguageSelector;
