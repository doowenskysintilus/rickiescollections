"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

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
  const body: Record<string, string | null> = Object.fromEntries(
    FIELDS.map((name) => [name, String(form.get(name) ?? "").trim()]),
  );
  body.seller_slug = (await cookies()).get(REFERRAL)?.value ?? null;
  const result = await api<{ url: string }>("/checkout", { method: "POST", body });
  if (!result.ok) {
    redirect(`/commande?currency=${body.currency === "USD" ? "USD" : "CAD"}&m=${result.code}`);
  }
  redirect(result.data.url);
}
