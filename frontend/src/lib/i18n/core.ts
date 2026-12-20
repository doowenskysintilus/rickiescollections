import { EN } from "@/lib/i18n/en";

export const LOCALES = ["fr", "en"] as const;
export type Locale = (typeof LOCALES)[number];
/** The French text itself is the key: a text missing from the English list fails the type check. */
export type Key = keyof typeof EN;

/** Set by the proxy from the address: /en/... is English. */
export const LOCALE_HEADER = "x-locale";
export const PATH_HEADER = "x-path";

/** "/en/produits" -> "/produits". */
export const withoutLocale = (path: string) => path.replace(/^\/en(?=\/|$)/, "") || "/";

/** Adds the language to an address of the shop; the back office stays in French. */
export function localPath(locale: Locale, path: string): string {
  const ours = path.startsWith("/") && !path.startsWith("//");
  if (locale === "fr" || !ours || /^\/(en|admin)(?=[/?#]|$)/.test(path)) return path;
  return path === "/" ? "/en" : `/en${path}`;
}

/** The API sends `title` and `title_en`: the English one, when filled in, takes its place. */
export function localize<T>(locale: Locale, data: T): T {
  if (locale === "fr" || data === null || typeof data !== "object") return data;
  if (Array.isArray(data)) return data.map((item) => localize(locale, item)) as T;
  const source = data as Record<string, unknown>;
  return Object.fromEntries(
    Object.entries(source).map(([key, value]) => {
      // Photo descriptions exist in French only: without one, the page uses the product's name.
      if (key === "alt_text") return [key, null];
      const english = source[`${key}_en`];
      const filled = Array.isArray(english) ? english.length > 0 : Boolean(english);
      return [key, localize(locale, filled ? english : value)];
    }),
  ) as T;
}

// A currency sign that stays clear on both sides of the border: "$10.00" and "US$10.00".
const TAG = { fr: "fr-CA", en: "en-CA" } as const;
const formats = new Map<string, Intl.NumberFormat>();

function money(locale: Locale, amount: string, currency: string): string {
  const key = locale + currency;
  let format = formats.get(key);
  if (!format) {
    format = new Intl.NumberFormat(TAG[locale], { style: "currency", currency });
    formats.set(key, format);
  }
  // Passing the string keeps the exact decimal value (no float round-trip).
  return format.format(amount as `${number}`);
}

const DAY = Object.fromEntries(
  LOCALES.map((l) => [l, new Intl.DateTimeFormat(TAG[l], { dateStyle: "medium", timeZone: "UTC" })]),
);

export type Translate = ReturnType<typeof translator>;

export function translator(locale: Locale) {
  const find = (text: string) =>
    (locale === "en" && Object.hasOwn(EN, text) && EN[text as Key]) || text;
  const t = (text: Key, ...values: (string | number)[]) =>
    find(text).replace(/\{(\d)\}/g, (_, index) => String(values[Number(index)]));
  return Object.assign(t, {
    locale,
    tag: TAG[locale],
    /** A text only known when the page runs (a label from a list, a colour): French if unknown. */
    text: find,
    /** "Noir / 18 pouces" -> "Black / 18 inches": each part of an option is looked up apart. */
    variant: (name: string) =>
      locale === "fr"
        ? name
        : name
            .split(/( \/ |, | - | · )/)
            .map((part) => find(part).replace(/^(\d+) (pouces|po)$/, "$1 in"))
            .join(""),
    money: (amount: string, currency: string) => money(locale, amount, currency),
    day: (iso: string) => DAY[locale].format(new Date(iso)),
  });
}

export const TRANSLATORS = { fr: translator("fr"), en: translator("en") };
