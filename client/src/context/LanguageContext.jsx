import React, { createContext, useContext, useEffect, useState } from "react";

const LANGUAGE_STORAGE_KEY = "aven:language";

export const SUPPORTED_LANGUAGES = [
  { code: "en", label: "English", flag: "🇬🇧" },
  { code: "uz", label: "O'zbek", flag: "🇺🇿" },
  { code: "uz-latn", label: "Özbek", flag: "🇺🇿" },
  { code: "ru", label: "Русский", flag: "🇷🇺" },
];

const LanguageContext = createContext({
  language: "en",
  setLanguage: () => {},
  availableLanguages: SUPPORTED_LANGUAGES,
  t: (obj) => obj?.en ?? "",
});

export function LanguageProvider({ children }) {
  const [language, setLanguageState] = useState(() => {
    if (typeof window === "undefined") return "en";
    try {
      const stored = localStorage.getItem(LANGUAGE_STORAGE_KEY);
      if (stored && SUPPORTED_LANGUAGES.some((item) => item.code === stored)) {
        return stored;
      }
    } catch {
      // fallback
    }
    return "en";
  });

  const t = (transObj) => {
    if (!transObj) return "";
    if (typeof transObj === "string") return transObj;
    return transObj[language] ?? transObj.en ?? Object.values(transObj)[0] ?? "";
  };

  const setLanguage = (newLang) => {
    setLanguageState(newLang);
    try {
      localStorage.setItem(LANGUAGE_STORAGE_KEY, newLang);
      // Dispatch custom window event so any other non-react instances stay synced immediately
      window.dispatchEvent(
        new CustomEvent("aven:language-changed", { detail: { language: newLang } })
      );
    } catch {
      // storage unavailable
    }
  };

  useEffect(() => {
    const handleStorage = (event) => {
      if (event.key === LANGUAGE_STORAGE_KEY && event.newValue) {
        setLanguageState(event.newValue);
      }
    };

    const handleCustom = (event) => {
      if (event.detail?.language) {
        setLanguageState(event.detail.language);
      }
    };

    window.addEventListener("storage", handleStorage);
    window.addEventListener("aven:language-changed", handleCustom);
    return () => {
      window.removeEventListener("storage", handleStorage);
      window.removeEventListener("aven:language-changed", handleCustom);
    };
  }, []);

  return (
    <LanguageContext.Provider
      value={{
        language,
        setLanguage,
        availableLanguages: SUPPORTED_LANGUAGES,
        t,
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error("useLanguage must be used within a LanguageProvider");
  }
  return context;
}
