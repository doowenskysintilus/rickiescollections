import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm, StatTiles, type Tile } from "@/components/stats/period";
import { RevenueChart } from "@/components/stats/revenue-chart";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { PRODUCT_TYPES } from "@/types/catalog";

export const metadata: Metadata = { title: "Statistiques" };

type Summary = Record<
  | "revenue"
  | "average_order"
  | "goods_revenue"
  | "supplier_cost"
  | "commissions"
  | "gifts"
  | "refunds"
  | "gross_margin"
  | "supplier_shipping"
  | "packaging_cost"
  | "payment_fees"
  | "margin_after_costs",
  string
> &
  Record<"orders" | "items_sold" | "new_customers", number>;

interface Line {
  label: string;
  orders: number;
  revenue: string;
  quantity?: number;
  cost?: string;
  margin?: string;
  email?: string;
  commission?: string;
  gifts?: string;
  last_order?: string;
}

const VIEWS = {
  products: "Produits",
  families: "Familles",
  categories: "Catégories",
  types: "Types de produit",
  brands: "Marques",
  suppliers: "Fournisseurs",
  countries: "Pays",
  sellers: "Vendeurs",
  customers: "Clients",
} as const;
type View = keyof typeof VIEWS;

type Report = {
  start: string;
  end: string;
  currency: string;
  missing_rates: string[];
  summary: Summary;
  previous: Summary;
  series: { period: string; revenue: string }[];
} & Record<View, Line[]>;

interface Visits {
  views: number;
  visitors: number;
  pages: VisitLine[];
  referrers: VisitLine[];
  languages: VisitLine[];
}
interface VisitLine {
  label: string;
  views: number;
  visitors: number;
}

const LANGUAGES: Record<string, string> = { fr: "Français", en: "Anglais" };

/** Where visitors come from and what they look at, over the period of the page. */
function VisitTable({ title, lines }: { title: string; lines: VisitLine[] }) {
  return (
    <div className="card min-w-0 overflow-x-auto">
      <table className="w-full text-sm">
        <caption className="px-4 pt-4 text-left font-semibold">{title}</caption>
        <thead className="border-b border-line text-left text-muted">
          <tr>
            <th scope="col" className="px-4 py-2 font-semibold">
              <span className="sr-only">Nom</span>
            </th>
            <th scope="col" className="px-4 py-2 text-right font-semibold">
              Visiteurs
            </th>
            <th scope="col" className="px-4 py-2 text-right font-semibold">
              Pages vues
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {lines.slice(0, 10).map((line) => (
            <tr key={line.label}>
              <th scope="row" className="max-w-56 truncate px-4 py-2 text-left font-semibold">
                <span title={line.label}>{line.label}</span>
              </th>
              <td className="px-4 py-2 text-right tabular-nums">{line.visitors}</td>
              <td className="px-4 py-2 text-right tabular-nums">{line.views}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const ROWS = 20;
const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };

export default async function StatsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("orders.manage");
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const view: View = params.vue in VIEWS ? (params.vue as View) : "products";
  const query = new URLSearchParams({
    currency,
    ...(params.start ? { start: params.start } : {}),
    ...(params.end ? { end: params.end } : {}),
  });
  const result = await api<Report>(`/admin/stats?${query}`);
  if (!result.ok) {
    return (
      <>
        <PageHeader title="Statistiques" />
        <Notice code={result.status === 422 ? "invalid_period" : result.code} />
        <Link href="/admin/statistiques" className="btn btn-secondary">
          Revenir aux 30 derniers jours
        </Link>
      </>
    );
  }
  const report = result.data;
  const { summary, previous } = report;
  const visits = await api<Visits>(
    `/admin/stats/visits?start=${report.start}&end=${report.end}`,
  );
  const money = (value: string) => formatMoney(value, report.currency);
  const href = (changes: Record<string, string>) =>
    `/admin/statistiques?${new URLSearchParams({ ...params, ...changes })}`;

  const tiles: Tile[] = [
    {
      label: "Chiffre d’affaires",
      value: money(summary.revenue),
      now: +summary.revenue,
      before: +previous.revenue,
      hint: "Commandes payées, livraison comprise",
    },
    {
      label: "Commandes",
      value: String(summary.orders),
      now: summary.orders,
      before: previous.orders,
    },
    {
      label: "Panier moyen",
      value: money(summary.average_order),
      now: +summary.average_order,
      before: +previous.average_order,
    },
    {
      label: "Articles vendus",
      value: String(summary.items_sold),
      now: summary.items_sold,
      before: previous.items_sold,
    },
    {
      label: "Marge brute",
      value: money(summary.gross_margin),
      now: +summary.gross_margin,
      before: +previous.gross_margin,
      hint: "Articles − fournisseurs et leur port. Pas un bénéfice.",
    },
    {
      label: "Marge après frais",
      value: money(summary.margin_after_costs),
      now: +summary.margin_after_costs,
      before: +previous.margin_after_costs,
      hint: "Après emballage, frais de paiement, commissions, cadeaux et remboursements",
    },
    {
      label: "Coût fournisseurs",
      value: money(summary.supplier_cost),
      now: +summary.supplier_cost,
      before: +previous.supplier_cost,
      hint: `Plus ${money(summary.supplier_shipping)} de port`,
    },
    {
      label: "Frais de paiement estimés",
      value: money(summary.payment_fees),
      now: +summary.payment_fees,
      before: +previous.payment_fees,
      hint: "Selon le barème configuré",
    },
    {
      label: "Commissions vendeurs",
      value: money(summary.commissions),
      now: +summary.commissions,
      before: +previous.commissions,
    },
    {
      label: "Cadeaux aux vendeurs",
      value: money(summary.gifts),
      now: +summary.gifts,
      before: +previous.gifts,
      hint: "Offerts sur la période",
    },
    {
      label: "Remboursements",
      value: money(summary.refunds),
      now: +summary.refunds,
      before: +previous.refunds,
    },
    {
      label: "Nouveaux clients",
      value: String(summary.new_customers),
      now: summary.new_customers,
      before: previous.new_customers,
    },
  ];

  const lines = report[view];
  const people = view === "sellers" || view === "customers";
  const pages = Math.max(1, Math.ceil(lines.length / ROWS));
  const page = Math.min(Math.max(Number(params.page) || 1, 1), pages);
  const total = lines.reduce((sum, line) => sum + Number(line.revenue), 0);
  const name = (line: Line) =>
    view === "types"
      ? (PRODUCT_TYPES[line.label as keyof typeof PRODUCT_TYPES] ?? line.label)
      : view === "countries"
        ? (COUNTRIES[line.label] ?? line.label)
        : line.label;

  return (
    <>
      <PageHeader title="Statistiques" />

      <PeriodForm
        path="/admin/statistiques"
        params={{ ...params, vue: view }}
        start={report.start}
        end={report.end}
        currency={currency}
      />
      <MissingRates rates={report.missing_rates} currency={report.currency}>
        Ajoutez le taux dans{" "}
        <Link href="/admin/prix#taux" className="lien">
          Prix
        </Link>
        .
      </MissingRates>
      <StatTiles tiles={tiles} />

      <div className="mb-8">
        <RevenueChart series={report.series} currency={report.currency} />
      </div>

      {visits.ok && (
        <section aria-labelledby="visites" className="mb-8">
          <h2 id="visites" className="titre-section mb-4">
            Visites du site
          </h2>
          {visits.data.visitors === 0 ? (
            <p className="card p-4 text-sm text-muted">Aucune visite comptée sur cette période.</p>
          ) : (
            <>
              <StatTiles
                tiles={[
                  { label: "Visiteurs", value: String(visits.data.visitors), now: 0, before: 0 },
                  { label: "Pages vues", value: String(visits.data.views), now: 0, before: 0 },
                  {
                    label: "Visiteurs qui achètent",
                    value: `${((summary.orders / visits.data.visitors) * 100).toLocaleString("fr-CA", { maximumFractionDigits: 1 })} %`,
                    now: 0,
                    before: 0,
                    hint: "Commandes payées ÷ visiteurs",
                  },
                ]}
              />
              <div className="grid items-start gap-4 xl:grid-cols-2">
                <VisitTable title="Pages les plus vues" lines={visits.data.pages} />
                {visits.data.referrers.length > 0 && (
                  <VisitTable title="Sites d’où ils viennent" lines={visits.data.referrers} />
                )}
                <VisitTable
                  title="Langue du site"
                  lines={visits.data.languages.map((line) => ({
                    ...line,
                    label: LANGUAGES[line.label] ?? line.label,
                  }))}
                />
              </div>
            </>
          )}
          <p className="mt-3 text-xs text-muted">
            Sans témoin ni adresse IP conservée : une personne qui revient un autre jour compte de
            nouveau. Les robots, l’équipe et les navigateurs qui refusent le suivi ne sont pas
            comptés.
          </p>
        </section>
      )}

      <nav aria-label="Détail par" className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
        {(Object.keys(VIEWS) as View[]).map((key) => (
          <Link
            key={key}
            href={href({ vue: key, page: "1" })}
            aria-current={key === view ? "page" : undefined}
            scroll={false}
            className="-mb-px whitespace-nowrap border-b-2 border-transparent px-3 py-2.5 text-sm font-semibold text-muted hover:text-ink aria-[current=page]:border-prune aria-[current=page]:text-prune"
          >
            {VIEWS[key]}
            <span className="ml-1.5 tabular-nums text-muted">{report[key].length}</span>
          </Link>
        ))}
      </nav>

      {lines.length === 0 ? (
        <EmptyState
          title={`Aucune vente pour « ${VIEWS[view]} » sur cette période`}
          detail="Choisissez une période plus longue."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[40rem] text-sm">
            <caption className="sr-only">
              {VIEWS[view]} du {report.start} au {report.end}, en {report.currency}
            </caption>
            <thead className="border-b border-line text-left text-muted">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">
                  {view === "countries" ? "Pays" : VIEWS[view].replace(/s$/, "")}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Commandes
                </th>
                {!people && (
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    Quantité
                  </th>
                )}
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Chiffre d’affaires
                </th>
                {people ? (
                  view === "sellers" ? (
                    <>
                      <th scope="col" className="px-4 py-3 text-right font-semibold">
                        Commission
                      </th>
                      <th scope="col" className="px-4 py-3 text-right font-semibold">
                        Cadeaux
                      </th>
                      <th scope="col" className="px-4 py-3 text-right font-semibold">
                        Coût total
                      </th>
                    </>
                  ) : (
                    <th scope="col" className="px-4 py-3 text-right font-semibold">
                      Dernier achat
                    </th>
                  )
                ) : (
                  <>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">
                      Coût
                    </th>
                    <th scope="col" className="px-4 py-3 text-right font-semibold">
                      Marge
                    </th>
                  </>
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {lines.slice((page - 1) * ROWS, page * ROWS).map((line, i) => {
                const share = total > 0 ? (Number(line.revenue) / total) * 100 : 0;
                return (
                  <tr key={`${line.label}-${i}`} className="hover:bg-canvas">
                    <th scope="row" className="max-w-72 px-4 py-3 text-left font-semibold">
                      <span className="block truncate">{name(line)}</span>
                      {line.email && (
                        <span className="block truncate font-normal text-muted">{line.email}</span>
                      )}
                      <span className="mt-1.5 block h-1 rounded-full bg-line" aria-hidden="true">
                        <span
                          className="block h-1 rounded-full bg-prune"
                          style={{ width: `${share}%` }}
                        />
                      </span>
                    </th>
                    <td className="px-4 py-3 text-right tabular-nums">{line.orders}</td>
                    {!people && (
                      <td className="px-4 py-3 text-right tabular-nums">{line.quantity}</td>
                    )}
                    <td className="px-4 py-3 text-right font-semibold tabular-nums">
                      {money(line.revenue)}
                      <span className="block text-xs font-normal text-muted">
                        {share.toFixed(0)} %
                      </span>
                    </td>
                    {view === "sellers" ? (
                      <>
                        <td className="px-4 py-3 text-right tabular-nums">
                          {money(line.commission ?? "0")}
                        </td>
                        <td className="px-4 py-3 text-right tabular-nums">
                          {money(line.gifts ?? "0")}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold tabular-nums">
                          {money(String(Number(line.commission ?? 0) + Number(line.gifts ?? 0)))}
                        </td>
                      </>
                    ) : people ? (
                      <td className="px-4 py-3 text-right tabular-nums">
                        {line.last_order
                          ? new Date(line.last_order).toLocaleDateString("fr-CA")
                          : "—"}
                      </td>
                    ) : (
                      <>
                        <td className="px-4 py-3 text-right tabular-nums">
                          {money(line.cost ?? "0")}
                        </td>
                        <td
                          className={`px-4 py-3 text-right font-semibold tabular-nums ${Number(line.margin) < 0 ? "text-danger" : ""}`}
                        >
                          {money(line.margin ?? "0")}
                        </td>
                      </>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
          {lines.length > ROWS && (
            <p className="border-t border-line px-4 py-3 text-sm text-muted">
              {lines.length} lignes, classées par chiffre d’affaires.
            </p>
          )}
        </div>
      )}
      <Pagination
        path="/admin/statistiques"
        params={{ ...params, vue: view }}
        total={lines.length}
        pageSize={ROWS}
      />
      <p className="mt-4 text-xs text-muted">
        Commandes payées entre le {report.start} et le {report.end} (heure UTC). La marge des
        tableaux retire le fournisseur et son port, au taux de change du jour de la commande. Aucune
        de ces marges n’est un bénéfice net : publicité, abonnements, salaires et impôts n’y sont
        pas.
      </p>
    </>
  );
}
