"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
export async function becomeSeller(form: FormData) {
  const result = await api("/account/seller", {
    method: "POST",
    body: {
      display_name: String(form.get("display_name") ?? ""),
      slug: String(form.get("slug") ?? "").trim().toLowerCase(),
    },
  });
  if (result.ok) redirect("/vendeur?m=ok");
  redirect(`/vendeur?m=${result.code === "validation_error" ? "invalid_seller" : result.code}`);
}

export async function setCommission(form: FormData) {
  const result = await api("/admin/commission", {
    method: "PUT",
    body: { percent: String(form.get("percent") ?? "").replace(",", ".") },
  });
  const code = result.code === "validation_error" ? "invalid_commission" : result.code;
  redirect(`/admin/parametres?m=${result.ok ? "ok" : code}`);
}

export async function setSellerActive(form: FormData) {
  const result = await api(`/admin/sellers/${Number(form.get("seller_id"))}`, {
    method: "PATCH",
    body: { is_active: form.get("is_active") === "true" },
  });
  redirect(`/admin/vendeurs?m=${result.ok ? "ok" : result.code}`);
}
