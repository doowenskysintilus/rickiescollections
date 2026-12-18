import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm, StatTiles, type Tile } from "@/components/stats/period";
import { RevenueChart } from "@/components/stats/revenue-chart";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { formatMoney } from "@/lib/format";
import { ORDER_STATUS } from "@/lib/order-status";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";

export const metadata: Metadata = { title: "Mes ventes" };

type Summary = Record<"sales" | "commission" | "average_commission", string> &
  Record<"orders" | "items_sold", number>;

interface Report {
  start: string;
  end: string;
  currency: string;
  missing_rates: string[];
  summary: Summary;
  previous: Summary;
  lifetime: Summary;
  series: { period: string; revenue: string }[];
  products: {
    label: string;
    orders: number;
    quantity: number;
    sales: string;
    commission: string;
  }[];
  recent: { paid_at: string; status: string; items: number; sales: string; commission: string }[];
}

const back = (
  <Link href="/vendeur" className="lien text-sm font-semibold">
    Retour à mon espace vendeur
  </Link>
);

export default async function SellerSalesPage({ searchParams }: { searchParams: SearchParams }) {
  await requireUser();
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const query = new URLSearchParams({
    currency,
    ...(params.start ? { start: params.start } : {}),
    ...(params.end ? { end: params.end } : {}),
  });
  const result = await api<Report>(`/account/seller/stats?${query}`);
  if (!result.ok && result.status === 404) redirect("/vendeur"); // not a seller yet
  if (!result.ok) {
    return (
      <div className="mx-auto max-w-5xl space-y-5">
        <PageHeader title="Mes ventes" />
        <Notice code={result.status === 422 ? "invalid_period" : result.code} />
        <Link href="/vendeur/ventes" className="btn btn-secondary">
          Revenir aux 30 derniers jours
        </Link>
      </div>
    );
  }
  const report = result.data;
  const { summary, previous, lifetime } = report;
  const money = (value: string) => formatMoney(value, report.currency);
  const total = report.products.reduce((sum, line) => sum + Number(line.sales), 0);

  const tiles: Tile[] = [
    {
      label: "Mes gains",
      value: money(summary.commission),
      now: +summary.commission,
      before: +previous.commission,
      hint: "Commissions sur les ventes payées",
    },
    {
      label: "Ventes",
      value: String(summary.orders),
      now: summary.orders,
      before: previous.orders,
    },
    {
      label: "Montant vendu",
      value: money(summary.sales),
      now: +summary.sales,
      before: +previous.sales,
      hint: "Prix des articles, sans la livraison",
    },
    {
      label: "Articles vendus",
      value: String(summary.items_sold),
      now: summary.items_sold,
      before: previous.items_sold,
    },
    {
      label: "Gain moyen par vente",
      value: money(summary.average_commission),
      now: +summary.average_commission,
      before: +previous.average_commission,
    },
    {
      label: "Gains depuis le début",
      value: money(lifetime.commission),
      now: 0,
      before: 0,
      hint: `${lifetime.orders} ${lifetime.orders > 1 ? "ventes" : "vente"} au total`,
    },
  ];

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title="Mes ventes" />
      <p className="mb-5">{back}</p>
      <PeriodForm
        path="/vendeur/ventes"
        params={params}
        start={report.start}
        end={report.end}
        currency={currency}
      />
      <MissingRates rates={report.missing_rates} currency={report.currency} />
      <StatTiles tiles={tiles} />

      <div className="mb-8">
        <RevenueChart series={report.series} currency={report.currency} title="Mes gains" />
      </div>

      <h2 className="titre-section mb-4">Ventes par produit</h2>
      {report.products.length === 0 ? (
        <EmptyState
          title="Aucune vente payée sur cette période"
          detail="Partagez votre lien, ou choisissez une période plus longue."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[34rem] text-sm">
            <caption className="sr-only">
              Ventes par produit du {report.start} au {report.end}, en {report.currency}
            </caption>
            <thead className="border-b border-line text-left text-muted">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">
                  Produit
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Ventes
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Quantité
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Montant vendu
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  Mes gains
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {report.products.map((line) => {
                const share = total > 0 ? (Number(line.sales) / total) * 100 : 0;
                return (
                  <tr key={line.label} className="hover:bg-canvas">
                    <th scope="row" className="max-w-72 px-4 py-3 text-left font-semibold">
                      <span className="block truncate">{line.label}</span>
                      <span className="mt-1.5 block h-1 rounded-full bg-line" aria-hidden="true">
                        <span
                          className="block h-1 rounded-full bg-prune"
                          style={{ width: `${share}%` }}
                        />
                      </span>
                    </th>
                    <td className="px-4 py-3 text-right tabular-nums">{line.orders}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{line.quantity}</td>
                    <td className="px-4 py-3 text-right tabular-nums">
                      {money(line.sales)}
                      <span className="block text-xs text-muted">{share.toFixed(0)} %</span>
                    </td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums">
                      {money(line.commission)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {report.recent.length > 0 && (
        <>
          <h2 className="titre-section mb-4 mt-10">Dernières ventes</h2>
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[34rem] text-sm">
              <caption className="sr-only">Les 10 dernières ventes de la période</caption>
              <thead className="border-b border-line text-left text-muted">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Date
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    Statut
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    Articles
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    Montant vendu
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    Mon gain
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {report.recent.map((sale, i) => (
                  <tr key={`${sale.paid_at}-${i}`}>
                    <td className="px-4 py-3 tabular-nums">
                      {new Date(sale.paid_at).toLocaleDateString("fr-CA", { timeZone: "UTC" })}
                    </td>
                    <td className="px-4 py-3">{ORDER_STATUS[sale.status] ?? sale.status}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{sale.items}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{money(sale.sales)}</td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums">
                      {money(sale.commission)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <p className="mt-4 text-xs text-muted">
        Ventes payées entre le {report.start} et le {report.end} (heure UTC). Une commande annulée
        ou remboursée ne compte plus. Le gain d’une commande est réparti entre ses articles selon
        leur prix. Les gains sont versés par la boutique.
      </p>
    </div>
  );
}
