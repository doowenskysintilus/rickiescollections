"use server";

import { cookies } from "next/headers";

import {
  ACCESS,
  ACCESS_OPTIONS,
  API_URL,
  CART,
  LONG_OPTIONS,
  REFRESH,
  type Tokens,
} from "@/lib/cookies";
import { go } from "@/lib/i18n/server";
import { toCurrency } from "@/lib/params";
import { visitorHeaders } from "@/lib/visitor";
import { api } from "@/services/api";
import { getMe } from "@/services/session";

const text = (form: FormData, name: string) => String(form.get(name) ?? "");
// The page to return to with the result: only known pages, never a URL taken from the form.
const back = (form: FormData, fallback: string) =>
  form.get("back") === "/admin/compte" ? "/admin/compte" : fallback;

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

async function closeSession() {
  const jar = await cookies();
  jar.delete(ACCESS);
  jar.delete(REFRESH);
}

/** Returns the error code; a successful sign-in leaves the page. */
export async function login(form: FormData): Promise<string> {
  const result = await api<Tokens>("/auth/login", {
    method: "POST",
    body: {
      email: text(form, "email"),
      password: text(form, "password"),
      code: text(form, "code") || null,
    },
  });
  if (!result.ok) return result.code || "error";
  await openSession(result.data);
  const currency = text(form, "checkout");
  return go(currency ? `/commande?currency=${toCurrency(currency)}` : "/compte");
}

/** An e-mail instead of an account, to buy. Also corrects the one typed before. */
export async function continueAsGuest(form: FormData) {
  // A session that ended must not be sent: the API would refuse the whole request.
  if (!(await getMe())) await closeSession();
  const result = await api<Tokens>("/auth/guest", {
    method: "POST",
    body: { email: text(form, "email") },
  });
  const query = new URLSearchParams({ currency: toCurrency(text(form, "currency")) });
  if (result.ok) await openSession(result.data);
  else query.set("m", result.code === "validation_error" ? "invalid_email" : result.code);
  return go(`/commande?${query}`);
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
  if (!result.ok) return go(`/inscription?m=${result.code}`);
  await openSession(result.data);
  return go("/compte");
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
  return go("/");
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
  return go(`/compte?m=${result.ok ? "ok" : result.code}`);
}

export async function changePassword(form: FormData) {
  const result = await api("/account/password", {
    method: "POST",
    body: {
      current_password: text(form, "current_password"),
      new_password: text(form, "new_password"),
    },
  });
  if (!result.ok) return go(`${back(form, "/compte")}?m=${result.code}`);
  await closeSession(); // every session, including this one, is now invalid
  return go("/connexion?m=password_changed");
}

export async function forgotPassword(form: FormData) {
  const result = await api("/auth/password/forgot", {
    method: "POST",
    body: { email: text(form, "email") },
  });
  return go(`/mot-de-passe/oublie?m=${result.ok ? "reset_sent" : result.code}`);
}

export async function resetPassword(form: FormData) {
  const token = text(form, "token");
  const result = await api("/auth/password/reset", {
    method: "POST",
    body: { token, new_password: text(form, "new_password") },
  });
  if (!result.ok) {
    return go(`/mot-de-passe/nouveau?jeton=${encodeURIComponent(token)}&m=${result.code}`);
  }
  await closeSession();
  return go("/connexion?m=password_changed");
}

export async function verifyEmail(form: FormData) {
  const result = await api("/auth/email/verify", {
    method: "POST",
    body: { token: text(form, "token") },
  });
  return go(`/compte/confirmer?m=${result.ok ? "email_verified" : result.code}`);
}

export async function resendVerification() {
  const result = await api("/auth/email/resend", { method: "POST" });
  return go(`/compte?m=${result.ok ? "email_sent" : result.code}`);
}

export interface MfaSecret {
  secret: string;
  uri: string;
  qr: string;
}

export async function startMfa(): Promise<{ code: string; setup?: MfaSecret }> {
  const result = await api<MfaSecret>("/auth/mfa/setup", { method: "POST" });
  return result.ok ? { code: "", setup: result.data } : { code: result.code || "error" };
}

/** Returns the error code; on success every session ends, this one included. */
export async function enableMfa(form: FormData): Promise<string> {
  const result = await api("/auth/mfa/enable", {
    method: "POST",
    body: { code: text(form, "code") },
  });
  if (!result.ok) return result.code || "error";
  await closeSession();
  return go("/connexion?m=mfa_on");
}

export async function disableMfa(form: FormData) {
  const result = await api("/auth/mfa/disable", {
    method: "POST",
    body: { password: text(form, "password"), code: text(form, "code") },
  });
  if (!result.ok) return go(`${back(form, "/compte/securite")}?m=${result.code}`);
  await closeSession();
  return go("/connexion?m=mfa_off");
}
