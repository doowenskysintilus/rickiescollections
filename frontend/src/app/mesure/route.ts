import { API_URL } from "@/lib/env";
import { withoutLocale } from "@/lib/i18n/core";
import { forwardedFor } from "@/lib/visitor";

/** Passes a page view to the API, with the browser name the API needs to leave robots out. */
export async function POST(request: Request) {
  const visit = (await request.json().catch(() => null)) as Record<string, unknown> | null;
  if (typeof visit?.path !== "string") return new Response(null, { status: 400 });

  const from = URL.parse(String(visit.referrer ?? ""))?.host ?? "";
  const here = request.headers.get("host") ?? "";
  await fetch(`${API_URL}/visits`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "User-Agent": request.headers.get("user-agent") ?? "",
      ...forwardedFor(request.headers),
    },
    body: JSON.stringify({
      path: withoutLocale(visit.path).slice(0, 200),
      referrer: from === here ? "" : from.slice(0, 100),
      language: /^\/en(\/|$)/.test(visit.path) ? "en" : "fr",
    }),
    cache: "no-store",
  }).catch(() => null); // a missed count must not disturb anyone
  return new Response(null, { status: 204 });
}
