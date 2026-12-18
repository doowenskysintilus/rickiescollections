"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
export async function updateUser(form: FormData) {
  const active = form.get("is_active");
  const result = await api(`/admin/users/${Number(form.get("user_id"))}`, {
    method: "PATCH",
    body:
      active === null
        ? { roles: form.getAll("roles").map(String) }
        : { is_active: active === "true" },
  });
  redirect(`/admin/utilisateurs?m=${result.ok ? "ok" : result.code}`);
}

/** The percentage and dates of a sale form, or null when the percentage is out of range. */
function saleBody(form: FormData) {
  const day = (name: string, time: string) => {
    const value = String(form.get(name) ?? "");
    return value ? `${value}T${time}Z` : null;
  };
  const percent = String(form.get("percent") ?? "")
    .replace(",", ".")
    .replace("%", "")
    .trim();
  // Checked here too so a typo gets the sale message, not the generic validation one.
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(percent) || Number(percent) <= 0) return null;
  return { percent, starts_at: day("starts_on", "00:00:00"), ends_at: day("ends_on", "23:59:59") };
}

export async function setSale(form: FormData) {
  const body = saleBody(form);
  if (!body) redirect("/admin/promos?m=invalid_sale_price");
  const result = await api(`/admin/variants/${Number(form.get("variant_id"))}/sale`, {
    method: "PUT",
    body,
  });
  redirect(`/admin/promos?m=${result.ok ? "ok" : result.code}`);
}

export async function setGroupSale(form: FormData) {
  const body = saleBody(form);
  if (!body) redirect("/admin/promos?m=invalid_sale_price");
  const result = await api("/admin/sales/group", {
    method: "PUT",
    body: { ...body, target: String(form.get("target")) },
  });
  redirect(result.ok ? "/admin/promos?vue=actives&m=ok" : `/admin/promos?m=${result.code}`);
}

export async function clearGroupSale(form: FormData) {
  const result = await api("/admin/sales/group/clear", {
    method: "POST",
    body: { target: String(form.get("target")) },
  });
  redirect(`/admin/promos?m=${result.ok ? "ok" : result.code}`);
}

export async function clearSale(form: FormData) {
  const result = await api(`/admin/variants/${Number(form.get("variant_id"))}/sale`, {
    method: "DELETE",
  });
  redirect(`/admin/promos?m=${result.ok ? "ok" : result.code}`);
}
