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

export async function chooseReward(form: FormData) {
  const id = Number(form.get("reward_id"));
  const result = await api(`/account/seller/rewards/${id}`, {
    method: "POST",
    body: { variant_ids: form.getAll("variant_ids").map(Number) },
  });
  return go(result.ok ? "/vendeur?m=reward_saved" : `/vendeur/cadeau/${id}?m=${result.code}`);
}

/** The editor sends the whole set of rules at once. */
export async function saveClasses(form: FormData) {
  const result = await api("/admin/seller-classes", {
    method: "PUT",
    body: JSON.parse(String(form.get("rules"))),
  });
  const code = result.code === "validation_error" ? "invalid_classes" : result.code;
  return go(`/admin/classes?m=${result.ok ? "ok" : code}`);
}

export async function setSellerClass(form: FormData) {
  const result = await api(`/admin/sellers/${Number(form.get("seller_id"))}/class`, {
    method: "PUT",
    body: { class_key: Number(form.get("class_key")), note: String(form.get("note") ?? "") },
  });
  return go(`/admin/vendeurs?m=${result.ok ? "ok" : result.code}`);
}

export async function setSellerActive(form: FormData) {
  const result = await api(`/admin/sellers/${Number(form.get("seller_id"))}`, {
    method: "PATCH",
    body: { is_active: form.get("is_active") === "true" },
  });
  return go(`/admin/vendeurs?m=${result.ok ? "ok" : result.code}`);
}

export async function recordPayout(form: FormData) {
  const result = await api(`/admin/sellers/${Number(form.get("seller_id"))}/payouts`, {
    method: "POST",
    body: {
      amount: String(form.get("amount") ?? ""),
      currency: String(form.get("currency") ?? ""),
      paid_on: String(form.get("paid_on") ?? ""),
      reference: String(form.get("reference") ?? ""),
    },
  });
  const code = result.code === "validation_error" ? "invalid_payout" : result.code;
  return go(`/admin/versements?m=${result.ok ? "ok" : code}`);
}

export async function removePayout(form: FormData) {
  const result = await api(`/admin/payouts/${Number(form.get("payout_id"))}`, { method: "DELETE" });
  return go(`/admin/versements?m=${result.ok ? "ok" : result.code}`);
}

/** Back to the same quarter. */
function backToRewards(form: FormData, result: { ok: boolean; code: string }) {
  const query = new URLSearchParams({
    period: String(form.get("period") ?? ""),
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
