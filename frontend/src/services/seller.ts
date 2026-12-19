import { headers } from "next/headers";
import { cache } from "react";

import { API_URL } from "@/lib/cookies";
import { sellerSlugFromHost } from "@/lib/seller";
import { forwardedFor } from "@/lib/visitor";

export interface StorefrontSeller {
  slug: string;
  display_name: string;
}

/** The seller whose link is being visited, if any. */
export const getStorefrontSeller = cache(async (): Promise<StorefrontSeller | null> => {
  const incoming = await headers();
  const slug = sellerSlugFromHost(incoming.get("host"));
  if (!slug) return null;
  const response = await fetch(`${API_URL}/sellers/${slug}`, {
    headers: forwardedFor(incoming),
    cache: "no-store",
  });
  return response.ok ? ((await response.json()) as StorefrontSeller) : null;
});
