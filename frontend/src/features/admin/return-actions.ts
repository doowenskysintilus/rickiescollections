"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
const PAGE = "/admin/conditions-retour";

function back(code: string): never {
  redirect(`${PAGE}?m=${code}`);
}

export async function setReturnTerms(form: FormData) {
  const category = Number(form.get("category_id"));
  if (!category) back("invalid_category");
  const days = String(form.get("return_days") ?? "").trim();
  const result = await api(`/admin/categories/${category}/return-policy`, {
    method: "PUT",
    body: {
      return_days: days === "" ? null : Number(days),
      exchange_allowed: form.get("exchange_allowed") === "on",
      final_sale: form.get("final_sale") === "on",
      conditions: String(form.get("conditions") ?? "").trim(),
      conditions_en: String(form.get("conditions_en") ?? "").trim(),
    },
  });
  back(result.ok ? "ok" : result.code === "validation_error" ? "invalid_return_terms" : result.code);
}

export async function removeReturnTerms(form: FormData) {
  const result = await api(`/admin/categories/${Number(form.get("category_id"))}/return-policy`, {
    method: "DELETE",
  });
  back(result.ok ? "ok" : result.code);
}
