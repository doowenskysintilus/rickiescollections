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

export async function setSale(form: FormData) {
  const day = (name: string, time: string) => {
    const value = String(form.get(name) ?? "");
    return value ? `${value}T${time}Z` : null;
  };
  const result = await api(`/admin/variants/${Number(form.get("variant_id"))}/sale`, {
    method: "PUT",
    body: {
      sale_price: String(form.get("sale_price") ?? "").replace(",", "."),
      starts_at: day("starts_on", "00:00:00"),
      ends_at: day("ends_on", "23:59:59"),
    },
  });
  redirect(`/admin/promos?m=${result.ok ? "ok" : result.code}`);
}

export async function clearSale(form: FormData) {
  const result = await api(`/admin/variants/${Number(form.get("variant_id"))}/sale`, {
    method: "DELETE",
  });
  redirect(`/admin/promos?m=${result.ok ? "ok" : result.code}`);
}
