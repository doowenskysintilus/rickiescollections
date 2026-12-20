import type { MetadataRoute } from "next";

import { INFO_PAGES } from "@/lib/company";
import { localPath } from "@/lib/i18n/core";
import { SITE } from "@/lib/seo";
import { getBundles, getCategories, getCollections, searchProducts } from "@/services/catalog";
import { DEPARTMENTS } from "@/types/fashion";

export const dynamic = "force-dynamic";

const PAGE = 100; // the most the API gives at once

async function productPaths(): Promise<string[]> {
  const load = (page: number) =>
    searchProducts({ page: String(page), page_size: String(PAGE), sort: "recent" });
  const first = await load(1);
  const paths = first.items.map((p) => `/produits/${p.slug}`);
  // shortcut: one file holds 50 000 addresses, split it with generateSitemaps past 24 000 products
  for (let page = 2; page <= Math.ceil(first.total / PAGE); page++) {
    paths.push(...(await load(page)).items.map((p) => `/produits/${p.slug}`));
  }
  return paths;
}

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const [products, categories, collections, bundles] = await Promise.all([
    productPaths(),
    getCategories(),
    getCollections("CAD"),
    getBundles("CAD"),
  ]);
  const paths = [
    "/",
    "/produits",
    "/parfums",
    "/mode",
    "/ensembles",
    "/collections",
    "/marques",
    "/vendeur",
    ...INFO_PAGES.map(([path]) => path),
    ...Object.keys(DEPARTMENTS).map((key) => `/mode/${key}`),
    ...categories.map((c) => `/produits?category=${c.slug}`),
    ...collections.map((c) => `/collections/${c.slug}`),
    ...bundles.map((b) => `/ensembles/${b.slug}`),
    ...products,
  ];
  return paths.flatMap((path) => {
    const fr = SITE + path;
    const en = SITE + localPath("en", path);
    return [fr, en].map((url) => ({ url, alternates: { languages: { fr, en } } }));
  });
}
