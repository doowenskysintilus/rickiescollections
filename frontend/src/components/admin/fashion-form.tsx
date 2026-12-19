import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveFashion } from "@/features/admin/product-actions";
import {
  COMPOSITION_ROWS,
  FASHION_AUDIENCES,
  FASHION_SEASONS,
  FITS,
  MATERIALS,
  SIZE_SYSTEMS,
  type Fashion,
} from "@/types/fashion";

const CHOICES = [
  ["audience", "Pour", FASHION_AUDIENCES],
  ["fit", "Coupe", FITS],
  ["size_system", "Système de tailles", SIZE_SYSTEMS],
] as const;

function Choice({
  name,
  label,
  options,
  value,
}: {
  name: string;
  label: string;
  options: Record<string, string>;
  value: string | null | undefined;
}) {
  return (
    <div className="lg:col-span-4">
      <label htmlFor={`mode-${name}`} className="label">
        {label}
      </label>
      <select id={`mode-${name}`} name={name} defaultValue={value ?? ""} className="input">
        <option value="">Non communiqué</option>
        {Object.entries(options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

export function FashionForm({
  productId,
  fashion,
  bag,
}: {
  productId: number;
  fashion: Fashion | null;
  bag: boolean;
}) {
  const lines = fashion?.composition ?? [];
  return (
    <section aria-labelledby="mode" className="card mt-6 p-5 sm:p-6">
      <h2 id="mode" className="titre-section">
        Fiche mode
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Recopiez uniquement ce que la marque ou le fournisseur indique : un champ laissé vide
        n’apparaît pas dans la boutique. Ne notez « cuir véritable » que si c’est écrit ; un
        similicuir se note « cuir synthétique ».
      </p>
      <form action={saveFashion} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-12">
        <input type="hidden" name="product_id" value={productId} />
        {CHOICES.map(([name, label, options]) => (
          <Choice key={name} name={name} label={label} options={options} value={fashion?.[name]} />
        ))}

        <fieldset className="sm:col-span-2 lg:col-span-12">
          <legend className="label">Composition</legend>
          <p className="mb-2 text-sm text-muted">
            Une ligne par matière. La partie est facultative (tige, semelle, doublure) ; les parts
            d’une même partie font 100 % quand elles sont toutes connues.
          </p>
          <div className="grid gap-2">
            {Array.from({ length: COMPOSITION_ROWS }, (_, i) => (
              <div key={i} className="grid grid-cols-[1fr_1.4fr_5.5rem] gap-2">
                <input
                  name={`part_${i}`}
                  aria-label={`Partie, ligne ${i + 1}`}
                  placeholder="Partie"
                  maxLength={40}
                  defaultValue={lines[i]?.part ?? ""}
                  className="input"
                />
                <select
                  name={`material_${i}`}
                  aria-label={`Matière, ligne ${i + 1}`}
                  defaultValue={lines[i]?.material ?? ""}
                  className="input"
                >
                  <option value="">Matière</option>
                  {Object.entries(MATERIALS).map(([key, text]) => (
                    <option key={key} value={key}>
                      {text}
                    </option>
                  ))}
                </select>
                <input
                  name={`percent_${i}`}
                  aria-label={`Part en pourcentage, ligne ${i + 1}`}
                  placeholder="%"
                  type="number"
                  min={1}
                  max={100}
                  inputMode="numeric"
                  defaultValue={lines[i]?.percent ?? ""}
                  className="input"
                />
              </div>
            ))}
          </div>
        </fieldset>

        <div className="sm:col-span-2 lg:col-span-8">
          <Field
            label="Source"
            id="mode-source"
            name="source"
            maxLength={300}
            hint="Où la composition et l’origine sont écrites : lien de la fiche fournisseur, étiquette, site de la marque. Obligatoire dès qu’une matière ou une origine est donnée."
            defaultValue={fashion?.source ?? ""}
          />
        </div>
        <div className="lg:col-span-4">
          <Field
            label="Pays d’origine"
            id="mode-origin"
            name="origin_country"
            maxLength={2}
            hint="Code à deux lettres, par exemple PT ou CN."
            defaultValue={fashion?.origin_country ?? ""}
          />
        </div>
        <div className="sm:col-span-2 lg:col-span-12">
          <label htmlFor="mode-care" className="label">
            Entretien
          </label>
          <textarea
            id="mode-care"
            name="care"
            rows={2}
            maxLength={1000}
            defaultValue={fashion?.care ?? ""}
            className="input"
          />
        </div>

        {bag && (
          <>
            <div className="lg:col-span-4">
              <Field
                label="Fermeture"
                id="mode-closure"
                name="closure"
                maxLength={60}
                defaultValue={fashion?.closure ?? ""}
              />
            </div>
            <div className="lg:col-span-4">
              <Field
                label="Compartiments"
                id="mode-compartments"
                name="compartments"
                type="number"
                min={0}
                max={50}
                defaultValue={fashion?.compartments ?? ""}
              />
            </div>
            <div className="lg:col-span-4">
              <Field
                label="Longueur de bandoulière (mm)"
                id="mode-strap"
                name="strap_drop_mm"
                type="number"
                min={1}
                max={2000}
                defaultValue={fashion?.strap_drop_mm ?? ""}
              />
            </div>
          </>
        )}

        <fieldset className="sm:col-span-2 lg:col-span-12">
          <legend className="label">Saisons</legend>
          {Object.entries(FASHION_SEASONS).map(([value, text]) => (
            <label key={value} className="mr-5 inline-flex items-center gap-2 py-2">
              <input
                type="checkbox"
                name="seasons"
                value={value}
                defaultChecked={fashion?.seasons.some((s) => s === value)}
              />
              {text}
            </label>
          ))}
        </fieldset>
        <div className="sm:col-span-2 lg:col-span-12">
          <SubmitButton>Enregistrer la fiche</SubmitButton>
        </div>
      </form>
    </section>
  );
}
