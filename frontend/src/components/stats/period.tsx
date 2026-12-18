import Link from "next/link";

function isoDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function ranges(): { label: string; start: string; end: string }[] {
  const today = new Date();
  const back = (days: number) => isoDay(new Date(today.getTime() - days * 86_400_000));
  const end = isoDay(today);
  return [
    { label: "7 jours", start: back(6), end },
    { label: "30 jours", start: back(29), end },
    { label: "90 jours", start: back(89), end },
    { label: "12 mois", start: back(364), end },
    { label: "Cette année", start: `${today.getUTCFullYear()}-01-01`, end },
  ];
}

/** Preset periods, free dates and the currency, sent as a GET form to the same page. */
export function PeriodForm({
  path,
  params,
  start,
  end,
  currency,
}: {
  path: string;
  params: Record<string, string>;
  start: string;
  end: string;
  currency: string;
}) {
  return (
    <form action={path} className="card mb-6 flex flex-wrap items-end gap-3 p-4 sm:p-5">
      {params.vue && <input type="hidden" name="vue" value={params.vue} />}
      <nav aria-label="Périodes" className="flex w-full flex-wrap gap-2">
        {ranges().map((range) => (
          <Link
            key={range.label}
            href={`${path}?${new URLSearchParams({ ...params, start: range.start, end: range.end })}`}
            aria-current={range.start === start && range.end === end ? "true" : undefined}
            className="btn btn-secondary btn-sm aria-[current=true]:!border-prune aria-[current=true]:!bg-prune-pale aria-[current=true]:!text-prune"
          >
            {range.label}
          </Link>
        ))}
      </nav>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        Du
        <input
          type="date"
          name="start"
          defaultValue={start}
          key={start}
          className="input !w-auto"
        />
      </label>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        Au
        <input type="date" name="end" defaultValue={end} key={end} className="input !w-auto" />
      </label>
      <label className="flex flex-col gap-1 text-sm font-semibold">
        Devise
        <select name="currency" defaultValue={currency} key={currency} className="input !w-auto">
          <option value="CAD">CAD</option>
          <option value="USD">USD</option>
        </select>
      </label>
      <button type="submit" className="btn btn-primary btn-sm">
        Afficher
      </button>
    </form>
  );
}

function change(now: number, before: number): { text: string; tone: string } | null {
  if (before === 0) return null;
  const percent = ((now - before) / Math.abs(before)) * 100;
  const sign = percent > 0 ? "+" : percent < 0 ? "−" : "";
  return {
    text: `${sign}${Math.abs(percent).toFixed(0)} % vs période précédente`,
    tone: percent > 0 ? "text-succes" : percent < 0 ? "text-danger" : "text-muted",
  };
}

export interface Tile {
  label: string;
  value: string;
  now: number;
  before: number;
  hint?: string;
}

/** Key figures, each compared with the period of the same length just before. */
export function StatTiles({ tiles }: { tiles: Tile[] }) {
  return (
    <ul className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-3">
      {tiles.map((tile) => {
        const delta = change(tile.now, tile.before);
        return (
          <li key={tile.label} className="card p-4 sm:p-5">
            <span className="block text-sm font-semibold text-muted">{tile.label}</span>
            <span className="mt-1 block font-display text-2xl font-bold tabular-nums sm:text-3xl">
              {tile.value}
            </span>
            {delta && (
              <span className={`mt-1 block text-xs font-semibold ${delta.tone}`}>{delta.text}</span>
            )}
            {tile.hint && <span className="mt-1 block text-xs text-muted">{tile.hint}</span>}
          </li>
        );
      })}
    </ul>
  );
}

/** Currencies added without conversion because no exchange rate is recorded. */
export function MissingRates({
  rates,
  currency,
  children,
}: {
  rates: string[];
  currency: string;
  children?: React.ReactNode;
}) {
  if (rates.length === 0) return null;
  return (
    <p role="status" className="mb-6 rounded-control bg-alerte-pale px-4 py-3 text-sm text-alerte">
      Aucun taux de change enregistré de {rates.join(", ")} vers {currency} : ces montants sont
      additionnés sans conversion. {children}
    </p>
  );
}
