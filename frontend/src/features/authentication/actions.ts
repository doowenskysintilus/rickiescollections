"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import {
  ACCESS,
  ACCESS_OPTIONS,
  API_URL,
  CART,
  LONG_OPTIONS,
  REFRESH,
  type Tokens,
} from "@/lib/cookies";
import { visitorHeaders } from "@/lib/visitor";
import { api } from "@/services/api";

const text = (form: FormData, name: string) => String(form.get(name) ?? "");

async function openSession(tokens: Tokens) {
  const jar = await cookies();
  jar.set(ACCESS, tokens.access_token, ACCESS_OPTIONS);
  jar.set(REFRESH, tokens.refresh_token, LONG_OPTIONS);
  // Attach a guest cart to the account right away.
  await fetch(`${API_URL}/cart`, {
    headers: {
      ...(await visitorHeaders()),
      Authorization: `Bearer ${tokens.access_token}`,
      "X-Cart-Token": jar.get(CART)?.value ?? "",
    },
    cache: "no-store",
  });
}

export async function login(form: FormData) {
  const result = await api<Tokens>("/auth/login", {
    method: "POST",
    body: { email: text(form, "email"), password: text(form, "password") },
  });
  if (!result.ok) redirect(`/connexion?m=${result.code}`);
  await openSession(result.data);
  redirect("/compte");
}

export async function register(form: FormData) {
  const result = await api<Tokens>("/auth/register", {
    method: "POST",
    body: {
      email: text(form, "email"),
      password: text(form, "password"),
      first_name: text(form, "first_name"),
      last_name: text(form, "last_name"),
    },
  });
  if (!result.ok) redirect(`/inscription?m=${result.code}`);
  await openSession(result.data);
  redirect("/compte");
}

export async function logout() {
  const jar = await cookies();
  for (const name of [ACCESS, REFRESH]) {
    const token = jar.get(name)?.value;
    if (token) {
      await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        headers: { ...(await visitorHeaders()), Authorization: `Bearer ${token}` },
        cache: "no-store",
      });
    }
    jar.delete(name);
  }
  jar.delete(CART);
  redirect("/");
}

export async function updateProfile(form: FormData) {
  const result = await api("/account/profile", {
    method: "PUT",
    body: {
      first_name: text(form, "first_name"),
      last_name: text(form, "last_name"),
      phone: text(form, "phone") || null,
      preferred_currency: text(form, "preferred_currency"),
    },
  });
  redirect(`/compte?m=${result.ok ? "ok" : result.code}`);
}

export async function changePassword(form: FormData) {
  const result = await api("/account/password", {
    method: "POST",
    body: {
      current_password: text(form, "current_password"),
      new_password: text(form, "new_password"),
    },
  });
  if (!result.ok) redirect(`/compte?m=${result.code}`);
  // Every session, including this one, is now invalid.
  const jar = await cookies();
  jar.delete(ACCESS);
  jar.delete(REFRESH);
  redirect("/connexion?m=ok");
}
