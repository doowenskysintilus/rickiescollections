import Link from "next/link";

export interface SalesLine {
  label: string;
  orders: number;
  quantity: number;
  revenue: string;
  cost: string;
  margin: string;
  supplier_orders?: number;
  delivered?: number;
  failed?: number;
}

const SHOWN = 5; // rows per table until « Voir les N »
const OPEN = 50;

/** One open table at a time, kept in the URL: the page stays server-rendered and shareable. */
export function moreLink(path: string, query: URLSearchParams, current: string | undefined) {
  return (name: string) => {
    const open = current === name;
    const next = new URLSearchParams(query);
    if (!open) next.set("voir", name);
    return { open, href: `${path}?${next}#${name}` };
  };
}

export function SalesTable({
  name,
  title,
  lines,
  money,
  more,
  label = (line) => line.label,
  suppliers = false,
}: {
  name: string;
  title: string;
  lines: SalesLine[];
  money: (value: string) => string;
  more: { open: boolean; href: string };
  label?: (line: SalesLine) => string;
  suppliers?: boolean;
}) {
  const id = `table-${name}`;
  const rows = lines.slice(0, more.open ? OPEN : SHOWN);
  return (
    <section aria-labelledby={id} id={name} className="card min-w-0 scroll-mt-24">
      <h2 id={id} className="titre-section px-4 pt-4">
        {title}
      </h2>
      {lines.length === 0 ? (
        <p className="px-4 pb-4 pt-2 text-sm text-muted">Aucune vente sur cette période.</p>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="mt-2 w-full min-w-[30rem] text-sm">
              <thead className="border-b border-line text-left text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Nom
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-semibold">
                    Vendus
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-semibold">
                    Chiffre d’affaires
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-semibold">
                    Marge brute
                  </th>
                  {suppliers && (
                    <th scope="col" className="px-4 py-2 text-right font-semibold">
                      Livrées / échecs
                    </th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((line, i) => (
                  <tr key={`${line.label}-${i}`}>
                    <th scope="row" className="max-w-72 truncate px-4 py-2 text-left font-semibold">
                      <span title={label(line)}>{label(line)}</span>
                    </th>
                    <td className="px-4 py-2 text-right tabular-nums">{line.quantity}</td>
                    <td className="px-4 py-2 text-right tabular-nums">{money(line.revenue)}</td>
                    <td
                      className={`px-4 py-2 text-right font-semibold tabular-nums ${Number(line.margin) < 0 ? "text-danger" : ""}`}
                    >
                      {money(line.margin)}
                    </td>
                    {suppliers && (
                      <td className="px-4 py-2 text-right tabular-nums">
                        {line.delivered ?? 0} / {line.failed ?? 0}
                        <span className="block text-xs text-muted">
                          sur {line.supplier_orders ?? 0}
                        </span>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lines.length > SHOWN && (
            <p className="border-t border-line px-4 py-2 text-sm">
              <Link href={more.href} scroll={false} className="lien inline-block py-1">
                {more.open ? "Voir moins" : `Voir les ${Math.min(lines.length, OPEN)}`}
              </Link>
            </p>
          )}
        </>
      )}
    </section>
  );
}

/** Counters that need someone: only the non-zero ones, or one sentence when all are zero. */
export function ToDo<K extends string>({
  items,
  counts,
  urgent,
  calm,
}: {
  items: [K, string, string][];
  counts: Record<K, number>;
  urgent: Set<K>;
  calm: string;
}) {
  const todo = items.filter(([key]) => counts[key] > 0);
  return (
    <section aria-labelledby="a-traiter" className="mb-6">
      <h2 id="a-traiter" className="titre-section">
        À traiter
      </h2>
      {todo.length === 0 ? (
        <p className="card mt-3 p-4 text-sm text-muted">{calm}</p>
      ) : (
        <ul className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
          {todo.map(([key, label, href]) => (
            <li key={key}>
              <Link
                href={href}
                className={`card block h-full p-4 ${urgent.has(key) ? "ring-2 ring-danger" : ""}`}
              >
                <span className="block text-sm font-semibold text-muted">{label}</span>
                <span
                  className={`mt-1 block font-display text-2xl font-bold tabular-nums sm:text-3xl ${urgent.has(key) ? "text-danger" : ""}`}
                >
                  {counts[key]}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function Activity<K extends string>({
  items,
  counts,
}: {
  items: [K, string][];
  counts: Record<K, number>;
}) {
  return (
    <dl className="mb-8 flex flex-wrap gap-x-8 gap-y-2 text-sm">
      {items.map(([key, label]) => (
        <div key={key} className="flex items-baseline gap-2">
          <dt className="text-muted">{label}</dt>
          <dd className="font-semibold tabular-nums">{counts[key]}</dd>
        </div>
      ))}
    </dl>
  );
}
