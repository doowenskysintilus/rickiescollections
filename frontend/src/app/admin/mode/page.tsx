import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm } from "@/components/stats/period";
import { Notice } from "@/components/ui/form";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { RETURN_REASONS } from "@/lib/return-reasons";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Tableau de bord mode" };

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

interface Unavailable {
  product_id: number;
  product: string;
  sku: string;
  variant: string;
  size: string | null;
  color: string | null;
  offers: number;
}

interface Report {
  start: string;
  end: string;
  currency: string;
  missing_rates: string[];
  counts: Record<
    | "active_products"
    | "out_of_stock"
    | "unavailable_variants"
    | "active_suppliers"
    | "pending_orders"
    | "open_supplier_orders"
    | "shipped_orders"
    | "blocked_orders"
    | "open_returns",
    number
  >;
  sales: { revenue: string; cost: string; margin: string; items_sold: number; orders: number };
  products: Line[];
  brands: Line[];
  categories: Line[];
  countries: Line[];
  suppliers: Line[];
  unavailable: Unavailable[];
  return_reasons: { reason: string; requests: number }[];
}

const COUNTS = [
  ["active_products", "Articles en vente", "/admin/produits"],
  ["out_of_stock", "Articles en rupture", "#indisponibles"],
  ["unavailable_variants", "Tailles ou couleurs indisponibles", "#indisponibles"],
  ["active_suppliers", "Fournisseurs actifs", "/admin/fournisseurs"],
  ["pending_orders", "Commandes à expédier", "/admin/commandes"],
  ["open_supplier_orders", "Commandes fournisseurs en cours", "/admin/commandes"],
  ["shipped_orders", "Commandes expédiées", "/admin/commandes"],
  ["blocked_orders", "Commandes bloquées", "/admin/commandes"],
  ["open_returns", "Retours à traiter", "/admin/commandes"],
] as const;
const ALARMS = new Set(["out_of_stock", "unavailable_variants", "blocked_orders", "open_returns"]);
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
      )}
    </section>
  );
}

export default async function FashionDashboardPage({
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
  const result = await api<Report>(`/admin/stats/fashion?${query}`);
  if (!result.ok) {
    return (
      <>
        <PageHeader title="Mode" />
        <Notice code={result.status === 422 ? "invalid_period" : result.code} />
        <Link href="/admin/mode" className="btn btn-secondary">
          Revenir aux 30 derniers jours
        </Link>
      </>
    );
  }
  const report = result.data;
  const money = (value: string) => formatMoney(value, report.currency);
  const totals = [
    ["Chiffre d’affaires des articles", money(report.sales.revenue)],
    ["Coût fournisseurs et port", money(report.sales.cost)],
    ["Marge brute", money(report.sales.margin)],
    ["Articles vendus", String(report.sales.items_sold)],
    ["Commandes", String(report.sales.orders)],
  ];

  return (
    <>
      <PageHeader title="Mode" />
      <ul className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 xl:grid-cols-5">
        {COUNTS.map(([key, label, href]) => {
          const value = report.counts[key];
          const alarm = ALARMS.has(key) && value > 0;
          return (
            <li key={key}>
              <Link
                href={href}
                className={`card block h-full p-4 sm:p-5 ${alarm ? "ring-2 ring-danger" : ""}`}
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
        Chiffres actuels, toutes dates confondues. Une variante est indisponible quand aucun de ses
        fournisseurs ne l’a en stock.
      </p>

      <PeriodForm
        path="/admin/mode"
        params={params}
        start={report.start}
        end={report.end}
        currency={currency}
      />
      <MissingRates rates={report.missing_rates} currency={report.currency} />

      <dl className="card mb-5 grid grid-cols-2 gap-4 p-4 sm:grid-cols-5 sm:p-5">
        {totals.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="text-sm text-muted">{label}</dt>
            <dd
              className={`mt-1 font-display text-xl font-bold tabular-nums ${label === "Marge brute" && Number(report.sales.margin) < 0 ? "text-danger" : ""}`}
            >
              {value}
            </dd>
          </div>
        ))}
      </dl>

      <div className="grid gap-5 lg:grid-cols-2">
        <Table title="Articles les plus vendus" lines={report.products} money={money} />
        <Table title="Marques" lines={report.brands} money={money} />
        <Table title="Ventes par catégorie" lines={report.categories} money={money} />
        <Table
          title="Ventes par pays"
          lines={report.countries}
          money={money}
          label={(line) => COUNTRIES[line.label] ?? line.label}
        />
        <Table title="Fournisseurs" lines={report.suppliers} money={money} suppliers />
        <section aria-labelledby="motifs" className="card min-w-0 p-4">
          <h2 id="motifs" className="titre-section">
            Motifs de retour
          </h2>
          {report.return_reasons.length === 0 ? (
            <p className="pt-2 text-sm text-muted">Aucune demande de retour sur cette période.</p>
          ) : (
            <ul className="mt-2 divide-y divide-line text-sm">
              {report.return_reasons.map((row) => (
                <li key={row.reason} className="flex justify-between gap-4 py-2">
                  <span>{RETURN_REASONS[row.reason] ?? row.reason}</span>
                  <span className="font-semibold tabular-nums">{row.requests}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section aria-labelledby="indisponibles-titre" id="indisponibles" className="card mt-5 min-w-0">
        <h2 id="indisponibles-titre" className="titre-section px-4 pt-4">
          Variantes indisponibles
        </h2>
        {report.unavailable.length === 0 ? (
          <p className="px-4 pb-4 pt-2 text-sm text-muted">
            Toutes les tailles et couleurs en vente sont en stock chez un fournisseur.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="mt-2 w-full min-w-[36rem] text-sm">
              <thead className="border-b border-line text-left text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Article
                  </th>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Variante
                  </th>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Taille
                  </th>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Couleur
                  </th>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    SKU
                  </th>
                  <th scope="col" className="px-4 py-2 text-right font-semibold">
                    Offres
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {report.unavailable.map((row) => (
                  <tr key={row.sku}>
                    <th scope="row" className="px-4 py-2 text-left font-semibold">
                      <Link href={`/admin/produits/${row.product_id}`} className="lien">
                        {row.product}
                      </Link>
                    </th>
                    <td className="px-4 py-2">{row.variant}</td>
                    <td className="px-4 py-2">{row.size ?? "—"}</td>
                    <td className="px-4 py-2">{row.color ?? "—"}</td>
                    <td className="px-4 py-2 font-mono text-xs">{row.sku}</td>
                    <td className="px-4 py-2 text-right tabular-nums">
                      {row.offers === 0 ? <span className="text-danger">aucune</span> : row.offers}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <p className="mt-4 text-xs text-muted">
        Ventes de vêtements, chaussures, sacs et accessoires payées entre le {report.start} et le{" "}
        {report.end}. La marge brute retire le fournisseur et son port, mais pas les frais de
        paiement, les remboursements ni la publicité : ce n’est pas un bénéfice net.
      </p>
    </>
  );
}
