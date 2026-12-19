import { headers } from "next/headers";

import { setting } from "@/lib/env";

// Shared with the API (same STOREFRONT_KEY): it proves that the forwarded address is genuine, so
// the API limits each shopper separately instead of the whole storefront server at once.
const KEY = setting("STOREFRONT_KEY", "");

/** The visitor's address, as added by the proxy in front of this server (Vercel, nginx...). */
export function forwardedFor(incoming: Headers): Record<string, string> {
  // The last X-Forwarded-For entry is the one our own proxy added: earlier ones can be forged.
  const address = incoming.get("x-forwarded-for")?.split(",").at(-1)?.trim() ?? "";
  return KEY && address ? { "X-Storefront-Key": KEY, "X-Client-IP": address } : {};
}

/** The same, for server components and server actions. */
export async function visitorHeaders(): Promise<Record<string, string>> {
  return forwardedFor(await headers());
}
