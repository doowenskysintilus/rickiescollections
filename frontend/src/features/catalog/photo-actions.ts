"use server";

import { toCurrency } from "@/lib/params";
import { api } from "@/services/api";
import type { Product } from "@/types/catalog";

export interface PhotoResult {
  items: Product[] | null;
  error: string;
  barcode?: string | null;
}

/** The photo only passes through: nothing is stored. */
export async function searchByPhoto(_: PhotoResult, form: FormData): Promise<PhotoResult> {
  const currency = toCurrency(String(form.get("currency")));
  const body = new FormData();
  body.set("photo", form.get("photo") ?? "");
  const result = await api<{ items: Product[]; barcode: string | null }>(
    `/products/by-photo?currency=${currency}`,
    {
      method: "POST",
      body,
    },
  ).catch(() => null);
  if (result?.ok) return { items: result.data.items, error: "", barcode: result.data.barcode };
  return {
    items: null,
    error:
      result?.status === 415
        ? "Cette photo n’a pas pu être lue. Essayez avec une photo JPEG, PNG ou WebP."
        : result?.status === 429
          ? "Beaucoup de recherches en ce moment. Réessayez dans une minute."
          : "La recherche par photo n’a pas répondu. Réessayez, ou cherchez avec des mots.",
  };
}
