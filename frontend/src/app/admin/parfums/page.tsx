import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm } from "@/components/stats/period";
import { Notice } from "@/components/ui/form";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Tableau de bord parfums" };

interface Line {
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

interface Report {
  start: string;
  end: string;
  currency: string;
  missing_rates: string[];
  counts: Record<
    | "active_perfumes"
    | "out_of_stock"
    | "active_suppliers"
    | "pending_orders"
    | "shipped_orders"
    | "blocked_orders"
    | "open_supplier_orders",
    number
  >;
  products: Line[];
  brands: Line[];
  countries: Line[];
  suppliers: Line[];
}

const COUNTS = [
  ["active_perfumes", "Parfums en vente", "/admin/produits"],
  ["out_of_stock", "En rupture", "/admin/produits"],
  ["active_suppliers", "Fournisseurs actifs", "/admin/fournisseurs"],
  ["pending_orders", "Commandes à expédier", "/admin/commandes"],
  ["open_supplier_orders", "Commandes fournisseurs en cours", "/admin/commandes"],
  ["shipped_orders", "Commandes expédiées", "/admin/commandes"],
  ["blocked_orders", "Commandes bloquées", "/admin/commandes"],
] as const;
const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };

function Table({
  title,
  lines,
  money,
  label = (line) => line.label,
  suppliers = false,
}: {
  title: string;
  lines: Line[];
  money: (value: string) => string;
  label?: (line: Line) => string;
  suppliers?: boolean;
}) {
  const id = `table-${title.toLowerCase().replace(/\W+/g, "-")}`;
  return (
    <section aria-labelledby={id} className="card min-w-0">
      <h2 id={id} className="titre-section px-4 pt-4">
        {title}
      </h2>
      {lines.length === 0 ? (
        <p className="px-4 pb-4 pt-2 text-sm text-muted">Aucune vente sur cette période.</p>
      ) : (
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
              {lines.slice(0, 20).map((line, i) => (
                <tr key={`${line.label}-${i}`}>
                  <th scope="row" className="max-w-60 truncate px-4 py-2 text-left font-semibold">
                    {label(line)}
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
      )}
    </section>
  );
}

export default async function PerfumeDashboardPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  await requirePermission("orders.manage");
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const query = new URLSearchParams({
    currency,
    ...(params.start ? { start: params.start } : {}),
    ...(params.end ? { end: params.end } : {}),
  });
  const result = await api<Report>(`/admin/stats/fragrance?${query}`);
  if (!result.ok) {
    return (
      <>
        <PageHeader title="Parfums" />
        <Notice code={result.status === 422 ? "invalid_period" : result.code} />
        <Link href="/admin/parfums" className="btn btn-secondary">
          Revenir aux 30 derniers jours
        </Link>
      </>
    );
  }
  const report = result.data;
  const money = (value: string) => formatMoney(value, report.currency);

  return (
    <>
      <PageHeader title="Parfums" />
      <ul className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 xl:grid-cols-4">
        {COUNTS.map(([key, label, href]) => {
          const value = report.counts[key];
          const alarm = (key === "blocked_orders" || key === "out_of_stock") && value > 0;
          return (
            <li key={key}>
              <Link
                href={href}
                className={`card block p-4 sm:p-5 ${alarm ? "ring-2 ring-danger" : ""}`}
              >
                <span className="block text-sm font-semibold text-muted">{label}</span>
                <span
                  className={`mt-1 block font-display text-2xl font-bold tabular-nums sm:text-3xl ${alarm ? "text-danger" : ""}`}
                >
                  {value}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      <p className="-mt-5 mb-8 text-xs text-muted">
        Chiffres actuels, toutes dates confondues. Une commande bloquée attend une décision : un
        transporteur non approuvé, un fournisseur en échec ou un article indisponible.
      </p>

      <PeriodForm
        path="/admin/parfums"
        params={params}
        start={report.start}
        end={report.end}
        currency={currency}
      />
      <MissingRates rates={report.missing_rates} currency={report.currency} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Table title="Marge par parfum" lines={report.products} money={money} />
        <Table title="Marge par marque" lines={report.brands} money={money} />
        <Table
          title="Ventes par pays"
          lines={report.countries}
          money={money}
          label={(line) => COUNTRIES[line.label] ?? line.label}
        />
        <Table title="Fournisseurs" lines={report.suppliers} money={money} suppliers />
      </div>
      <p className="mt-4 text-xs text-muted">
        Ventes de parfums payées entre le {report.start} et le {report.end}. La marge brute retire
        le fournisseur et son port : ce n’est pas un bénéfice net.
      </p>
    </>
  );
}
