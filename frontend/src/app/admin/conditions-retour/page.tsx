import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { removeReturnTerms, setReturnTerms } from "@/features/admin/return-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { getCategories } from "@/services/catalog";
import { requirePermission } from "@/services/session";
import type { Category } from "@/types/catalog";

export const metadata: Metadata = { title: "Conditions de retour" };

interface Terms {
  category_id: number;
  return_days: number | null;
  exchange_allowed: boolean;
  final_sale: boolean;
  conditions: string;
  conditions_en: string | null;
}

function summary(t: Terms): string {
  const window = t.final_sale
    ? "Vente finale : repris seulement si défectueux"
    : t.return_days === null
      ? "Pas de retour pour la taille, la couleur ou un changement d’avis"
      : `${t.return_days} jours après la livraison`;
  return `${window}, ${t.exchange_allowed && !t.final_sale ? "échange possible" : "sans échange"}`;
}

function TermsFields({ terms, id }: { terms?: Terms; id: string }) {
  return (
    <>
      <label className="text-sm font-semibold">
        Délai (jours)
        <input
          name="return_days"
          type="number"
          min={0}
          max={365}
          defaultValue={terms ? (terms.return_days ?? "") : 30}
          placeholder="aucun"
          className="input mt-1.5 !w-28"
        />
      </label>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" name="exchange_allowed" defaultChecked={terms?.exchange_allowed ?? true} />
        Échange de taille ou de couleur
      </label>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" name="final_sale" defaultChecked={terms?.final_sale ?? false} />
        Vente finale (maillots, sous-vêtements, boucles d’oreilles…)
      </label>
      <label htmlFor={`conditions-${id}`} className="w-full text-sm font-semibold">
        Conditions affichées au client
        <input
          id={`conditions-${id}`}
          name="conditions"
          maxLength={500}
          defaultValue={terms?.conditions ?? ""}
          placeholder="Non porté, étiquettes attachées, dans son emballage"
          className="input mt-1.5"
        />
      </label>
      <label htmlFor={`conditions-en-${id}`} className="w-full text-sm font-semibold">
        Les mêmes conditions en anglais
        <input
          id={`conditions-en-${id}`}
          name="conditions_en"
          lang="en"
          maxLength={500}
          defaultValue={terms?.conditions_en ?? ""}
          placeholder="Unworn, tags attached, in its packaging"
          className="input mt-1.5"
        />
      </label>
    </>
  );
}

export default async function ReturnTermsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m } = await readParams(searchParams);
  const [terms, categories] = await Promise.all([
    api<{ items: Terms[] }>("/admin/return-policies"),
    getCategories(),
  ]);
  if (!terms.ok) return <Notice code={terms.code} />;
  const byId = new Map(categories.map((c) => [c.id, c]));
  const path = (category: Category): string => {
    const parent = category.parent_id ? byId.get(category.parent_id) : undefined;
    return parent ? `${path(parent)} › ${category.name}` : category.name;
  };
  const named = categories
    .map((c) => ({ id: c.id, path: path(c) }))
    .sort((a, b) => a.path.localeCompare(b.path, "fr"));
  const rows = terms.data.items
    .map((t) => ({ ...t, path: byId.get(t.category_id) ? path(byId.get(t.category_id)!) : "" }))
    .sort((a, b) => a.path.localeCompare(b.path, "fr"));
  const taken = new Set(rows.map((r) => r.category_id));

  return (
    <>
      <PageHeader title="Conditions de retour">
        <p className="max-w-prose text-muted">
          Vos conditions commerciales pour la taille, la couleur et le changement d’avis. Une
          catégorie hérite de celles de la catégorie au-dessus. Un article défectueux, abîmé ou
          qui n’est pas le bon est toujours pris en charge, quelles que soient ces conditions ; et
          ce que le fournisseur accepte reste affiché à part.
        </p>
      </PageHeader>
      <Notice code={m} />

      <details className="card mb-6 p-5 sm:p-6">
        <summary className="titre-section cursor-pointer">Ajouter des conditions</summary>
        <form action={setReturnTerms} className="mt-4 flex flex-wrap items-end gap-4">
          <label className="min-w-0 flex-1 basis-64 text-sm font-semibold">
            Catégorie
            <select name="category_id" required defaultValue="" className="input mt-1.5">
              <option value="" disabled>
                Choisir…
              </option>
              {named
                .filter((c) => !taken.has(c.id))
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.path}
                  </option>
                ))}
            </select>
          </label>
          <TermsFields id="nouveau" />
          <SubmitButton>Enregistrer</SubmitButton>
        </form>
      </details>

      {rows.length === 0 ? (
        <p className="card p-5 text-sm text-muted">
          Aucune condition : seuls les défauts et les erreurs sont repris, selon ce que le
          fournisseur accepte. Ajoutez par exemple 30 jours pour la famille Mode.
        </p>
      ) : (
        <ul className="card divide-y divide-line">
          {rows.map((row) => (
            <li key={row.category_id} className="px-4 py-3 sm:px-5">
              <p className="font-semibold">{row.path}</p>
              <p className="text-sm text-muted">
                {summary(row)}
                {row.conditions && `. ${row.conditions}`}
              </p>
              <details className="mt-1">
                <summary className="lien cursor-pointer text-sm font-semibold">
                  Modifier<span className="sr-only"> : {row.path}</span>
                </summary>
                <div className="mt-3 flex flex-wrap items-end gap-4">
                  <form action={setReturnTerms} className="flex flex-wrap items-end gap-4">
                    <input type="hidden" name="category_id" value={row.category_id} />
                    <TermsFields terms={row} id={String(row.category_id)} />
                    <SubmitButton className="btn btn-secondary btn-sm">Enregistrer</SubmitButton>
                  </form>
                  <form action={removeReturnTerms}>
                    <input type="hidden" name="category_id" value={row.category_id} />
                    <ConfirmButton
                      title="Retirer ces conditions ?"
                      detail="La catégorie reprendra les conditions de la catégorie au-dessus, s’il y en a."
                    >
                      Retirer
                    </ConfirmButton>
                  </form>
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
