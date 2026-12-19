import { NextResponse, type NextRequest } from "next/server";

import { ACCESS, ACCESS_OPTIONS, API_URL, LONG_OPTIONS, REFRESH, type Tokens } from "@/lib/cookies";
import { REFERRAL, REFERRAL_MAX_AGE, STORE_DOMAIN, sellerSlugFromHost } from "@/lib/seller";
import { forwardedFor } from "@/lib/visitor";

export async function proxy(request: NextRequest) {
  const response = await renewSession(request);
  await rememberSeller(request, response);
  return response;
}

// Renews an expired access token before the page renders. A failure leaves cookies untouched:
// refresh tokens are single-use, so a parallel request may already have renewed them.
async function renewSession(request: NextRequest): Promise<NextResponse> {
  const refresh = request.cookies.get(REFRESH)?.value;
  if (request.cookies.has(ACCESS) || !refresh) return NextResponse.next();

  const renewed = await fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { Authorization: `Bearer ${refresh}`, ...forwardedFor(request.headers) },
    cache: "no-store",
  }).catch(() => null);
  if (!renewed?.ok) return NextResponse.next();

  const tokens = (await renewed.json()) as Tokens;
  request.cookies.set(ACCESS, tokens.access_token);
  request.cookies.set(REFRESH, tokens.refresh_token);
  const response = NextResponse.next({ request });
  response.cookies.set(ACCESS, tokens.access_token, ACCESS_OPTIONS);
  response.cookies.set(REFRESH, tokens.refresh_token, LONG_OPTIONS);
  return response;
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
      source: "/((?!_next|demo|fonds|media|webhooks|favicon.ico).*)",
      missing: [{ type: "header", key: "next-router-prefetch" }],
    },
  ],
};
