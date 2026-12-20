import { Field } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { saveEnglish } from "@/features/admin/product-actions";
import type { AdminProduct } from "@/types/admin-catalog";

const KINDS: Record<string, string> = {
  model: "Modèle",
  option: "Option",
  note: "Note du parfum",
  part: "Partie",
  closure: "Fermeture",
  care: "Entretien",
  photo: "Photo",
};

type Row = AdminProduct["english"][number] & { index: number };

function TextRow({ row }: { row: Row }) {
  const id = `anglais-${row.index}`;
  const input = {
    id,
    name: `en_${row.index}`,
    lang: "en",
    defaultValue: row.english ?? "",
    required: !row.english,
    maxLength: 1000,
    autoComplete: "off",
    className: "input",
  };
  return (
    <li className="grid items-center gap-x-4 gap-y-1.5 py-3 sm:grid-cols-2">
      {/* JSON keeps the line breaks exactly as they are: the French text is the key. */}
      <input type="hidden" name={`fr_${row.index}`} value={JSON.stringify(row.text)} />
      <label htmlFor={id} className="min-w-0 break-words">
        <span className="block text-sm text-muted">{KINDS[row.kind]}</span>
        <span className="whitespace-pre-line font-semibold">{row.text}</span>
      </label>
      {row.text.length > 80 ? <textarea {...input} rows={3} /> : <input {...input} />}
    </li>
  );
}

/** The short texts of the product page, side by side. All are needed to be on sale. */
export function EnglishForm({ product }: { product: AdminProduct }) {
  const rows = product.english.map((row, index) => ({ ...row, index }));
  const missing = rows.filter((row) => !row.english);
  const done = rows.filter((row) => row.english);
  const category = product.category_to_name;
  if (rows.length === 0 && !category) return null;

  return (
    <section aria-labelledby="anglais" className="card mt-6 p-5 sm:p-6">
      <h2 id="anglais" className="titre-section">
        Textes en anglais
      </h2>
      <p className="mt-1 max-w-prose text-sm text-muted">
        Chaque texte de la fiche doit exister dans les deux langues pour la mise en vente. Les mots
        courants (couleurs, tailles, notes) sont déjà traduits ; vous pouvez les changer.
      </p>
      <form action={saveEnglish} className="mt-4">
        <input type="hidden" name="product_id" value={product.id} />
        {category && (
          <Field
            label={`Catégorie « ${category.name} » en anglais`}
            name="category_en"
            lang="en"
            required
            maxLength={120}
            defaultValue={category.name_en ?? ""}
            hint="Vaut pour tous les articles de cette catégorie."
          />
        )}
        {missing.length > 0 && (
          <>
            <h3 className="mt-5 font-semibold text-danger">À traduire ({missing.length})</h3>
            <ul className="divide-y divide-line">
              {missing.map((row) => (
                <TextRow key={row.text} row={row} />
              ))}
            </ul>
          </>
        )}
        {done.length > 0 && (
          <details className="mt-4">
            <summary className="lien cursor-pointer py-1 font-semibold">
              Déjà traduits ({done.length})
            </summary>
            <ul className="divide-y divide-line">
              {done.map((row) => (
                <TextRow key={row.text} row={row} />
              ))}
            </ul>
          </details>
        )}
        <SubmitButton className="btn btn-primary mt-5">Enregistrer l’anglais</SubmitButton>
      </form>
    </section>
  );
}
