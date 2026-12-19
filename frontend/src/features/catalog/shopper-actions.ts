"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COMPARE } from "@/lib/cookies";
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
  if (result.status === 401) redirect("/connexion");
  redirect(back(form));
}

export async function saveReview(form: FormData) {
  const slug = encodeURIComponent(text(form, "slug"));
  const result = await api(`/products/${slug}/reviews/mine`, {
    method: "PUT",
    body: { rating: Number(form.get("rating")), comment: text(form, "comment") },
  });
  if (result.status === 401) redirect("/connexion");
  redirect(`/produits/${slug}?m=${result.ok ? "ok" : result.code}#avis`);
}

async function compared(): Promise<string[]> {
  const raw = (await cookies()).get(COMPARE)?.value ?? "";
  return raw.split(",").filter(Boolean).slice(0, COMPARE_MAX);
}

export async function addToCompare(form: FormData) {
  const slug = text(form, "slug");
  const list = [slug, ...(await compared()).filter((s) => s !== slug)].slice(0, COMPARE_MAX);
  (await cookies()).set(COMPARE, list.join(","), {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 24 * 60 * 60,
  });
  redirect("/parfums/comparer");
}

export async function removeFromCompare(form: FormData) {
  const slug = text(form, "slug");
  const list = (await compared()).filter((s) => s !== slug);
  (await cookies()).set(COMPARE, list.join(","), { httpOnly: true, sameSite: "lax", path: "/" });
  redirect("/parfums/comparer");
}
