"use client";

import { useActionState } from "react";

import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { importPriceFile } from "@/features/admin/supplier-actions";

const LINE_ERRORS: Record<string, string> = {
  missing_sku: "référence absente",
  sku_too_long: "référence trop longue",
  barcode_damaged: "code-barres abîmé par Excel : mettez la colonne au format Texte",
  duplicate_sku: "référence déjà présente plus haut",
  invalid_cost: "coût absent, nul ou ambigu : écrivez 1234,50",
  invalid_currency: "devise différente ou non acceptée (CAD, USD, EUR)",
  invalid_stock: "stock illisible : un nombre, oui ou non",
  invalid_image: "adresse d’image incorrecte",
  missing_title: "nouvel article sans nom",
  missing_cost: "nouvel article sans coût",
  missing_stock: "nouvel article sans stock",
};

const plural = (count: number, word: string) => `${count} ${word}${count > 1 ? "s" : ""}`;

export function PriceFileForm({ supplierId, synced }: { supplierId: number; synced: boolean }) {
  const [report, action] = useActionState(importPriceFile, null);
  const errors = report?.errors ?? [];
  return (
    <section aria-labelledby="import-fichier" className="card mb-6 p-5 sm:p-6">
      <h2 id="import-fichier" className="titre-section">
        Importer un fichier de prix et de stock
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Fichier CSV ou JSON remis par le fournisseur. Une référence connue est mise à jour, une
        nouvelle est ajoutée à ses articles ; rien n’est mis en vente.
      </p>
      {synced && (
        <p className="mt-2 max-w-prose text-sm text-muted">
          Ce fournisseur est aussi synchronisé par son API : la prochaine synchronisation remplacera
          ces valeurs.
        </p>
      )}
      <form action={action} className="mt-4 grid items-start gap-4 sm:grid-cols-2">
        <input type="hidden" name="supplier_id" value={supplierId} />
        <div>
          <label htmlFor="fichier-prix" className="label">
            Fichier
          </label>
          <input
            id="fichier-prix"
            name="file"
            type="file"
            required
            accept=".csv,.txt,.tsv,.json,text/csv,application/json"
            aria-describedby="fichier-prix-aide"
            className="input py-2.5"
          />
          <p id="fichier-prix-aide" className="mt-1.5 text-sm text-muted">
            5 Mo et 20 000 lignes au plus.
          </p>
        </div>
        <div>
          <label htmlFor="fichier-devise" className="label">
            Devise des coûts
          </label>
          <select
            id="fichier-devise"
            name="currency"
            required
            defaultValue=""
            className="input"
            aria-describedby="fichier-devise-aide"
          >
            {/* No default: the form resets after each upload, and a wrong currency is a wrong cost. */}
            <option value="" disabled>
              Choisir…
            </option>
            <option>USD</option>
            <option>CAD</option>
            <option>EUR</option>
          </select>
          <p id="fichier-devise-aide" className="mt-1.5 text-sm text-muted">
            Utilisée si le fichier n’a pas de colonne devise.
          </p>
        </div>
        <label className="flex items-start gap-3 text-sm sm:col-span-2">
          <input type="checkbox" name="complete" className="mt-1 shrink-0" />
          <span className="max-w-prose">
            Ce fichier contient tout le catalogue du fournisseur : les articles absents passent en
            rupture de stock.
          </span>
        </label>
        <div className="sm:col-span-2">
          <SubmitButton>Importer le fichier</SubmitButton>
        </div>
      </form>

      <div aria-live="polite" className="mt-4">
        {report?.code === "ok" ? (
          <p className="rounded-control bg-succes-pale px-4 py-3 text-sm font-medium text-succes">
            {plural(report.items ?? 0, "article")} lu{(report.items ?? 0) > 1 && "s"}, dont{" "}
            {plural(report.created ?? 0, "nouveau").replace("nouveaus", "nouveaux")}.
          </p>
        ) : (
          report && <Notice code={report.code} />
        )}
        {errors.length > 0 && (
          <ul className="divide-y divide-line text-sm">
            {errors.map((error) => (
              <li key={`${error.line}-${error.code}`} className="break-words py-2">
                <strong>Ligne {error.line}</strong> : {LINE_ERRORS[error.code] ?? "valeur refusée"}
                {error.value && <span className="text-muted"> ({error.value})</span>}
              </li>
            ))}
            {(report?.error_count ?? 0) > errors.length && (
              <li className="py-2 text-muted">
                Et {(report?.error_count ?? 0) - errors.length} autres lignes.
              </li>
            )}
          </ul>
        )}
      </div>

      <details className="mt-4 border-t border-line pt-4 text-sm">
        <summary className="lien cursor-pointer py-1 font-semibold">Colonnes reconnues</summary>
        <dl className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
          <div>
            <dt className="font-semibold">Toujours</dt>
            <dd className="text-muted">sku ou ean, avec cout, stock ou les deux</dd>
          </div>
          <div>
            <dt className="font-semibold">En plus, pour un nouvel article</dt>
            <dd className="text-muted">nom, cout et stock</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="font-semibold">Facultatives</dt>
            <dd className="text-muted">
              devise, taille, modele, marque, categorie, description, matiere, finition, image. Une
              colonne absente ou une case vide garde la valeur déjà enregistrée.
            </dd>
          </div>
        </dl>
        <p className="mt-3 max-w-prose text-muted">
          La colonne « cout » est ce que vous payez au fournisseur, pas son prix conseillé au
          public. Sans colonne « cout », une colonne « prix » est lue comme le coût.
        </p>
      </details>
    </section>
  );
}
