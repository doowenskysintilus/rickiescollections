import type { Currency } from "@/types/catalog";

export type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export async function readParams(searchParams: SearchParams): Promise<Record<string, string>> {
  const entries = Object.entries(await searchParams);
  return Object.fromEntries(
    entries.map(([key, value]) => [key, (Array.isArray(value) ? value[0] : value) ?? ""]),
  );
}

export function toCurrency(value: string | undefined): Currency {
  return value === "USD" ? "USD" : "CAD";
}
