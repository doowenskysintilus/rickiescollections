import { cookies } from "next/headers";
import { cache } from "react";

import { ACCESS, CART } from "@/lib/cookies";
import { go } from "@/lib/i18n/server";
import { api } from "@/services/api";
import type { Cart, Me } from "@/types/shop";

export const getMe = cache(async (): Promise<Me | null> => {
  if (!(await cookies()).has(ACCESS)) return null;
  const result = await api<Me>("/auth/me");
  return result.ok ? result.data : null;
});

export async function requireUser(): Promise<Me> {
  return (await getMe()) ?? (await go("/connexion"));
}

export async function requirePermission(permission: string): Promise<Me> {
  const me = await requireUser();
  if (!me.permissions.includes(permission)) return go("/compte");
  if (me.mfa_missing) return go("/admin/compte?m=mfa_setup_required");
  return me;
}

export async function getCart(currency = "CAD"): Promise<Cart | null> {
  const jar = await cookies();
  if (!jar.has(CART) && !jar.has(ACCESS)) return null;
  const result = await api<Cart>(`/cart?currency=${currency}`);
  return result.ok ? result.data : null;
}
