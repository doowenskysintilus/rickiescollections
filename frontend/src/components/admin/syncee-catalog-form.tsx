"use client";

import { useActionState } from "react";

import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { addToCatalog } from "@/features/admin/supplier-actions";

// Syncee's answer lists, in the order the operator acts on them.
const LISTS: [string, string, string][] = [
  ["added", "Ajoutés", "Ils arrivent avec la prochaine synchronisation ou le webhook."],
  ["already_in_catalog", "Déjà dans le catalogue", ""],
  ["approval_requested", "Accès demandé au fournisseur", "Livrés dès son accord."],
  ["not_approved", "Accès non accordé", "Demandez l’accès à ce fournisseur sur syncee.com."],
  ["needs_activation_code", "Code d’activation requis", "Catalogue privé : saisissez le code du fournisseur sur syncee.com."],
  ["over_limit", "Au-delà de la limite de l’abonnement", "Changez d’abonnement Syncee ou retirez des produits."],
  ["not_found", "Introuvables", "Vérifiez l’identifiant sur syncee.com."],
];

export function SynceeCatalogForm({ supplierId }: { supplierId: number }) {
  const [report, action] = useActionState(addToCatalog, null);
  const lists = LISTS.filter(([key]) => (report?.lists?.[key] ?? []).length > 0);
  return (
    <section id="syncee-catalog" aria-labelledby="catalogue-syncee" className="card mb-6 p-5 sm:p-6">
      <h2 id="catalogue-syncee" className="titre-section">
        Ajouter des produits au catalogue Syncee
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Collez les identifiants Syncee (syncee_id) des produits choisis sur syncee.com. Ils sont
        ajoutés à votre premier catalogue Syncee ; rien n’est mis en vente ici.
      </p>
      <form action={action} className="mt-4 grid gap-4">
        <input type="hidden" name="supplier_id" value={supplierId} />
        <div>
          <label htmlFor="syncee-ids" className="label">
            Identifiants de produits
          </label>
          <textarea
            id="syncee-ids"
            key={report?.sent ?? ""}
            defaultValue={report?.sent}
            name="product_ids"
            required
            rows={4}
            spellCheck={false}
            aria-describedby="syncee-ids-aide"
            className="input font-mono text-sm"
          />
          <p id="syncee-ids-aide" className="mt-1.5 text-sm text-muted">
            Un par ligne ou séparés par des virgules, 250 au plus.
          </p>
        </div>
        <div>
          <SubmitButton>Ajouter au catalogue</SubmitButton>
        </div>
      </form>

      <div aria-live="polite" className="mt-4">
        {report && report.code !== "ok" && <Notice code={report.code} />}
        {report?.code === "ok" && lists.length === 0 && (
          <p className="text-sm text-muted">Syncee n’a renvoyé aucun produit.</p>
        )}
        {lists.length > 0 && (
          <dl className="divide-y divide-line text-sm">
            {lists.map(([key, label, help]) => (
              <div key={key} className="py-2.5">
                <dt className="font-semibold">
                  {label} ({report?.lists?.[key].length})
                </dt>
                {help && <dd className="text-muted">{help}</dd>}
                <dd className="mt-1 break-words font-mono text-xs">
                  {report?.lists?.[key].join(", ")}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </div>
    </section>
  );
}
