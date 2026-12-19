// Cookie names and options shared by server actions and the proxy.
export const ACCESS = "hc_access";
export const REFRESH = "hc_refresh";
export const CART = "hc_cart";
// Up to four perfume slugs, comma-separated.
export const COMPARE = "hc_comparer";
// Up to four clothes, shoes, bags or accessories, the same way.
export const COMPARE_FASHION = "hc_comparer_mode";

export { API_URL } from "@/lib/env";

const BASE = {
  httpOnly: true,
  sameSite: "lax",
  secure: process.env.COOKIE_SECURE === "true",
  path: "/",
} as const;

// The access cookie expires slightly before the 15-minute token it holds.
export const ACCESS_OPTIONS = { ...BASE, maxAge: 14 * 60 };
export const LONG_OPTIONS = { ...BASE, maxAge: 30 * 24 * 60 * 60 };

export interface Tokens {
  access_token: string;
  refresh_token: string;
}
