"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { getLocale, go } from "@/lib/i18n/server";
import { REFERRAL } from "@/lib/seller";
import { api } from "@/services/api";

const FIELDS = [
  "name",
  "line1",
  "line2",
  "city",
  "region",
  "postal_code",
  "country",
  "phone",
  "currency",
  "request_key",
];

/** Creates the order, then sends the customer to Stripe's payment page. */
export async function startCheckout(form: FormData) {
  const body: Record<string, string | boolean | null> = Object.fromEntries(
    FIELDS.map((name) => [name, String(form.get(name) ?? "").trim()]),
  );
  body.language = await getLocale();
  body.save_address = form.get("save_address") === "true";
  body.seller_slug = (await cookies()).get(REFERRAL)?.value ?? null;
  const result = await api<{ url: string }>("/checkout", { method: "POST", body });
  if (!result.ok) {
    const back = new URLSearchParams({
      currency: body.currency === "USD" ? "USD" : "CAD",
      adresse: String(form.get("adresse") ?? ""),
      m: result.code === "validation_error" ? "invalid_address" : result.code,
    });
    return go(`/commande?${back}`);
  }
  redirect(result.data.url);
}
