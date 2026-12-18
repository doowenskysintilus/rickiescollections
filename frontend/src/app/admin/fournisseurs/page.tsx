import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { SupplierBadges } from "@/components/admin/supplier-badges";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { SupplierCard } from "@/types/suppliers";

export const metadata: Metadata = { title: "Fournisseurs" };

export default async function SuppliersPage() {
  await requirePermission("suppliers.manage");
  const result = await api<{ items: SupplierCard[] }>("/admin/supplier-dashboard");
  if (!result.ok) return <Notice code={result.code} />;
  const { items } = result.data;

  return (
    <>
      <PageHeader title="Fournisseurs" />
      {items.length === 0 ? (
        <EmptyState
          title="Aucun fournisseur"
          detail="Lancez la commande « flask seed-jewelry » (bijoux) ou « flask seed-makeup » (maquillage) pour ajouter les fournisseurs."
        />
      ) : (
        <ul className="cascade space-y-4">
          {items.map((s) => (
            <li key={s.id} className="card p-5 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <h2 className="titre-section">{s.name}</h2>
                <Link href={`/admin/fournisseurs/${s.id}`} className="btn btn-secondary btn-sm">
                  Gérer <span className="sr-only">{s.name}</span>
                </Link>
              </div>
              <div className="mt-3">
                <SupplierBadges supplier={s} />
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
                {[
                  ["Importés", s.products_imported],
                  ["En vente", s.products_active],
                  ["Commandes à envoyer", s.pending_orders],
                  ["En échec", s.failed_orders],
                  ["Suivi en cours", s.tracked_orders],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-muted">{label}</dt>
                    <dd className="text-lg font-semibold tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
              {s.last_sync_error && (
                <p className="mt-3 break-words text-sm text-danger">{s.last_sync_error}</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
