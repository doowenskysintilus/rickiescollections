// Display formatting only: amounts are decimal strings computed by the API.
const money = new Map<string, Intl.NumberFormat>();

export function formatMoney(amount: string, currency: string): string {
  let format = money.get(currency);
  if (!format) {
    format = new Intl.NumberFormat("fr-CA", { style: "currency", currency });
    money.set(currency, format);
  }
  // Passing the string keeps the exact decimal value (no float round-trip).
  return format.format(amount as `${number}`);
}

const day = new Intl.DateTimeFormat("fr-CA", { dateStyle: "medium", timeZone: "UTC" });

export function formatDay(iso: string): string {
  return day.format(new Date(iso));
}
