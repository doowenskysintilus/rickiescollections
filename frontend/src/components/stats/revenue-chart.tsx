import { useT } from "#i18n";


/** An amount per day or month: one series, so one color and no legend. */
export function RevenueChart({
  series,
  currency,
  title,
}: {
  series: { period: string; revenue: string }[];
  currency: string;
  title?: string;
}) {
  const t = useT();
  const day = new Intl.DateTimeFormat(t.tag, { day: "numeric", month: "short", timeZone: "UTC" });
  const month = new Intl.DateTimeFormat(t.tag, {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
  const label = (period: string) =>
    period.length === 7 ? month.format(new Date(`${period}-01`)) : day.format(new Date(period));
  const max = Math.max(...series.map((p) => Number(p.revenue)), 0);
  // A round top value for the scale: 1, 2 or 5 times a power of ten.
  const step = max > 0 ? 10 ** Math.floor(Math.log10(max)) : 1;
  const top = max > 0 ? ([1, 2, 5, 10].find((m) => m * step >= max) ?? 10) * step : 1;
  const ticks = [top, top / 2, 0];
  const marks = new Set([0, Math.floor((series.length - 1) / 2), series.length - 1]);

  return (
    <figure className="card p-5 sm:p-6">
      <figcaption className="mb-4 font-semibold">
        {series[0]?.period.length === 7
          ? t("{0} par mois", title ?? t("Chiffre d’affaires"))
          : t("{0} par jour", title ?? t("Chiffre d’affaires"))}
      </figcaption>
      <div className="grid grid-cols-[auto_1fr] gap-x-3">
        <div
          className="relative h-48 text-right text-xs tabular-nums text-muted"
          aria-hidden="true"
        >
          {ticks.map((tick, i) => (
            <span
              key={tick}
              className="absolute right-0 -translate-y-1/2 whitespace-nowrap"
              style={{ top: `${i * 50}%` }}
            >
              {t.money(String(tick), currency).replace(/,00(?=\s)|\.00$/, "")}
            </span>
          ))}
        </div>
        <div className="relative h-48 border-b border-line-fort">
          {[0, 50].map((top) => (
            <span
              key={top}
              aria-hidden="true"
              className="absolute inset-x-0 border-t border-dashed border-line"
              style={{ top: `${top}%` }}
            />
          ))}
          <ol
            className="absolute inset-0 flex items-end gap-[2px]"
            aria-label={t("Montants par période")}
          >
            {series.map((point, i) => {
              // Tooltips near an edge align to it so they stay inside the card.
              const align =
                i < series.length / 4
                  ? "left-0"
                  : i >= (series.length * 3) / 4
                    ? "right-0"
                    : "left-1/2 -translate-x-1/2";
              const height = (Number(point.revenue) / top) * 100;
              const text = `${t("{0} :", label(point.period))} ${t.money(point.revenue, currency)}`;
              return (
                <li
                  key={point.period}
                  className="group relative flex h-full min-w-0 flex-1 items-end"
                >
                  {/* The whole column is the hover and focus target, wider than the bar. */}
                  <span
                    tabIndex={0}
                    className="absolute inset-0 rounded-sm outline-offset-0 hover:bg-prune-pale/60 focus-visible:bg-prune-pale/60"
                  >
                    <span className="sr-only">{text}</span>
                  </span>
                  <span
                    aria-hidden="true"
                    className="pointer-events-none relative w-full rounded-t-[4px] bg-prune"
                    style={{ height: `${height}%`, minHeight: Number(point.revenue) > 0 ? 2 : 0 }}
                  />
                  <span
                    aria-hidden="true"
                    className={`pointer-events-none absolute bottom-full ${align} z-10 mb-1 hidden whitespace-nowrap rounded-control bg-ebene px-2.5 py-1.5 text-xs font-semibold text-white shadow-overlay group-hover:block group-focus-within:block`}
                  >
                    {text}
                  </span>
                </li>
              );
            })}
          </ol>
        </div>
        <span />
        <div className="relative mt-2 h-4 text-xs text-muted" aria-hidden="true">
          {series.map((point, i) =>
            marks.has(i) ? (
              <span
                key={point.period}
                className={`absolute whitespace-nowrap ${i === 0 ? "left-0" : i === series.length - 1 ? "right-0" : "-translate-x-1/2"}`}
                style={
                  i === 0 || i === series.length - 1
                    ? undefined
                    : { left: `${((i + 0.5) / series.length) * 100}%` }
                }
              >
                {label(point.period)}
              </span>
            ) : null,
          )}
        </div>
      </div>
    </figure>
  );
}
