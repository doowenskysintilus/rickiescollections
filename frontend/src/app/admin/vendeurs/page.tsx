import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setCommission, setSellerActive } from "@/features/seller/actions";
import { readParams, type SearchParams } from "@/lib/params";
import { sellerLink } from "@/lib/seller";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Vendeurs" };

interface Sellers {
  items: {
    id: number;
    slug: string;
    display_name: string;
    email: string;
    is_active: boolean;
  }[];
  commission_percent: string;
}

export default async function SellersPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const { m } = await readParams(searchParams);
  const result = await api<Sellers>("/admin/sellers");
  if (!result.ok) return <Notice code={result.code} />;
  const { items, commission_percent } = result.data;

  return (
    <>
      <PageHeader title="Vendeurs" count={items.length} />
      <Notice code={m} />

      <form action={setCommission} className="card mb-6 flex flex-wrap items-end gap-4 p-5">
        <div className="mr-auto min-w-0">
          <h2 className="titre-section">Commission</h2>
          <p className="mt-1 text-sm text-muted">Le même pourcentage pour tous les vendeurs.</p>
        </div>
        <label className="text-sm font-semibold">
          Pourcentage
          <input
            name="percent"
            inputMode="decimal"
            autoComplete="off"
            required
            defaultValue={commission_percent}
            key={commission_percent}
            className="input mt-1.5 !w-32 tabular-nums"
          />
        </label>
        <SubmitButton>Enregistrer le taux</SubmitButton>
      </form>

      {items.length === 0 ? (
        <EmptyState
          title="Aucun vendeur pour le moment"
          detail="Les vendeurs apparaissent ici dès qu’ils créent leur lien."
        />
      ) : (
        <ul className="cascade card divide-y divide-line">
          {items.map((seller) => (
            <li key={seller.id} className="flex flex-wrap items-center gap-4 p-4 sm:p-5">
              <div className="mr-auto min-w-0">
                <p className="flex flex-wrap items-center gap-2 font-semibold">
                  {seller.display_name}
                  <span className={`badge ${seller.is_active ? "badge-succes" : "badge-danger"}`}>
                    {seller.is_active ? "Actif" : "Suspendu"}
                  </span>
                </p>
                <p className="truncate text-sm text-muted">{seller.email}</p>
                <a href={sellerLink(seller.slug)} className="lien break-all text-sm">
                  {sellerLink(seller.slug)}
                </a>
              </div>
              <form action={setSellerActive}>
                <input type="hidden" name="seller_id" value={seller.id} />
                <input type="hidden" name="is_active" value={String(!seller.is_active)} />
                {seller.is_active ? (
                  <ConfirmButton
                    title="Suspendre ce vendeur ?"
                    detail={`Le lien de ${seller.display_name} n’attribuera plus aucune vente.`}
                  >
                    Suspendre
                  </ConfirmButton>
                ) : (
                  <SubmitButton className="btn btn-secondary btn-sm">Réactiver</SubmitButton>
                )}
              </form>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
