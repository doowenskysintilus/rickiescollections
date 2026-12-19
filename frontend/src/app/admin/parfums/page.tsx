import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates, PeriodForm } from "@/components/stats/period";
import {
  Activity,
  moreLink,
  SalesTable,
  ToDo,
  type SalesLine,
} from "@/components/stats/sales-table";
import { Notice } from "@/components/ui/form";
import { formatMoney } from "@/lib/format";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Tableau de bord parfums" };

type Count =
  | "active_perfumes"
  | "out_of_stock"
  | "active_suppliers"
  | "pending_orders"
  | "shipped_orders"
  | "blocked_orders"
  | "open_supplier_orders";

interface Report {
  start: string;
  end: string;
  currency: string;
  missing_rates: string[];
  counts: Record<Count, number>;
  products: SalesLine[];
  brands: SalesLine[];
  countries: SalesLine[];
  suppliers: SalesLine[];
}

// What needs someone today: shown only when it is not zero.
const TO_DO: [Count, string, string][] = [
  ["blocked_orders", "Commandes bloquées", "/admin/commandes"],
  ["pending_orders", "Commandes à expédier", "/admin/commandes"],
  ["out_of_stock", "Parfums en rupture", "/admin/produits"],
];
const ACTIVITY: [Count, string][] = [
  ["active_perfumes", "Parfums en vente"],
  ["active_suppliers", "Fournisseurs actifs"],
  ["open_supplier_orders", "Commandes fournisseurs en cours"],
  ["shipped_orders", "Commandes expédiées"],
];
const URGENT = new Set<Count>(["blocked_orders", "out_of_stock"]);
const CALM =
  "Rien en attente : aucune commande bloquée ni à expédier, et aucun parfum en vente n’est en rupture.";
const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };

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
  const more = moreLink("/admin/parfums", query, params.voir);
  const sold = report.products.length > 0;

  return (
    <>
      <PageHeader title="Parfums" />
      <ToDo items={TO_DO} counts={report.counts} urgent={URGENT} calm={CALM} />
      <Activity items={ACTIVITY} counts={report.counts} />

      <PeriodForm
        path="/admin/parfums"
        params={params}
        start={report.start}
        end={report.end}
        currency={currency}
      />
      <MissingRates rates={report.missing_rates} currency={report.currency} />

      {sold ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <SalesTable
            name="parfums"
            title="Marge par parfum"
            lines={report.products}
            money={money}
            more={more("parfums")}
          />
          <SalesTable
            name="marques"
            title="Marge par marque"
            lines={report.brands}
            money={money}
            more={more("marques")}
          />
          <SalesTable
            name="pays"
            title="Ventes par pays"
            lines={report.countries}
            money={money}
            more={more("pays")}
            label={(line) => COUNTRIES[line.label] ?? line.label}
          />
          <SalesTable
            name="fournisseurs"
            title="Fournisseurs"
            lines={report.suppliers}
            money={money}
            more={more("fournisseurs")}
            suppliers
          />
        </div>
      ) : (
        <p className="card p-4 text-sm text-muted">
          Aucune vente de parfum payée du {report.start} au {report.end}. Choisissez une période
          plus longue pour voir les parfums, marques, pays et fournisseurs.
        </p>
      )}
      <p className="mt-4 text-xs text-muted">
        Chiffres « À traiter » actuels, toutes dates confondues. Une commande bloquée attend une
        décision : un transporteur non approuvé, un fournisseur en échec ou un article
        indisponible. La marge brute retire le fournisseur et son port : ce n’est pas un bénéfice
        net.
      </p>
    </>
  );
}
