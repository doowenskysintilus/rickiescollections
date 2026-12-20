"use client";

import { createContext, useContext } from "react";

import { type Locale, TRANSLATORS } from "@/lib/i18n/core";

const Context = createContext<Locale>("fr");

export function LocaleProvider({ locale, children }: { locale: Locale; children: React.ReactNode }) {
  return <Context value={locale}>{children}</Context>;
}

export const useT = () => TRANSLATORS[useContext(Context)];
