import { redirect } from "next/navigation";

import { api } from "@/services/api";

/**
 * Stripe sends the customer here. The API asks Stripe itself whether the money arrived, before
 * the result page (and the cart counter in its header) is rendered.
 */
export async function GET(request: Request) {
  const order = new URL(request.url).searchParams.get("order") ?? "";
  if (!/^[A-Z0-9-]{4,32}$/.test(order)) redirect("/compte/commandes");
  const result = await api(`/account/orders/${order}/confirm-payment`, { method: "POST" });
  if (result.status === 401) redirect("/connexion");
  redirect(`/commande/succes?order=${order}`);
}
