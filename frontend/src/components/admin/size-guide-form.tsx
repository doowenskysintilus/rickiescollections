import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveSizeGuide } from "@/features/admin/size-guide-actions";
import type { Brand, Category } from "@/types/catalog";
import { GUIDE_COLUMNS, GUIDE_ROWS, SIZE_SYSTEMS, type StoredSizeGuide } from "@/types/fashion";

/** The Mode department, family by family: a guide set on a family covers its sub-categories. */
function CategorySelect({ id, categories }: { id: string; categories: Category[] }) {
  const root = categories.find((c) => c.slug === "mode");
  const children = (parent: number) => categories.filter((c) => c.parent_id === parent);
  return (
    <div>
      <label htmlFor={id} className="label">
        Catégorie
      </label>
      <select id={id} name="category_id" required defaultValue="" className="input">
        <option value="">Choisir…</option>
        {root &&
          children(root.id).map((family) => (
            <optgroup key={family.id} label={family.name}>
              <option value={family.id}>{family.name} (toute la famille)</option>
              {children(family.id).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </optgroup>
          ))}
      </select>
    </div>
  );
}

export function SizeGuideForm({
  guide,
  brands,
  categories,
}: {
  guide?: StoredSizeGuide;
  brands: Brand[];
  categories: Category[];
}) {
  const key = guide ? `guide-${guide.id}` : "guide-nouveau";
  const rows = Array.from({ length: GUIDE_ROWS }, (_, i) => guide?.rows[i]);
  return (
    <form action={saveSizeGuide} className="mt-4 grid items-start gap-4 sm:grid-cols-2">
      {guide ? (
        <>
          <input type="hidden" name="brand_id" value={guide.brand_id} />
          <input type="hidden" name="category_id" value={guide.category_id} />
          <p className="text-sm text-muted sm:col-span-2">
            Pour une autre marque ou une autre catégorie, ajoutez un nouveau guide.
          </p>
        </>
      ) : (
        <>
          <div>
            <label htmlFor={`${key}-marque`} className="label">
              Marque
            </label>
            <select
              id={`${key}-marque`}
              name="brand_id"
              required
              defaultValue=""
              className="input"
            >
              <option value="">Choisir…</option>
              {brands.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>
          <CategorySelect id={`${key}-categorie`} categories={categories} />
        </>
      )}
      <div>
        <label htmlFor={`${key}-systeme`} className="label">
          Système de la colonne Taille
        </label>
        <select
          id={`${key}-systeme`}
          name="size_system"
          defaultValue={guide?.size_system ?? "ALPHA"}
          className="input"
        >
          {Object.entries(SIZE_SYSTEMS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <Field
        label="Source"
        id={`${key}-source`}
        name="source"
        required
        minLength={3}
        maxLength={300}
        defaultValue={guide?.source ?? ""}
        hint="Lien du guide publié par la marque, ou fiche du fournisseur."
      />

      <fieldset className="min-w-0 sm:col-span-2">
        <legend className="label">Tailles</legend>
        <p className="text-sm text-muted">
          Recopiez le guide de la marque tel quel. Laissez vide une colonne qu’elle ne donne pas :
          rien n’est converti ni deviné.
        </p>
        <div className="mt-2 overflow-x-auto">
          <table className="min-w-max text-left text-sm">
            <thead>
              <tr>
                <th scope="col" className="pb-1 pr-2 font-semibold">
                  Taille
                </th>
                {GUIDE_COLUMNS.map(([column, label]) => (
                  <th key={column} scope="col" className="pb-1 pr-2 font-semibold">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i}>
                  <td className="py-1 pr-2">
                    <input
                      name={`size_${i}`}
                      aria-label={`Taille, ligne ${i + 1}`}
                      defaultValue={row?.size ?? ""}
                      maxLength={20}
                      autoComplete="off"
                      className="input w-24"
                    />
                  </td>
                  {GUIDE_COLUMNS.map(([column, label]) => (
                    <td key={column} className="py-1 pr-2">
                      <input
                        name={`${column}_${i}`}
                        aria-label={`${label}, ligne ${i + 1}`}
                        defaultValue={row?.[column] ?? ""}
                        inputMode={column.endsWith("_cm") ? "decimal" : undefined}
                        maxLength={20}
                        autoComplete="off"
                        className="input w-24"
                      />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </fieldset>

      <div className="sm:col-span-2">
        <label htmlFor={`${key}-notes`} className="label">
          Conseil de la marque (facultatif)
        </label>
        <textarea
          id={`${key}-notes`}
          name="notes"
          rows={2}
          maxLength={1000}
          defaultValue={guide?.notes ?? ""}
          className="input"
        />
      </div>
      <div className="sm:col-span-2">
        <label htmlFor={`${key}-notes-en`} className="label">
          Le même conseil en anglais
        </label>
        <textarea
          id={`${key}-notes-en`}
          name="notes_en"
          lang="en"
          rows={2}
          maxLength={1000}
          defaultValue={guide?.notes_en ?? ""}
          className="input"
        />
      </div>
      <div className="sm:col-span-2">
        <SubmitButton>{guide ? "Enregistrer le guide" : "Ajouter le guide"}</SubmitButton>
      </div>
    </form>
  );
}
