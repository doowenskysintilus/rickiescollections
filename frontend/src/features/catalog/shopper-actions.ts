"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COMPARE, COMPARE_FASHION } from "@/lib/cookies";
import { go } from "@/lib/i18n/server";
import { api } from "@/services/api";

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
// Only our own pages: never a redirect to another site.
const back = (form: FormData) => {
  const path = text(form, "back");
  return path.startsWith("/") && !/^\/[/\\]/.test(path) ? path : "/";
};

const COMPARE_MAX = 4;

export async function toggleFavorite(form: FormData) {
  const product = Number(form.get("product_id"));
  const result = await api(`/account/favorites/${product}`, {
    method: text(form, "on") === "1" ? "DELETE" : "PUT",
  });
  if (result.status === 401) return go("/connexion");
  return go(back(form));
}

export async function saveReview(form: FormData) {
  const slug = encodeURIComponent(text(form, "slug"));
  const result = await api(`/products/${slug}/reviews/mine`, {
    method: "PUT",
    body: { rating: Number(form.get("rating")), comment: text(form, "comment") },
  });
  if (result.status === 401) return go("/connexion");
  return go(`/produits/${slug}?m=${result.ok ? "ok" : result.code}#avis`);
}

// Perfumes and fashion items are compared apart: each list has its own cookie and page.
const LISTS = {
  parfum: [COMPARE, "/parfums/comparer"],
  mode: [COMPARE_FASHION, "/mode/comparer"],
} as const;

function list(form: FormData) {
  return LISTS[text(form, "kind") === "mode" ? "mode" : "parfum"];
}

async function compared(cookie: string): Promise<string[]> {
  const raw = (await cookies()).get(cookie)?.value ?? "";
  return raw.split(",").filter(Boolean).slice(0, COMPARE_MAX);
}

export async function addToCompare(form: FormData) {
  const [cookie, page] = list(form);
  const slug = text(form, "slug");
  const slugs = [slug, ...(await compared(cookie)).filter((s) => s !== slug)].slice(0, COMPARE_MAX);
  (await cookies()).set(cookie, slugs.join(","), {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 24 * 60 * 60,
  });
  return go(page);
}

export async function removeFromCompare(form: FormData) {
  const [cookie, page] = list(form);
  const slug = text(form, "slug");
  const slugs = (await compared(cookie)).filter((s) => s !== slug);
  (await cookies()).set(cookie, slugs.join(","), { httpOnly: true, sameSite: "lax", path: "/" });
  return go(page);
}
