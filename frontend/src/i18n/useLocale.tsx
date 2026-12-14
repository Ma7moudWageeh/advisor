import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { Locale, TranslationDictionary, translations } from "./translations";

interface LocaleContextType {
  locale: Locale;
  dir: "ltr" | "rtl";
  t: TranslationDictionary;
  setLocale: (locale: Locale) => void;
  toggleLocale: () => void;
}

const LocaleContext = createContext<LocaleContextType | undefined>(undefined);

export const LocaleProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [locale, setLocaleState] = useState<Locale>(() => {
    const saved = localStorage.getItem("advisor_locale");
    return saved === "ar" ? "ar" : "en";
  });

  const dir = locale === "ar" ? "rtl" : "ltr";
  const t = translations[locale];

  useEffect(() => {
    document.documentElement.dir = dir;
    document.documentElement.lang = locale;
    document.title = locale === "ar" ? "أدفايزر" : "AdVisor";
    localStorage.setItem("advisor_locale", locale);
  }, [locale, dir]);

  const setLocale = (newLocale: Locale) => {
    setLocaleState(newLocale);
  };

  const toggleLocale = () => {
    setLocaleState((prev) => (prev === "en" ? "ar" : "en"));
  };

  return (
    <LocaleContext.Provider value={{ locale, dir, t, setLocale, toggleLocale }}>
      {children}
    </LocaleContext.Provider>
  );
};

export function useLocale(): LocaleContextType {
  const context = useContext(LocaleContext);
  if (!context) {
    throw new Error("useLocale must be used within a LocaleProvider");
  }
  return context;
}
