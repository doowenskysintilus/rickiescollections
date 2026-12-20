import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates } from "@/components/stats/period";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { setSellerActive, setSellerClass } from "@/features/seller/actions";
import { getT } from "@/lib/i18n/server";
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
    class_key: number;
    class_name: string;
    commission: string;
    orders: number;
    revenue: string;
    paid: number;
    refunded: number;
    blocked: boolean;
    left: string;
    changes: {
      class_name: string;
      reason: "RISE" | "DROP" | "MANUAL";
      note: string;
      orders: number;
      revenue: string;
      changed_on: string;
    }[];
  }[];
  classes: { key: number; name: string }[];
  currency: string;
  missing_rates: string[];
}

const REASONS = { RISE: "Monte", DROP: "Descend", MANUAL: "Choisie à la main" };

export default async function SellersPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const { m } = await readParams(searchParams);
  const result = await api<Sellers>("/admin/sellers");
  if (!result.ok) return <Notice code={result.code} />;
  const { items, classes, currency, missing_rates } = result.data;
  const t = await getT();

  return (
    <>
      <PageHeader title="Vendeurs" count={items.length} />
      <Notice code={m} />

      <p className="mb-6 max-w-prose text-sm text-muted">
        La commission et le cadeau dépendent de la{" "}
        <a href="/admin/classes" className="lien">
          classe du vendeur
        </a>
        . « Ce que ses ventes vous laissent » compte les 12 derniers mois, après le fournisseur, la
        livraison, les frais de paiement, les remboursements, sa commission et ses cadeaux. Le vendeur
        ne le voit pas.
      </p>
      <MissingRates rates={missing_rates} currency={currency} />

      {items.length === 0 ? (
        <EmptyState
          title="Aucun vendeur pour le moment"
          detail="Les vendeurs apparaissent ici dès qu’ils créent leur lien."
        />
      ) : (
        <ul className="cascade card divide-y divide-line">
          {items.map((seller) => (
            <li key={seller.id} className="p-4 sm:p-5">
              <div className="flex flex-wrap items-center gap-4">
                <div className="min-w-0 flex-1 basis-60">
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
                <dl className="grid flex-[2] basis-72 grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-3">
                  <div>
                    <dt className="text-muted">Classe</dt>
                    <dd className="font-semibold">
                      {seller.class_name}, {Number(seller.commission).toLocaleString("fr-CA")} %
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Ce trimestre</dt>
                    <dd className="tabular-nums">
                      {seller.orders} commande{seller.orders > 1 ? "s" : ""},{" "}
                      {t.money(seller.revenue, currency)}
                    </dd>
                  </div>
                  <div className="col-span-2 sm:col-span-1">
                    <dt className="text-muted">Ce que ses ventes vous laissent</dt>
                    <dd
                      className={`font-semibold tabular-nums ${Number(seller.left) < 0 ? "text-danger" : ""}`}
                    >
                      {t.money(seller.left, currency)}
                    </dd>
                  </div>
                </dl>
              </div>
              {seller.blocked && (
                <p className="mt-3 rounded-control bg-alerte-pale px-4 py-3 text-sm text-alerte">
                  À vérifier : {seller.refunded} commande{seller.refunded > 1 ? "s" : ""} remboursée
                  {seller.refunded > 1 ? "s" : ""} sur {seller.paid} ce trimestre. Ce vendeur ne
                  peut pas monter de classe.
                </p>
              )}
              <div className="mt-3 flex flex-wrap items-start gap-3">
                <details className="min-w-0 flex-1 basis-60 text-sm">
                  <summary className="font-semibold">Changer la classe, voir l’historique</summary>
                  <form action={setSellerClass} className="mt-3 flex flex-wrap items-end gap-3">
                    <input type="hidden" name="seller_id" value={seller.id} />
                    <label className="font-semibold">
                      Classe
                      <select
                        name="class_key"
                        defaultValue={seller.class_key}
                        key={seller.class_key}
                        className="input mt-1.5"
                      >
                        {classes.map((each) => (
                          <option key={each.key} value={each.key}>
                            {each.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="min-w-0 flex-1 basis-48 font-semibold">
                      Raison
                      <input
                        name="note"
                        required
                        minLength={3}
                        maxLength={200}
                        autoComplete="off"
                        className="input mt-1.5"
                      />
                    </label>
                    <SubmitButton className="btn btn-secondary">Changer la classe</SubmitButton>
                  </form>
                  <p className="mt-2 text-muted">
                    Une classe choisie à la main reste jusqu’au trimestre suivant.
                  </p>
                  {seller.changes.length > 0 && (
                    <ul className="mt-3 space-y-1.5 tabular-nums">
                      {seller.changes.map((change, index) => (
                        <li key={index} className="break-words">
                          {t.day(change.changed_on)} : {change.class_name}.{" "}
                          <span className="text-muted">
                            {REASONS[change.reason]}
                            {change.reason === "MANUAL"
                              ? ` : ${change.note}`
                              : `, ${change.orders} commande${change.orders > 1 ? "s" : ""} et ${t.money(change.revenue, currency)}`}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </details>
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
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
