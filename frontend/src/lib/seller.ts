// A seller's link is a sub-domain of the shop: nadia.<STORE_DOMAIN>.
export const REFERRAL = "hc_ref";
export const REFERRAL_MAX_AGE = 30 * 24 * 60 * 60;

export const STORE_DOMAIN = process.env.STORE_DOMAIN ?? "localhost:3000";

const SLUG = /^[a-z0-9](?:[a-z0-9-]{1,38})[a-z0-9]$/;

export function sellerSlugFromHost(host: string | null): string | null {
  const name = host?.split(":")[0].toLowerCase() ?? "";
  const root = STORE_DOMAIN.split(":")[0];
  if (!name.endsWith(`.${root}`)) return null;
  const label = name.slice(0, -(root.length + 1));
  return SLUG.test(label) && label !== "www" ? label : null;
}

export function sellerLink(slug: string): string {
  const protocol = STORE_DOMAIN.startsWith("localhost") ? "http" : "https";
  return `${protocol}://${slug}.${STORE_DOMAIN}`;
}
