"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

const decimal = (form: FormData, name: string) =>
  String(form.get(name) ?? "").trim().replace(",", ".");

export async function saveSettings(form: FormData) {
  const result = await api("/admin/settings", {
    method: "PUT",
    body: {
      payment_fee_percent: decimal(form, "payment_fee_percent"),
      payment_fee_fixed: decimal(form, "payment_fee_fixed"),
      min_margin_percent: decimal(form, "min_margin_percent"),
      shipping_flat_cad: decimal(form, "shipping_flat_cad"),
      shipping_flat_usd: decimal(form, "shipping_flat_usd"),
      automatic_tax: form.get("automatic_tax") === "on",
      exchange_rate_source: String(form.get("exchange_rate_source") ?? ""),
      payment_methods: form.getAll("payment_methods").map(String),
    },
  });
  const code = result.code === "validation_error" ? "invalid_settings" : result.code;
  redirect(`/admin/parametres?m=${result.ok ? "ok" : code}`);
}
