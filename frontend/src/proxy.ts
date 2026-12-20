import { NextResponse, type NextRequest } from "next/server";

import { ACCESS, ACCESS_OPTIONS, API_URL, LONG_OPTIONS, REFRESH, type Tokens } from "@/lib/cookies";
import { LOCALE_HEADER, PATH_HEADER, withoutLocale } from "@/lib/i18n/core";
import { REFERRAL, REFERRAL_MAX_AGE, STORE_DOMAIN, sellerSlugFromHost } from "@/lib/seller";
import { forwardedFor } from "@/lib/visitor";

export async function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const path = withoutLocale(pathname);
  const prefixed = path !== pathname;
  // Bound to another host name than the one in request.url (next dev -H 127.0.0.1), the server
  // sends the rewrite below back to itself: without /en, but with the language already set.
  const english = prefixed || request.headers.get(LOCALE_HEADER) === "en";
  // The back office exists in French only.
  if (prefixed && /^\/admin(\/|$)/.test(path)) {
    return NextResponse.redirect(new URL(path + search, request.url));
  }
  // A prefetch only needs its address understood.
  const prefetch = request.headers.has("next-router-prefetch");
  const tokens = prefetch ? null : await renewSession(request);

  const headers = new Headers(request.headers);
  headers.set(LOCALE_HEADER, english ? "en" : "fr");
  headers.set(PATH_HEADER, path);
  // /en/produits shows the page of /produits: one page per address, in two languages.
  const response = prefixed
    ? NextResponse.rewrite(new URL(path + search, request.url), { request: { headers } })
    : NextResponse.next({ request: { headers } });
  if (tokens) {
    response.cookies.set(ACCESS, tokens.access_token, ACCESS_OPTIONS);
    response.cookies.set(REFRESH, tokens.refresh_token, LONG_OPTIONS);
  }
  if (!prefetch) await rememberSeller(request, response);
  return response;
}

// Renews an expired access token before the page renders. A failure leaves cookies untouched:
// refresh tokens are single-use, so a parallel request may already have renewed them.
async function renewSession(request: NextRequest): Promise<Tokens | null> {
  const refresh = request.cookies.get(REFRESH)?.value;
  if (request.cookies.has(ACCESS) || !refresh) return null;

  const renewed = await fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { Authorization: `Bearer ${refresh}`, ...forwardedFor(request.headers) },
    cache: "no-store",
  }).catch(() => null);
  if (!renewed?.ok) return null;

  const tokens = (await renewed.json()) as Tokens;
  request.cookies.set(ACCESS, tokens.access_token);
  request.cookies.set(REFRESH, tokens.refresh_token);
  return tokens;
}

// A visit through a seller's link is remembered 30 days; the last link visited wins.
async function rememberSeller(request: NextRequest, response: NextResponse) {
  const slug = sellerSlugFromHost(request.headers.get("host"));
  if (!slug || request.cookies.get(REFERRAL)?.value === slug) return;
  const known = await fetch(`${API_URL}/sellers/${slug}`, {
    headers: forwardedFor(request.headers),
    cache: "no-store",
  }).catch(() => null);
  if (!known?.ok) return;

  const root = STORE_DOMAIN.split(":")[0];
  response.cookies.set(REFERRAL, slug, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.COOKIE_SECURE === "true",
    path: "/",
    maxAge: REFERRAL_MAX_AGE,
    // Shared with the main domain, except on localhost where browsers refuse it.
    ...(root.includes(".") ? { domain: `.${root}` } : {}),
  });
}

export const config = {
  matcher: [
    {
      source: "/((?!_next|demo|fonds|media|mesure|webhooks|favicon.ico|robots.txt|sitemap.xml).*)",
      missing: [{ type: "header", key: "next-router-prefetch" }],
    },
    "/en",
    "/en/:path*",
  ],
};
