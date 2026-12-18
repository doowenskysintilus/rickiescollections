import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  reviewSupplier,
  saveReturnPolicy,
  saveSupplierProfile,
} from "@/features/admin/supplier-actions";
import { PRODUCT_TYPES } from "@/types/catalog";
import { VERIFICATION, type SupplierDetail, type SupplierProfile } from "@/types/suppliers";

const COUNTRY = new Intl.DisplayNames("fr", { type: "region" });
const country = (code: string) => COUNTRY.of(code) ?? code;

const SHORT = [
  ["warehouses", "Entrepôts", 300],
  ["handling_time", "Délai de préparation", 200],
  ["shipping_time", "Délai d’expédition annoncé", 200],
  ["shipping_fees", "Frais de livraison", 300],
  ["access_fees", "Frais d’accès ou d’abonnement", 300],
] as const;
const LONG = [
  ["brands", "Marques distribuées"],
  ["dropshipping_policy", "Politique de dropshipping"],
  ["notes", "Notes de l’équipe"],
] as const;
const DAYS = [
  ["defect_claim_days", "Signaler un défaut (jours)"],
  ["wrong_item_claim_days", "Signaler une erreur (jours)"],
  ["lost_parcel_claim_days", "Signaler un colis perdu (jours)"],
  ["change_of_mind_days", "Changement d’avis (jours)"],
] as const;
const CONDITIONS = [
  ["refund_conditions", "Conditions de remboursement", 500],
  ["replacement_conditions", "Conditions de remplacement", 500],
  ["return_shipping", "Frais de retour", 300],
  ["required_evidence", "Preuves demandées", 300],
] as const;

function Site({ url }: { url: string }) {
  return (
    <a href={url} className="lien break-all" target="_blank" rel="noreferrer">
      {url}
    </a>
  );
}

function Facts({ profile }: { profile: SupplierProfile }) {
  const facts: [string, React.ReactNode][] = [
    ["Site officiel", profile.website && <Site key="site" url={profile.website} />],
    ["Pays d’origine", profile.country && country(profile.country)],
    ["Pays livrés", profile.delivery_countries.map(country).join(", ")],
    ["Types de produits", profile.product_types.map((t) => PRODUCT_TYPES[t]).join(", ")],
    ...SHORT.map(([key, label]): [string, React.ReactNode] => [label, profile[key]]),
    [
      "Documentation de l’API",
      profile.api_docs_url && <Site key="api" url={profile.api_docs_url} />,
    ],
    ["Authentification", profile.api_authentication],
    ["Limites de requêtes", profile.api_limits],
    ...LONG.map(([key, label]): [string, React.ReactNode] => [label, profile[key]]),
  ];
  const missing = facts
    .filter(([, value]) => !value)
    .map(([label]) => label[0].toLowerCase() + label.slice(1));
  return (
    <>
      <dl className="mt-4 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        {facts
          .filter(([, value]) => value)
          .map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-muted">{label}</dt>
              <dd className="whitespace-pre-line break-words">{value}</dd>
            </div>
          ))}
      </dl>
      {missing.length > 0 && (
        <p className="mt-4 text-sm text-muted">Reste à demander : {missing.join(", ")}.</p>
      )}
      {profile.read_on && (
        <p className="mt-1 text-sm text-muted">Informations relevées le {profile.read_on}.</p>
      )}
    </>
  );
}

function Textarea({
  id,
  label,
  ...props
}: { id: string; label: string } & React.ComponentProps<"textarea">) {
  return (
    <div>
      <label htmlFor={id} className="label">
        {label}
      </label>
      <textarea id={id} rows={3} maxLength={5000} className="input" {...props} />
    </div>
  );
}

/** What the supplier states, the team's decision, and its return terms. */
export function SupplierProfileSection({ supplier: s }: { supplier: SupplierDetail }) {
  const profile = s.profile;
  const policy = s.return_policy;
  const hidden = <input type="hidden" name="supplier_id" value={s.id} />;
  return (
    <section aria-labelledby="fiche-fournisseur" className="card mb-6 p-5 sm:p-6">
      <h2 id="fiche-fournisseur" className="titre-section">
        Fiche et vérification
      </h2>
      {profile ? (
        <Facts profile={profile} />
      ) : (
        <p className="mt-1 text-sm text-muted">Rien n’est encore noté sur ce fournisseur.</p>
      )}

      <details className="mt-5 border-t border-line pt-4">
        <summary className="lien cursor-pointer py-1 font-semibold">Modifier la fiche</summary>
        <p className="mt-2 max-w-prose text-sm text-muted">
          Notez seulement ce que le fournisseur indique lui-même, et laissez vide le reste.
        </p>
        <form action={saveSupplierProfile} className="mt-4 grid gap-4 sm:grid-cols-2">
          {hidden}
          <Field
            label="Site officiel"
            name="website"
            type="url"
            maxLength={500}
            defaultValue={profile?.website}
          />
          <Field
            label="Pays d’origine"
            name="country"
            maxLength={2}
            pattern="[A-Za-z]{2}"
            hint="Code de deux lettres : CA, US, FR."
            defaultValue={profile?.country}
          />
          <Field
            label="Pays livrés"
            name="delivery_countries"
            hint="Codes séparés par des virgules, tels qu’il les publie."
            defaultValue={profile?.delivery_countries.join(", ")}
          />
          {SHORT.map(([name, label, size]) => (
            <Field
              key={name}
              label={label}
              name={name}
              maxLength={size}
              defaultValue={profile?.[name]}
            />
          ))}
          <Field
            label="Documentation officielle de l’API"
            name="api_docs_url"
            type="url"
            maxLength={500}
            defaultValue={profile?.api_docs_url}
          />
          <Field
            label="Authentification de l’API"
            name="api_authentication"
            maxLength={300}
            hint="La méthode seulement, jamais la clé."
            defaultValue={profile?.api_authentication}
          />
          <Field
            label="Limites de requêtes"
            name="api_limits"
            maxLength={300}
            defaultValue={profile?.api_limits}
          />
          <Field
            label="Informations relevées le"
            name="read_on"
            type="date"
            defaultValue={profile?.read_on ?? ""}
          />
          <fieldset className="sm:col-span-2">
            <legend className="label">Types de produits vendus</legend>
            {Object.entries(PRODUCT_TYPES).map(([value, label]) => (
              <label key={value} className="mr-5 inline-flex items-center gap-2 py-2">
                <input
                  type="checkbox"
                  name="product_types"
                  value={value}
                  defaultChecked={profile?.product_types.some((t) => t === value)}
                />
                {label}
              </label>
            ))}
          </fieldset>
          {LONG.map(([name, label]) => (
            <Textarea
              key={name}
              id={`fiche-${name}`}
              label={label}
              name={name}
              defaultValue={profile?.[name]}
            />
          ))}
          <div className="sm:col-span-2">
            <SubmitButton>Enregistrer la fiche</SubmitButton>
          </div>
        </form>
      </details>

      <details className="mt-4 border-t border-line pt-4" open={s.verification === "UNDER_REVIEW"}>
        <summary className="lien cursor-pointer py-1 font-semibold">Décider du statut</summary>
        {profile?.reviewed_on && (
          <p className="mt-2 break-words text-sm text-muted">
            Décidé le {profile.reviewed_on}
            {profile.evidence && `, preuve : ${profile.evidence}`}
          </p>
        )}
        <form action={reviewSupplier} className="mt-3 grid items-start gap-4 sm:grid-cols-2">
          {hidden}
          <div>
            <label htmlFor="statut-fournisseur" className="label">
              Statut
            </label>
            <select
              id="statut-fournisseur"
              key={s.verification}
              name="status"
              defaultValue={s.verification}
              className="input"
            >
              {Object.entries(VERIFICATION).map(([value, [label]]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <Field
            label="Preuve"
            name="evidence"
            maxLength={500}
            hint="Contrat, courriel ou facture. Obligatoire pour tout statut « Vérifié »."
            defaultValue={profile?.evidence}
          />
          <p className="max-w-prose text-sm text-muted sm:col-span-2">
            Un parfum ne peut être vendu que par un fournisseur vérifié. « Inactif » et « Refusé »
            désactivent le fournisseur et retirent de la vente les produits qui ne dépendent que de
            lui.
          </p>
          <div className="sm:col-span-2">
            <SubmitButton className="btn btn-secondary">Enregistrer le statut</SubmitButton>
          </div>
        </form>
      </details>

      <details className="mt-4 border-t border-line pt-4">
        <summary className="lien cursor-pointer py-1 font-semibold">
          Conditions de retour et de remboursement
        </summary>
        <form action={saveReturnPolicy} className="mt-4 grid gap-4 sm:grid-cols-2">
          {hidden}
          {DAYS.map(([name, label]) => (
            <Field
              key={name}
              label={label}
              name={name}
              type="number"
              min={0}
              max={720}
              defaultValue={policy?.[name] ?? ""}
            />
          ))}
          {CONDITIONS.map(([name, label, size]) => (
            <Textarea
              key={name}
              id={`retour-${name}`}
              label={label}
              name={name}
              maxLength={size}
              defaultValue={policy?.[name]}
            />
          ))}
          <Field
            label="Page où ces conditions sont publiées"
            name="source_url"
            type="url"
            maxLength={500}
            defaultValue={policy?.source_url}
          />
          <p className="text-sm text-muted sm:col-span-2">
            Un délai vide veut dire inconnu ; 0 veut dire refusé.
          </p>
          <div className="sm:col-span-2">
            <SubmitButton className="btn btn-secondary">Enregistrer les conditions</SubmitButton>
          </div>
        </form>
      </details>
    </section>
  );
}
