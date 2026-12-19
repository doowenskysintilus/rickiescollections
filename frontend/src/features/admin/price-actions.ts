"use server";

import { redirect } from "next/navigation";

import { api } from "@/services/api";

// Authorization is enforced by the API on every call; these actions only forward the form.
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const decimal = (form: FormData, name: string) =>
  text(form, name).replace(/\s/g, "").replace(",", ".");
const PAGE = "/admin/prix";

function back(code: string, anchor = ""): never {
  redirect(`${PAGE}?m=${code}${anchor}`);
}

export async function setRates(form: FormData) {
  const eur = decimal(form, "eur");
  const result = await api("/admin/exchange-rates/cad", {
    method: "PUT",
    body: {
      usd: decimal(form, "usd"),
      ...(eur ? { eur } : {}),
      confirmed: form.get("confirmed") === "on",
    },
  });
  back(
    result.ok ? "ok" : result.code === "validation_error" ? "invalid_rate" : result.code,
    "#taux",
  );
}

export async function refreshRates() {
  const result = await api("/admin/exchange-rates/refresh", { method: "POST" });
  back(result.ok ? "ok" : result.code, "#taux");
}

export async function setCategoryMargin(form: FormData) {
  const percent = decimal(form, "percent");
  const result = await api(`/admin/categories/${Number(form.get("category_id"))}/margin`, {
    method: "PUT",
    body: { percent: percent || null },
  });
  back(
    result.ok ? "ok" : result.code === "validation_error" ? "invalid_margin" : result.code,
    "#marges",
  );
}

export async function applyPrices(form: FormData) {
  const prices = form
    .getAll("pick")
    .map(String)
    .map((value) => {
      const [variant, price] = value.split(":");
      return { variant_id: Number(variant), price };
    });
  if (prices.length === 0) back("nothing_picked", "#suggestions");
  const result = await api("/admin/pricing/apply", { method: "POST", body: { prices } });
  back(result.ok ? "ok" : result.code, "#suggestions");
}

export interface Quote {
  code: string;
  currency?: string;
  fx_rate?: string;
  target_margin_percent?: string;
  break_even_price?: string;
  minimum_selling_price?: string;
  analyzed_price?: string;
  extra_costs?: string;
  operating_costs?: string;
  advertising?: string;
  customs?: string;
  analysis?: Record<
    | "net_revenue"
    | "landed_cost"
    | "payment_fee"
    | "gross_profit"
    | "net_contribution"
    | "gross_margin_percent"
    | "commission"
    | "total_cost"
    | "estimated_profit",
    string
  >;
}

/** Returns the result so it shows beside the form, which keeps what was typed. */
export async function quotePrice(_previous: Quote | null, form: FormData): Promise<Quote> {
  const amount = (name: string) => decimal(form, name) || "0";
  const percent = (name: string) => {
    const value = decimal(form, name).replace("%", "");
    return value ? String(Number(value) / 100) : undefined;
  };
  const category = Number(form.get("category_id"));
  const listPrice = decimal(form, "list_price");
  const result = await api<Omit<Quote, "code">>("/admin/pricing/quote", {
    method: "POST",
    body: {
      supplier_cost: amount("supplier_cost"),
      supplier_shipping: amount("supplier_shipping"),
      supplier_currency: text(form, "supplier_currency"),
      selling_currency: text(form, "selling_currency"),
      personalization: amount("personalization"),
      packaging: amount("packaging"),
      operating_costs: amount("operating_costs"),
      advertising: amount("advertising"),
      import_fees: amount("import_fees"),
      duty_rate: percent("duty") ?? "0",
      with_commission: form.get("with_commission") === "on",
      tax_rate: percent("tax") ?? "0",
      ...(category ? { category_id: category } : {}),
      ...(percent("target") !== undefined ? { target_margin_rate: percent("target") } : {}),
      ...(listPrice ? { list_price: listPrice } : {}),
    },
  });
  if (!result.ok) {
    return {
      code: result.code === "validation_error" ? "invalid_quote" : result.code || "unknown",
    };
  }
  return { ...result.data, code: "ok" };
}
