import type { Metadata } from "next";

import { type Locale, localPath } from "@/lib/i18n/core";
import { STORE_DOMAIN } from "@/lib/seller";

/** The shop's own address: a seller's sub-domain shows the same pages and points here. */
export const SITE = `${STORE_DOMAIN.startsWith("localhost") ? "http" : "https"}://${STORE_DOMAIN}`;

/** Tells search engines which address to keep, and where the other language is. */
export function alternates(locale: Locale, path: string) {
  return {
    canonical: localPath(locale, path),
    languages: { fr: path, en: localPath("en", path), "x-default": path },
  };
}

/** The card shown when a link is shared: title and description come from the page itself. */
export function sharing(
  locale: Locale,
  path: string,
  image = "/fonds/extensions.jpg",
): Metadata["openGraph"] {
  return {
    type: "website",
    siteName: "Rickie Collection",
    locale: locale === "en" ? "en_CA" : "fr_CA",
    url: localPath(locale, path),
    images: [image],
  };
}

/** A description cut at a word, at the length search results show. */
export function summary(text: string): string | undefined {
  const line = text.replace(/\s+/g, " ").trim();
  return line.length <= 160 ? line || undefined : `${line.slice(0, 159).replace(/\s+\S*$/, "")}…`;
}
