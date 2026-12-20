import type { MetadataRoute } from "next";

import { SITE } from "@/lib/seo";

export const dynamic = "force-dynamic"; // the domain comes from the server, not the build

// Personal pages, and the back office: nothing to find there.
const PRIVATE = ["/admin", "/compte", "/panier", "/commande", "/mot-de-passe"];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", disallow: PRIVATE.flatMap((path) => [path, `/en${path}`]) },
    sitemap: `${SITE}/sitemap.xml`,
  };
}
