import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm, StatTiles, type Tile } from "@/components/stats/period";
import { RevenueChart } from "@/components/stats/revenue-chart";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { getT, go, titled } from "@/lib/i18n/server";
import { ORDER_STATUS } from "@/lib/order-status";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";

export const generateMetadata = titled("Mes ventes");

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

export default async function SellerSalesPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const back = (
    <Link href="/vendeur" className="lien text-sm font-semibold">
      {t("Retour à mon espace vendeur")}
    </Link>
  );
  await requireUser();
  const params = await readParams(searchParams);
  const currency = toCurrency(params.currency);
  const query = new URLSearchParams({
    currency,
    ...(params.start ? { start: params.start } : {}),
    ...(params.end ? { end: params.end } : {}),
  });
  const result = await api<Report>(`/account/seller/stats?${query}`);
  if (!result.ok && result.status === 404) return go("/vendeur"); // not a seller yet
  if (!result.ok) {
    return (
      <div className="mx-auto max-w-5xl space-y-5">
        <PageHeader title={t("Mes ventes")} />
        <Notice code={result.status === 422 ? "invalid_period" : result.code} />
        <Link href="/vendeur/ventes" className="btn btn-secondary">
          {t("Revenir aux 30 derniers jours")}
        </Link>
      </div>
    );
  }
  const report = result.data;
  const { summary, previous, lifetime } = report;
  const money = (value: string) => t.money(value, report.currency);
  const total = report.products.reduce((sum, line) => sum + Number(line.sales), 0);

  const tiles: Tile[] = [
    {
      label: t("Mes gains"),
      value: money(summary.commission),
      now: +summary.commission,
      before: +previous.commission,
      hint: t("Commissions sur les ventes payées"),
    },
    {
      label: t("Ventes"),
      value: String(summary.orders),
      now: summary.orders,
      before: previous.orders,
    },
    {
      label: t("Montant vendu"),
      value: money(summary.sales),
      now: +summary.sales,
      before: +previous.sales,
      hint: t("Prix des articles, sans la livraison"),
    },
    {
      label: t("Articles vendus"),
      value: String(summary.items_sold),
      now: summary.items_sold,
      before: previous.items_sold,
    },
    {
      label: t("Gain moyen par vente"),
      value: money(summary.average_commission),
      now: +summary.average_commission,
      before: +previous.average_commission,
    },
    {
      label: t("Gains depuis le début"),
      value: money(lifetime.commission),
      now: 0,
      before: 0,
      hint: t("{0} vente{1} au total", lifetime.orders, lifetime.orders > 1 ? "s" : ""),
    },
  ];

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t("Mes ventes")} />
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
        <RevenueChart series={report.series} currency={report.currency} title={t("Mes gains")} />
      </div>

      <h2 className="titre-section mb-4">{t("Ventes par produit")}</h2>
      {report.products.length === 0 ? (
        <EmptyState
          title={t("Aucune vente payée sur cette période")}
          detail={t("Partagez votre lien, ou choisissez une période plus longue.")}
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[34rem] text-sm">
            <caption className="sr-only">
              {t("Ventes par produit du {0} au {1}, en {2}", report.start, report.end, report.currency)}
            </caption>
            <thead className="border-b border-line text-left text-muted">
              <tr>
                <th scope="col" className="px-4 py-3 font-semibold">
                  {t("Produit")}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  {t("Ventes")}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  {t("Quantité")}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  {t("Montant vendu")}
                </th>
                <th scope="col" className="px-4 py-3 text-right font-semibold">
                  {t("Mes gains")}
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
          <h2 className="titre-section mb-4 mt-10">{t("Dernières ventes")}</h2>
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[34rem] text-sm">
              <caption className="sr-only">{t("Les 10 dernières ventes de la période")}</caption>
              <thead className="border-b border-line text-left text-muted">
                <tr>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    {t("Date")}
                  </th>
                  <th scope="col" className="px-4 py-3 font-semibold">
                    {t("Statut")}
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    {t("Articles")}
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    {t("Montant vendu")}
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">
                    {t("Mon gain")}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {report.recent.map((sale, i) => (
                  <tr key={`${sale.paid_at}-${i}`}>
                    <td className="px-4 py-3 tabular-nums">
                      {new Date(sale.paid_at).toLocaleDateString(t.tag, { timeZone: "UTC" })}
                    </td>
                    <td className="px-4 py-3">{t.text(ORDER_STATUS[sale.status] ?? sale.status)}</td>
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
        {t("Ventes payées entre le {0} et le {1} (heure UTC). Une commande annulée ou remboursée ne compte plus. Le gain d’une commande est réparti entre ses articles selon leur prix. Les gains sont versés par la boutique.", report.start, report.end)}
      </p>
    </div>
  );
}
