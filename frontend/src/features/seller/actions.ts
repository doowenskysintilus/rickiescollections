"use server";


import { go } from "@/lib/i18n/server";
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
  if (result.ok) return go("/vendeur?m=ok");
  return go(`/vendeur?m=${result.code === "validation_error" ? "invalid_seller" : result.code}`);
}

export async function setCommission(form: FormData) {
  const result = await api("/admin/commission", {
    method: "PUT",
    body: { percent: String(form.get("percent") ?? "").replace(",", ".") },
  });
  const code = result.code === "validation_error" ? "invalid_commission" : result.code;
  return go(`/admin/parametres?m=${result.ok ? "ok" : code}`);
}

export async function setSellerActive(form: FormData) {
  const result = await api(`/admin/sellers/${Number(form.get("seller_id"))}`, {
    method: "PATCH",
    body: { is_active: form.get("is_active") === "true" },
  });
  return go(`/admin/vendeurs?m=${result.ok ? "ok" : result.code}`);
}

/** Back to the same quarter and ranking. */
function backToRewards(form: FormData, result: { ok: boolean; code: string }) {
  const query = new URLSearchParams({
    period: String(form.get("period") ?? ""),
    basis: String(form.get("basis") ?? ""),
    m: result.ok ? "ok" : result.code,
  });
  return go(`/admin/recompenses?${query}`);
}

export async function giveReward(form: FormData) {
  const result = await api("/admin/rewards", {
    method: "POST",
    body: {
      seller_id: Number(form.get("seller_id")),
      period: String(form.get("period") ?? ""),
      basis: String(form.get("basis") ?? ""),
      product_id: Number(form.get("product_id")),
    },
  });
  return backToRewards(form, result);
}

export async function setRewardDelivered(form: FormData) {
  const result = await api(`/admin/rewards/${Number(form.get("reward_id"))}`, {
    method: "PATCH",
    body: { delivered: form.get("delivered") === "true" },
  });
  return backToRewards(form, result);
}

export async function cancelReward(form: FormData) {
  const result = await api(`/admin/rewards/${Number(form.get("reward_id"))}`, { method: "DELETE" });
  return backToRewards(form, result);
}
