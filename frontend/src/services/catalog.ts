import type { Brand, Category, Product, ProductPage } from "@/types/catalog";

// Server-side only: the browser never calls the API directly from these pages.
const API_URL = process.env.API_URL ?? "http://127.0.0.1:5000/api/v1";

async function get<T>(path: string): Promise<T | null> {
  const response = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`API ${response.status} sur ${path}`);
  return (await response.json()) as T;
}

export async function searchProducts(params: Record<string, string>): Promise<ProductPage> {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== ""));
  return (await get<ProductPage>(`/products?${query}`)) ?? { items: [], total: 0 };
}

export function getProduct(slug: string, currency: string): Promise<Product | null> {
  return get<Product>(`/products/${encodeURIComponent(slug)}?currency=${currency}`);
}

export async function getBrands(): Promise<Brand[]> {
  return (await get<{ items: Brand[] }>("/brands"))?.items ?? [];
}

export async function getCategories(): Promise<Category[]> {
  return (await get<{ items: Category[] }>("/categories"))?.items ?? [];
}
