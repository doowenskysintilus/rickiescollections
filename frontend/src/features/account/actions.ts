"use server";

import { cookies } from "next/headers";

import { ACCESS, CART, REFRESH } from "@/lib/cookies";
import { go } from "@/lib/i18n/server";
import { api } from "@/services/api";

const FIELDS = ["name", "line1", "line2", "city", "region", "postal_code", "country", "phone"];

export async function addAddress(form: FormData) {
  const result = await api("/account/addresses", {
    method: "POST",
    body: Object.fromEntries(FIELDS.map((name) => [name, String(form.get(name) ?? "").trim()])),
  });
  return go(`/compte/adresses?m=${result.ok ? "ok" : addressError(result.code)}`);
}

export async function removeAddress(form: FormData) {
  const result = await api(`/account/addresses/${Number(form.get("id"))}`, { method: "DELETE" });
  return go(`/compte/adresses?m=${result.ok ? "ok" : result.code}`);
}

// The general message speaks of passwords.
const addressError = (code: string) => (code === "validation_error" ? "invalid_address" : code);

export async function deleteAccount(form: FormData) {
  const result = await api("/account/delete", {
    method: "POST",
    body: {
      password: String(form.get("password") ?? ""),
      code: String(form.get("code") ?? ""),
    },
  });
  if (!result.ok) return go(`/compte?m=${result.code}`);
  const jar = await cookies();
  for (const name of [ACCESS, REFRESH, CART]) jar.delete(name);
  return go("/connexion?m=account_deleted");
}
