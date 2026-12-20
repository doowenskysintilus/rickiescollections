import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { use } from "react";

import { type Key, LOCALE_HEADER, type Locale, TRANSLATORS, localPath } from "@/lib/i18n/core";

const read = (incoming: Headers): Locale => (incoming.get(LOCALE_HEADER) === "en" ? "en" : "fr");

export const getLocale = async (): Promise<Locale> => read(await headers());

/** For async server code; components without async use `useT` from "#i18n". */
export const getT = async () => TRANSLATORS[await getLocale()];

export const useT = () => TRANSLATORS[read(use(headers()))];

/** `redirect` that keeps the visitor's language. */
export async function go(path: string): Promise<never> {
  redirect(localPath(await getLocale(), path));
}

/** `export const generateMetadata = titled("...")` for a page with a fixed title. */
export const titled = (title: Key, description?: Key) => async (): Promise<Metadata> => {
  const t = await getT();
  return { title: t(title), ...(description && { description: t(description) }) };
};
