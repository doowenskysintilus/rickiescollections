import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  changeBrandType,
  createBrand,
  requestAuthorization,
  reviewAuthorization,
} from "@/features/admin/brand-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { AdminBrand, BrandAuthorization } from "@/types/brands";

export const metadata: Metadata = { title: "Marques" };

const COUNTRIES = { CA: "Canada", US: "États-Unis" } as const;
const STATUS = {
  PENDING_VERIFICATION: ["À vérifier", "badge-alerte"],
  VERIFIED: ["Vérifiée", "badge-succes"],
  REJECTED: ["Refusée", "badge-danger"],
  SUSPENDED: ["Suspendue", "badge-danger"],
} as const;

type Suppliers = { id: number; name: string }[];

function SupplierSelect({ id, suppliers }: { id: string; suppliers: Suppliers }) {
  return (
    <div>
      <label htmlFor={id} className="label">
        Fournisseur
      </label>
      <select id={id} name="supplier_id" className="input">
        <option value="">Choisir…</option>
        {suppliers.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>
    </div>
  );
}

function Authorization({ item: a, brand }: { item: BrandAuthorization; brand: string }) {
  const [label, tone] = a.expired ? (["Expirée", "badge-danger"] as const) : STATUS[a.status];
  const place = `${a.supplier}, ${COUNTRIES[a.country]}`;
  return (
    <li className="py-3">
      <details>
        <summary className="cursor-pointer py-1">
          <span className="mr-2 font-semibold">{place}</span>
          <span className={`badge ${tone}`}>{label}</span>
        </summary>
        <form action={reviewAuthorization} className="mt-3 grid items-start gap-4 sm:grid-cols-3">
          <input type="hidden" name="authorization_id" value={a.id} />
          <div>
            <label htmlFor={`statut-${a.id}`} className="label">
              Décision
            </label>
            <select
              id={`statut-${a.id}`}
              key={a.status}
              name="status"
              defaultValue={a.status}
              className="input"
            >
              {Object.entries(STATUS).map(([value, [text]]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </select>
          </div>
          <Field
            label="Justificatif"
            id={`preuve-${a.id}`}
            name="evidence_reference"
            maxLength={500}
            hint="Lettre, contrat ou facture d’origine."
            defaultValue={a.evidence_reference ?? ""}
          />
          <Field
            label="Valable jusqu’au (facultatif)"
            id={`fin-${a.id}`}
            name="expires_on"
            type="date"
            defaultValue={a.expires_on ?? ""}
          />
          <div className="sm:col-span-3">
            <SubmitButton className="btn btn-secondary btn-sm">
              Enregistrer <span className="sr-only">{`${brand}, ${place}`}</span>
            </SubmitButton>
          </div>
        </form>
      </details>
      {a.evidence_reference && (
        <p className="mt-1 break-words text-sm text-muted">
          Justificatif : {a.evidence_reference}
          {a.expires_on && `, valable jusqu’au ${a.expires_on}`}
        </p>
      )}
    </li>
  );
}

export default async function BrandsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("brands.authorize");
  const { m } = await readParams(searchParams);
  const result = await api<{ items: AdminBrand[]; suppliers: Suppliers }>("/admin/brands");
  if (!result.ok) return <Notice code={result.code} />;
  const { items, suppliers } = result.data;

  return (
    <>
      <PageHeader title="Marques">
        <p className="max-w-prose text-muted">
          Une marque existante ne se vend qu’avec un justificatif vérifié, pour chaque fournisseur
          et chaque pays livré.
        </p>
      </PageHeader>
      <Notice code={m} />

      <details className="card mb-6 p-5 sm:p-6" open={items.length === 0}>
        <summary className="titre-section cursor-pointer">Ajouter une marque</summary>
        <form action={createBrand} className="mt-4 grid items-start gap-4 sm:grid-cols-2">
          <Field label="Nom exact de la marque" name="name" required maxLength={150} />
          <div>
            <label htmlFor="type-marque" className="label">
              Type
            </label>
            <select id="type-marque" name="brand_type" className="input">
              <option value="THIRD_PARTY_BRAND">Marque existante</option>
              <option value="OWN_BRAND">Notre marque</option>
            </select>
          </div>
          <SupplierSelect id="fournisseur-marque" suppliers={suppliers} />
          <fieldset>
            <legend className="label">Pays où la vendre</legend>
            {Object.entries(COUNTRIES).map(([code, label]) => (
              <label key={code} className="mr-5 inline-flex items-center gap-2 py-2">
                <input type="checkbox" name="countries" value={code} defaultChecked />
                {label}
              </label>
            ))}
          </fieldset>
          <p className="text-sm text-muted sm:col-span-2">
            Pour une marque existante, choisissez le fournisseur qui la distribue : une autorisation
            à vérifier est créée pour chaque pays. Pour notre marque, ces deux champs sont ignorés.
          </p>
          <div className="sm:col-span-2">
            <SubmitButton>Ajouter la marque</SubmitButton>
          </div>
        </form>
      </details>

      {items.length === 0 ? (
        <EmptyState title="Aucune marque" detail="Ajoutez la première ci-dessus." />
      ) : (
        <ul className="space-y-4">
          {items.map((brand) => {
            const ours = brand.brand_type === "OWN_BRAND";
            return (
              <li key={brand.id} className="card p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h2 className="titre-section flex min-w-0 flex-wrap items-center gap-3">
                    <span className="break-words">{brand.name}</span>
                    <span className="badge">{ours ? "Notre marque" : "Marque existante"}</span>
                  </h2>
                  <form action={changeBrandType}>
                    <input type="hidden" name="brand_id" value={brand.id} />
                    <input
                      type="hidden"
                      name="brand_type"
                      value={ours ? "THIRD_PARTY_BRAND" : "OWN_BRAND"}
                    />
                    <ConfirmButton
                      title={
                        ours
                          ? `« ${brand.name} » appartient à une autre entreprise ?`
                          : `« ${brand.name} » vous appartient ?`
                      }
                      detail={
                        ours
                          ? "Ses produits sans autorisation vérifiée seront retirés de la vente."
                          : "Ses produits ne demanderont plus d’autorisation. Ne le faites que si vous détenez cette marque."
                      }
                    >
                      {ours ? "Déclarer marque existante" : "Déclarer notre marque"}
                    </ConfirmButton>
                  </form>
                </div>
                {!ours && (
                  <>
                    {brand.authorizations.length > 0 ? (
                      <ul className="mt-3 divide-y divide-line border-y border-line">
                        {brand.authorizations.map((a) => (
                          <Authorization key={a.id} item={a} brand={brand.name} />
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-3 text-sm text-muted">
                        Aucune autorisation : ses produits ne peuvent pas être mis en vente.
                      </p>
                    )}
                    <details className="mt-3">
                      <summary className="lien cursor-pointer py-1 text-sm font-semibold">
                        Ajouter un fournisseur ou un pays
                      </summary>
                      <form
                        action={requestAuthorization}
                        className="mt-3 grid items-end gap-4 sm:grid-cols-3"
                      >
                        <input type="hidden" name="brand_id" value={brand.id} />
                        <SupplierSelect id={`fournisseur-${brand.id}`} suppliers={suppliers} />
                        <div>
                          <label htmlFor={`pays-${brand.id}`} className="label">
                            Pays
                          </label>
                          <select id={`pays-${brand.id}`} name="country_code" className="input">
                            {Object.entries(COUNTRIES).map(([code, label]) => (
                              <option key={code} value={code}>
                                {label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <SubmitButton className="btn btn-secondary">Ajouter</SubmitButton>
                        </div>
                      </form>
                    </details>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
