import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveShippingReview } from "@/features/admin/product-actions";

export type ShippingReview = {
  supplier_product_id: number;
  sku: string;
  title: string;
  supplier: string;
  supplier_says: Record<string, string>;
  status: keyof typeof STATUSES;
  reviewed_on: string | null;
  transport_class: string | null;
  contains_alcohol: boolean | null;
  safety_sheet: string | null;
  air_allowed: boolean | null;
  carriers: string[] | null;
  carrier_restrictions: string | null;
  countries: string[] | null;
  excluded_regions: string[] | null;
  packaging: string | null;
  documents: string | null;
  customs_restrictions: string | null;
  evidence: string | null;
  variants: string[];
  delivers_to: string[];
};

const STATUSES = {
  SHIPPING_REVIEW_REQUIRED: ["À vérifier", "badge-alerte"],
  SHIPPING_APPROVED: ["Approuvé", "badge-succes"],
  SHIPPING_RESTRICTED: ["Approuvé avec restrictions", "badge-succes"],
  DESTINATION_NOT_SUPPORTED: ["Destination non desservie", "badge-danger"],
} as const;
const COUNTRIES = { CA: "Canada", US: "États-Unis" } as const;
const TEXTS = [
  ["carrier_restrictions", "Restrictions des transporteurs"],
  ["packaging", "Emballage exigé"],
  ["documents", "Documents de transport"],
  ["customs_restrictions", "Restrictions douanières"],
] as const;

const asChoice = (value: boolean | null) => (value === null ? "" : String(value));

function YesNo({
  name,
  label,
  value,
  id,
}: {
  name: string;
  label: string;
  value: boolean | null;
  id: string;
}) {
  return (
    <div>
      <label htmlFor={id} className="label">
        {label}
      </label>
      <select id={id} name={name} defaultValue={asChoice(value)} className="input">
        <option value="">Non communiqué</option>
        <option value="true">Oui</option>
        <option value="false">Non</option>
      </select>
    </div>
  );
}

export function ShippingReviews({
  productId,
  items,
}: {
  productId: number;
  items: ShippingReview[];
}) {
  return (
    <section aria-labelledby="transport" className="card mt-6 p-5 sm:p-6">
      <h2 id="transport" className="titre-section">
        Transport
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Un parfum ne se vend qu’après votre approbation, article fournisseur par article
        fournisseur. Recopiez la réponse écrite du fournisseur : rien n’est supposé expédiable par
        avion ni à l’étranger.
      </p>
      {items.length === 0 && (
        <p className="mt-4 text-sm text-muted">
          Aucun article fournisseur n’est encore lié à ce parfum. Ajoutez une source à un modèle.
        </p>
      )}
      <div className="mt-4 space-y-4">
        {items.map((item) => {
          const key = `transport-${item.supplier_product_id}`;
          const [statusText, badge] = STATUSES[item.status];
          const says = Object.entries(item.supplier_says);
          return (
            <details
              key={item.supplier_product_id}
              open={item.status === "SHIPPING_REVIEW_REQUIRED"}
              className="rounded-control border border-line"
            >
              <summary className="flex cursor-pointer flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
                <span className="font-medium">{item.title}</span>
                <span className="text-sm text-muted">
                  {item.supplier}, réf. {item.sku}
                </span>
                <span className={`badge ${badge}`}>{statusText}</span>
              </summary>
              <form
                action={saveShippingReview}
                className="grid gap-4 border-t border-line p-4 sm:grid-cols-2 lg:grid-cols-3"
              >
                <input type="hidden" name="product_id" value={productId} />
                <input type="hidden" name="supplier_product_id" value={item.supplier_product_id} />
                <p className="text-sm text-muted sm:col-span-2 lg:col-span-3">
                  Modèles : {item.variants.join(", ")}. Le fournisseur livre :{" "}
                  {item.delivers_to
                    .map((c) => COUNTRIES[c as keyof typeof COUNTRIES] ?? c)
                    .join(", ") || "aucun pays indiqué"}
                  .
                  {says.length > 0 &&
                    ` Son catalogue indique : ${says.map(([k, v]) => `${k === "carrier" ? "transporteur" : "type"} ${v}`).join(", ")} (à confirmer).`}
                  {item.reviewed_on && ` Dernière décision le ${item.reviewed_on}.`}
                </p>
                <div>
                  <label htmlFor={`${key}-status`} className="label">
                    Décision
                  </label>
                  <select
                    id={`${key}-status`}
                    name="status"
                    defaultValue={item.status}
                    className="input"
                  >
                    {Object.entries(STATUSES).map(([value, [text]]) => (
                      <option key={value} value={value}>
                        {text}
                      </option>
                    ))}
                  </select>
                </div>
                <Field
                  id={`${key}-class`}
                  name="transport_class"
                  label="Classe de transport"
                  hint="Telle que le fournisseur la donne, ex. UN1266, quantité limitée."
                  defaultValue={item.transport_class ?? ""}
                  maxLength={120}
                />
                <Field
                  id={`${key}-evidence`}
                  name="evidence"
                  label="Preuve écrite"
                  hint="Lien ou référence du courriel du fournisseur."
                  defaultValue={item.evidence ?? ""}
                  maxLength={500}
                />
                <YesNo
                  id={`${key}-alcohol`}
                  name="contains_alcohol"
                  label="Contient de l’alcool"
                  value={item.contains_alcohol}
                />
                <YesNo
                  id={`${key}-air`}
                  name="air_allowed"
                  label="Transport aérien permis"
                  value={item.air_allowed}
                />
                <Field
                  id={`${key}-sheet`}
                  name="safety_sheet"
                  label="Fiche de données de sécurité"
                  defaultValue={item.safety_sheet ?? ""}
                  maxLength={500}
                />
                <Field
                  id={`${key}-carriers`}
                  name="carriers"
                  label="Transporteurs autorisés"
                  hint="Séparés par des virgules."
                  defaultValue={(item.carriers ?? []).join(", ")}
                />
                <fieldset>
                  <legend className="label">Pays autorisés</legend>
                  <div className="flex gap-4 pt-2">
                    {Object.entries(COUNTRIES).map(([code, name]) => (
                      <label key={code} className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          name="countries"
                          value={code}
                          defaultChecked={item.countries?.includes(code) ?? false}
                        />
                        {name}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <Field
                  id={`${key}-regions`}
                  name="excluded_regions"
                  label="Provinces ou États exclus"
                  hint="Codes à deux lettres, ex. NU, HI, AK."
                  defaultValue={(item.excluded_regions ?? []).join(", ")}
                />
                {TEXTS.map(([name, label]) => (
                  <div key={name} className="sm:col-span-2 lg:col-span-3">
                    <label htmlFor={`${key}-${name}`} className="label">
                      {label}
                    </label>
                    <textarea
                      id={`${key}-${name}`}
                      name={name}
                      rows={2}
                      maxLength={1000}
                      defaultValue={item[name] ?? ""}
                      className="input"
                    />
                  </div>
                ))}
                <div className="sm:col-span-2 lg:col-span-3">
                  <SubmitButton className="btn btn-primary">Enregistrer la décision</SubmitButton>
                </div>
              </form>
            </details>
          );
        })}
      </div>
    </section>
  );
}
