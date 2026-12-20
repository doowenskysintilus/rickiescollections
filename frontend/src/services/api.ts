import { cookies } from "next/headers";

import { ACCESS, API_URL, CART } from "@/lib/cookies";
import { localize } from "@/lib/i18n/core";
import { getLocale } from "@/lib/i18n/server";
import { visitorHeaders } from "@/lib/visitor";

export interface ApiResult<T> {
  ok: boolean;
  status: number;
  code: string;
  data: T;
}

/** Calls the API on behalf of the current visitor (server side only). */
export async function api<T = unknown>(
  path: string,
  { method = "GET", body }: { method?: string; body?: unknown } = {},
): Promise<ApiResult<T>> {
  const jar = await cookies();
  const headers: Record<string, string> = await visitorHeaders();
  const access = jar.get(ACCESS)?.value;
  const cart = jar.get(CART)?.value;
  if (access) headers.Authorization = `Bearer ${access}`;
  if (cart) headers["X-Cart-Token"] = cart;
  // A file upload keeps the multipart type that fetch derives from the form.
  const upload = body instanceof FormData;
  if (body !== undefined && !upload) headers["Content-Type"] = "application/json";

  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: upload ? body : body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  return {
    ok: response.ok,
    status: response.status,
    code: (data as { code?: string } | null)?.code ?? "",
    data: localize(await getLocale(), data as T),
  };
}
