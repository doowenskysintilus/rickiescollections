import type { PublicBundle } from "@/types/bundles";
import type { Brand, Category, Product, ProductPage } from "@/types/catalog";
import type { CollectionPage, PublicCollection } from "@/types/collections";

import { API_URL } from "@/lib/env";
import { localize } from "@/lib/i18n/core";
import { getLocale } from "@/lib/i18n/server";
import { visitorHeaders } from "@/lib/visitor";
// Server-side only: the browser never calls the API directly from these pages.

async function get<T>(path: string): Promise<T | null> {
  const response = await fetch(`${API_URL}${path}`, {
    headers: await visitorHeaders(),
    cache: "no-store",
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`API ${response.status} sur ${path}`);
  return localize(await getLocale(), (await response.json()) as T);
}

export async function searchProducts(params: Record<string, string>): Promise<ProductPage> {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== ""));
  return (await get<ProductPage>(`/products?${query}`)) ?? { items: [], total: 0 };
}

export function getProduct(slug: string, currency: string): Promise<Product | null> {
  return get<Product>(`/products/${encodeURIComponent(slug)}?currency=${currency}`);
}

export async function getBundles(currency: string, q = ""): Promise<PublicBundle[]> {
  const query = new URLSearchParams({ currency, ...(q ? { q } : {}) });
  return (await get<{ items: PublicBundle[] }>(`/bundles?${query}`))?.items ?? [];
}

export function getBundle(slug: string, currency: string): Promise<PublicBundle | null> {
  return get<PublicBundle>(`/bundles/${encodeURIComponent(slug)}?currency=${currency}`);
}

export async function getCollections(currency: string): Promise<PublicCollection[]> {
  return (await get<{ items: PublicCollection[] }>(`/collections?currency=${currency}`))?.items ?? [];
}

export function getCollection(slug: string, currency: string): Promise<CollectionPage | null> {
  return get<CollectionPage>(`/collections/${encodeURIComponent(slug)}?currency=${currency}`);
}

export async function getBrands(): Promise<Brand[]> {
  return (await get<{ items: Brand[] }>("/brands"))?.items ?? [];
}

export async function getCategories(): Promise<Category[]> {
  return (await get<{ items: Category[] }>("/categories"))?.items ?? [];
}

export async function getSimilar(slug: string, currency: string): Promise<Product[]> {
  const path = `/products/${encodeURIComponent(slug)}/similar?currency=${currency}`;
  return (await get<{ items: Product[] }>(path))?.items ?? [];
}
