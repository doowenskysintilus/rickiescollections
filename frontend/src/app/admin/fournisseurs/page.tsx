import type { Metadata } from "next";
import Link from "next/link";

import { ListTools, PAGE_SIZE, pageOf } from "@/components/admin/list-tools";
import { PageHeader } from "@/components/layout/page-header";
import { SupplierBadges } from "@/components/admin/supplier-badges";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, Notice } from "@/components/ui/form";
import { Pagination } from "@/components/ui/pagination";
import { SubmitButton } from "@/components/ui/submit-button";
import { createSupplier } from "@/features/admin/supplier-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { CAPABILITIES } from "@/types/bundles";
import type { SupplierCard } from "@/types/suppliers";

export const metadata: Metadata = { title: "Fournisseurs" };

const STATES: [string, string][] = [
  ["", "Tous"],
  ["true", "Activés"],
  ["false", "Désactivés"],
];
// What the shop sells, by product type.
const FAMILIES: Record<string, [string, string[]]> = {
  cheveux: ["Cheveux", ["HUMAN_HAIR", "SYNTHETIC_HAIR", "HAIRCARE", "ACCESSORY", "STYLING_TOOL"]],
  bijoux: ["Bijoux", ["JEWELRY"]],
  maquillage: ["Maquillage", ["MAKEUP"]],
  parfums: ["Parfums", ["FRAGRANCE"]],
  mode: ["Mode", ["APPAREL", "FOOTWEAR", "BAG", "FASHION_ACCESSORY"]],
};
const ARTICLES: [string, string][] = [
  ["", "Tous les articles"],
  ...Object.entries(FAMILIES).map(([key, [label]]): [string, string] => [key, label]),
];
const BRANDING: [string, string][] = [
  ["", "Avec ou sans personnalisation"],
  ["oui", "Personnalisables à ma marque"],
];
const COUNTRIES: [string, string][] = [
  ["", "Tous les pays"],
  ["CA", "Livre au Canada"],
  ["US", "Livre aux États-Unis"],
];
const COUNTRY_NAMES: Record<string, string> = { CA: "Canada", US: "États-Unis" };
const families = (s: SupplierCard) =>
  Object.entries(FAMILIES).filter(([, [, types]]) => s.product_types.some((t) => types.includes(t)));

const COLUMNS = [
  ["products_imported", "Importés"],
  ["products_active", "En vente"],
  ["pending_orders", "À envoyer"],
  ["failed_orders", "En échec"],
  ["tracked_orders", "Suivi en cours"],
] as const;

export default async function SuppliersPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("suppliers.manage");
  const params = await readParams(searchParams);
  const { m } = params;
  const result = await api<{ items: SupplierCard[] }>("/admin/supplier-dashboard");
  if (!result.ok) return <Notice code={result.code} />;
  const { items } = result.data;
  const kept = items.filter(
    (s) =>
      (!params.etat || String(s.is_active) === params.etat) &&
      (!params.articles || families(s).some(([key]) => key === params.articles)) &&
      (!params.perso || s.branding.length > 0) &&
      (!params.pays || s.delivery_countries.includes(params.pays)),
  );
  const { rows, total } = pageOf(kept, params, (s) => `${s.name} ${s.code}`);

  return (
    <>
      <PageHeader title="Fournisseurs" />
      <Notice code={m} />
      <details className="card mb-6 p-5 sm:p-6">
        <summary className="titre-section cursor-pointer">Ajouter un fournisseur</summary>
        <form action={createSupplier} className="mt-4 flex flex-wrap items-end gap-4">
          <div className="min-w-0 flex-1 basis-64">
            <Field label="Nom commercial" name="name" required maxLength={150} />
          </div>
          <SubmitButton>Ajouter</SubmitButton>
          <p className="w-full text-sm text-muted">
            Il reste désactivé et « non vérifié » : complétez ensuite sa fiche.
          </p>
        </form>
      </details>
      {items.length === 0 ? (
        <EmptyState title="Aucun fournisseur" detail="Ajoutez le premier ci-dessus." />
      ) : (
        <>
          <ListTools
            path="/admin/fournisseurs"
            params={params}
            total={total}
            placeholder="Nom ou code"
            filter={[
              { name: "etat", label: "État", options: STATES },
              { name: "articles", label: "Articles vendus", options: ARTICLES },
              { name: "perso", label: "Personnalisation", options: BRANDING },
              { name: "pays", label: "Pays livrés", options: COUNTRIES },
            ]}
          />
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[44rem] text-sm">
              <thead className="border-b border-line text-left text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2 font-semibold">
                    Fournisseur
                  </th>
                  {COLUMNS.map(([, label]) => (
                    <th key={label} scope="col" className="px-3 py-2 text-right font-semibold">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {rows.map((s) => (
                  <tr key={s.id} className="align-top">
                    <th scope="row" className="px-4 py-3 text-left font-normal">
                      <Link href={`/admin/fournisseurs/${s.id}`} className="font-semibold hover:underline">
                        {s.name}
                      </Link>
                      {s.website && (
                        <a
                          href={s.website}
                          className="lien mt-0.5 block break-all text-xs"
                          target="_blank"
                          rel="noreferrer"
                        >
                          {s.website.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")}
                        </a>
                      )}
                      <div className="mt-1">
                        {s.is_active ? (
                          <SupplierBadges supplier={s} />
                        ) : (
                          <span className="badge badge-neutre">Désactivé</span>
                        )}
                      </div>
                      <p className="mt-1.5 text-xs">
                        <span className="text-muted">Articles : </span>
                        {families(s).map(([, [label]]) => label).join(", ") || "non précisé"}
                      </p>
                      <p className="mt-0.5 text-xs">
                        <span className="text-muted">Livre : </span>
                        {s.delivery_countries.length > 0 ? (
                          s.delivery_countries.map((c) => COUNTRY_NAMES[c] ?? c).join(", ")
                        ) : (
                          <span className="text-muted">non précisé, à demander</span>
                        )}
                      </p>
                      {s.branding.length > 0 && (
                        <p className="mt-0.5 max-w-md text-xs">
                          <span className="text-muted">À ma marque : </span>
                          {s.branding
                            .map(
                              (b) =>
                                CAPABILITIES[b.capability] +
                                (b.status === "CONFIRMED" ? " (confirmé)" : " (annoncé)"),
                            )
                            .join(", ")}
                        </p>
                      )}
                      {s.last_sync_error && (
                        <p className="mt-1 break-words text-xs text-danger">{s.last_sync_error}</p>
                      )}
                    </th>
                    {COLUMNS.map(([key, label]) => (
                      <td
                        key={label}
                        className={`px-3 py-3 text-right tabular-nums ${key === "failed_orders" && s[key] > 0 ? "font-semibold text-danger" : s[key] ? "font-semibold" : "text-muted"}`}
                      >
                        {s[key]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination path="/admin/fournisseurs" params={params} total={total} pageSize={PAGE_SIZE} />
        </>
      )}
    </>
  );
}
