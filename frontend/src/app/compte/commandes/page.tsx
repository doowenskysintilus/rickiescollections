import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { formatMoney } from "@/lib/format";
import { ORDER_STATUS } from "@/lib/order-status";
import { toCurrency } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";

export const metadata: Metadata = { title: "Mes commandes" };

interface Row {
  number: string;
  status: string;
  currency: string;
  total: string;
  created_at: string;
}

export default async function OrdersPage() {
  await requireUser();
  const result = await api<{ items: Row[] }>("/account/orders");
  if (!result.ok) return <Notice code={result.code} />;

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Mes commandes" />
      {result.data.items.length === 0 ? (
        <EmptyState title="Aucune commande" detail="Vos achats apparaîtront ici.">
          <Link href="/produits" className="btn btn-primary">
            Voir la boutique
          </Link>
        </EmptyState>
      ) : (
        <ul className="cascade space-y-3">
          {result.data.items.map((order) => (
            <li key={order.number}>
              <Link
                href={`/compte/commandes/${order.number}`}
                className="card flex flex-wrap items-center justify-between gap-3 p-5"
              >
                <span>
                  <span className="block font-semibold">{order.number}</span>
                  <span className="text-sm text-muted">
                    {new Date(order.created_at).toLocaleDateString("fr-CA")} ·{" "}
                    {ORDER_STATUS[order.status] ?? order.status}
                  </span>
                </span>
                <span className="font-bold tabular-nums">
                  {formatMoney(order.total, toCurrency(order.currency))}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
