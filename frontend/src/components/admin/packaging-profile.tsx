import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { savePackaging } from "@/features/admin/bundle-actions";
import { PRODUCT_TYPES } from "@/types/catalog";
import {
  CAPABILITIES,
  PACKAGING_STATUS,
  type Capability,
  type PackagingOption,
} from "@/types/bundles";

const TYPES = PRODUCT_TYPES;
const BADGE = { CONFIRMED: "badge-succes", ADVERTISED: "badge-alerte", NOT_OFFERED: "badge-danger" };
const QUESTIONS = [
  "Assemblez-vous plusieurs produits dans un même colis ou coffret ?",
  "Proposez-vous un emballage cadeau ?",
  "Pouvez-vous mettre notre marque sur l’emballage ?",
  "Pouvez-vous ajouter une carte avec un texte propre à chaque commande ?",
  "Quels types de produits pouvez-vous regrouper, y compris ceux d’autres fournisseurs ?",
  "Quelle est la quantité minimale pour chaque option ?",
  "Quels sont les frais d’emballage, d’assemblage et de mise en place, et les délais ?",
  "Votre API permet-elle de choisir l’emballage commande par commande ?",
];

function facts(o: PackagingOption): string {
  return [
    o.unit_price !== null && `${o.unit_price} ${o.currency} l’unité`,
    o.setup_fee !== null && `mise en place ${o.setup_fee} ${o.currency}`,
    o.minimum_quantity !== null && `minimum ${o.minimum_quantity}`,
    o.production_days !== null && `${o.production_days} jours de production`,
    o.dimensions,
    o.materials,
    o.colors,
    o.api_supported ? "choix possible par API" : "choix à la main",
  ]
    .filter(Boolean)
    .join(", ");
}

function OptionForm({
  supplierId,
  capability,
  option,
}: {
  supplierId: number;
  capability: Capability;
  option?: PackagingOption;
}) {
  const id = (name: string) => `${capability}-${name}`;
  return (
    <form action={savePackaging} className="mt-4 grid gap-4 sm:grid-cols-2">
      <input type="hidden" name="supplier_id" value={supplierId} />
      <input type="hidden" name="capability" value={capability} />
      <div>
        <label htmlFor={id("status")} className="label">
          Réponse
        </label>
        <select
          id={id("status")}
          name="status"
          defaultValue={option?.status ?? "CONFIRMED"}
          className="input"
        >
          {Object.entries(PACKAGING_STATUS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <Field
        id={id("verified_on")}
        label="Date de vérification"
        name="verified_on"
        type="date"
        defaultValue={option?.verified_on}
        required
      />
      <Field
        id={id("evidence")}
        label="Preuve écrite"
        name="evidence"
        maxLength={500}
        // The text read on a website is not a proof: a confirmation needs its own.
        defaultValue={option?.status === "ADVERTISED" ? "" : option?.evidence}
        hint="Courriel ou contrat, avec sa date. Obligatoire pour « Confirmé »."
      />
      <Field
        id={id("source_url")}
        label="Page du fournisseur"
        name="source_url"
        type="url"
        defaultValue={option?.source_url}
        hint="Obligatoire pour « Annoncé »."
      />
      <Field
        id={id("unit_price")}
        label="Prix par ensemble"
        name="unit_price"
        inputMode="decimal"
        defaultValue={option?.unit_price ?? ""}
        hint="0 si c’est gratuit. Vide si inconnu : la vente reste bloquée."
      />
      <Field
        id={id("setup_fee")}
        label="Frais de mise en place"
        name="setup_fee"
        inputMode="decimal"
        defaultValue={option?.setup_fee ?? ""}
        hint="Payés une fois, non comptés dans la marge."
      />
      <div>
        <label htmlFor={id("currency")} className="label">
          Devise
        </label>
        <select
          id={id("currency")}
          name="currency"
          defaultValue={option?.currency ?? "USD"}
          className="input"
        >
          <option>USD</option>
          <option>CAD</option>
          <option>EUR</option>
        </select>
      </div>
      <Field
        id={id("minimum_quantity")}
        label="Quantité minimale"
        name="minimum_quantity"
        type="number"
        min={1}
        defaultValue={option?.minimum_quantity ?? ""}
      />
      <Field
        id={id("production_days")}
        label="Délai de production (jours)"
        name="production_days"
        type="number"
        min={0}
        max={365}
        defaultValue={option?.production_days ?? ""}
      />
      <Field
        id={id("dimensions")}
        label="Dimensions"
        name="dimensions"
        defaultValue={option?.dimensions}
      />
      <Field id={id("materials")} label="Matières" name="materials" defaultValue={option?.materials} />
      <Field id={id("colors")} label="Couleurs" name="colors" defaultValue={option?.colors} />
      <fieldset>
        <legend className="label">Pays acceptés</legend>
        <div className="flex gap-5 text-sm">
          {["CA", "US"].map((country) => (
            <label key={country} className="flex min-h-11 items-center gap-2">
              <input
                type="checkbox"
                name="countries"
                value={country}
                defaultChecked={option?.destination_countries.includes(country)}
              />
              {country}
            </label>
          ))}
        </div>
      </fieldset>
      <fieldset>
        <legend className="label">Types de produits acceptés</legend>
        <div className="flex flex-wrap gap-x-5 text-sm">
          {Object.entries(TYPES).map(([value, label]) => (
            <label key={value} className="flex min-h-11 items-center gap-2">
              <input
                type="checkbox"
                name="product_types"
                value={value}
                defaultChecked={option?.product_types.includes(value)}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="sm:col-span-2">
        <label htmlFor={id("instructions")} className="label">
          Consignes à donner au fournisseur
        </label>
        <textarea
          id={id("instructions")}
          name="instructions"
          rows={2}
          maxLength={2000}
          defaultValue={option?.instructions}
          className="input"
        />
      </div>
      <label className="flex min-h-11 items-center gap-2 text-sm sm:col-span-2">
        <input type="checkbox" name="api_supported" defaultChecked={option?.api_supported} />
        Son API permet de choisir cet emballage
      </label>
      <div className="sm:col-span-2">
        <SubmitButton className="btn btn-primary btn-sm">Enregistrer</SubmitButton>
      </div>
    </form>
  );
}

/** What the supplier can do about packaging. Whatever nobody checked is shown as unverified. */
export function PackagingProfile({
  supplierId,
  options,
}: {
  supplierId: number;
  options: PackagingOption[];
}) {
  const known = new Map(options.map((o) => [o.capability, o]));
  const unverified = (Object.keys(CAPABILITIES) as Capability[]).filter((c) => !known.has(c));
  return (
    <section id="emballage" aria-labelledby="emballage-titre" className="mb-6 scroll-mt-24">
      <h2 id="emballage-titre" className="titre-section mb-1">
        Emballage et assemblage
      </h2>
      <p className="mb-3 max-w-prose text-sm text-muted">
        Seule une capacité confirmée par écrit peut être vendue dans un ensemble. Ce que le site
        annonce reste à confirmer. {unverified.length} sur {Object.keys(CAPABILITIES).length} non
        vérifiées.
      </p>
      <details className="card">
        <summary className="cursor-pointer p-4 text-sm font-semibold">
          Voir les {Object.keys(CAPABILITIES).length} capacités ({options.length} vérifiées)
        </summary>
      <ul className="divide-y divide-line border-t border-line">
        {(Object.entries(CAPABILITIES) as [Capability, string][]).map(([capability, label]) => {
          const option = known.get(capability);
          return (
            <li key={capability} className="p-4 text-sm">
              <details>
                <summary className="cursor-pointer">
                  <span className="mr-2 font-semibold">{label}</span>
                  <span className={`badge ${option ? BADGE[option.status] : "badge-neutre"}`}>
                    {option ? PACKAGING_STATUS[option.status] : "Non vérifié"}
                  </span>
                </summary>
                <OptionForm supplierId={supplierId} capability={capability} option={option} />
              </details>
              {option && (
                <div className="mt-2 space-y-0.5 break-words text-muted">
                  {option.status !== "NOT_OFFERED" && <p>{facts(option)}</p>}
                  {option.evidence && <p>{option.evidence}</p>}
                  <p>
                    Vérifié le {option.verified_on}
                    {option.source_url && (
                      <>
                        {" "}
                        sur{" "}
                        <a
                          href={option.source_url}
                          className="lien break-all"
                          target="_blank"
                          rel="noreferrer"
                        >
                          {option.source_url}
                        </a>
                      </>
                    )}
                  </p>
                </div>
              )}
            </li>
          );
        })}
      </ul>
      </details>
      <details className="card mt-3 p-4 text-sm">
        <summary className="cursor-pointer font-semibold">
          Questions à envoyer au fournisseur
        </summary>
        <ol className="mt-3 list-decimal space-y-1 pl-5">
          {QUESTIONS.map((question) => (
            <li key={question}>{question}</li>
          ))}
        </ol>
      </details>
    </section>
  );
}
