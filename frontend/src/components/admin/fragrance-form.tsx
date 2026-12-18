import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveFragrance } from "@/features/admin/product-actions";
import {
  AUDIENCES,
  CONCENTRATIONS,
  FAMILIES,
  INTENSITIES,
  OCCASIONS,
  SEASONS,
  type Fragrance,
} from "@/types/fragrance";

const CHOICES = [
  ["concentration", "Concentration", CONCENTRATIONS],
  ["family", "Famille olfactive", FAMILIES],
  ["audience", "Pour", AUDIENCES],
  ["intensity", "Intensité", INTENSITIES],
] as const;
const NOTES = [
  ["top_notes", "Notes de tête"],
  ["heart_notes", "Notes de cœur"],
  ["base_notes", "Notes de fond"],
] as const;
const GROUPS = [
  ["occasions", "Occasions", OCCASIONS],
  ["seasons", "Saisons", SEASONS],
] as const;

export function FragranceForm({
  productId,
  fragrance,
}: {
  productId: number;
  fragrance: Fragrance | null;
}) {
  return (
    <section aria-labelledby="parfum" className="card mt-6 p-5 sm:p-6">
      <h2 id="parfum" className="titre-section">
        Fiche du parfum
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Recopiez uniquement ce que la marque ou le fournisseur indique. Un champ laissé vide
        n’apparaît pas dans la boutique.
      </p>
      <form action={saveFragrance} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-12">
        <input type="hidden" name="product_id" value={productId} />
        {CHOICES.map(([name, label, options]) => (
          <div key={name} className="lg:col-span-3">
            <label htmlFor={`parfum-${name}`} className="label">
              {label}
            </label>
            <select
              id={`parfum-${name}`}
              name={name}
              defaultValue={fragrance?.[name] ?? ""}
              className="input"
            >
              <option value="">Non communiqué</option>
              {Object.entries(options).map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </select>
          </div>
        ))}
        {NOTES.map(([name, label]) => (
          <div key={name} className="sm:col-span-2 lg:col-span-4">
            <Field
              label={label}
              id={`parfum-${name}`}
              name={name}
              hint="Séparées par des virgules."
              defaultValue={fragrance?.[name].join(", ")}
            />
          </div>
        ))}
        {GROUPS.map(([name, label, options]) => (
          <fieldset key={name} className="sm:col-span-2 lg:col-span-6">
            <legend className="label">{label}</legend>
            {Object.entries(options).map(([value, text]) => (
              <label key={value} className="mr-5 inline-flex items-center gap-2 py-2">
                <input
                  type="checkbox"
                  name={name}
                  value={value}
                  defaultChecked={fragrance?.[name].some((v) => v === value)}
                />
                {text}
              </label>
            ))}
          </fieldset>
        ))}
        <div className="sm:col-span-2 lg:col-span-12">
          <SubmitButton>Enregistrer la fiche</SubmitButton>
        </div>
      </form>
    </section>
  );
}
