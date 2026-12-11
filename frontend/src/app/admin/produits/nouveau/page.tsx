import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { createProduct } from "@/features/admin/product-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { Brand, Category } from "@/types/catalog";

export const metadata: Metadata = { title: "Nouveau produit" };

const TYPES = [
  ["HUMAN_HAIR", "Cheveux naturels"],
  ["SYNTHETIC_HAIR", "Cheveux synthétiques"],
  ["HAIRCARE", "Soin capillaire"],
  ["ACCESSORY", "Accessoire"],
  ["STYLING_TOOL", "Outil de coiffure"],
  ["JEWELRY", "Bijou"],
];

export default async function NewProductPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m } = await readParams(searchParams);
  const [brands, categories] = await Promise.all([
    api<{ items: Brand[] }>("/brands"),
    api<{ items: Category[] }>("/categories"),
  ]);

  // Sub-categories share names ("Colliers"), so show where each one sits.
  const all = categories.data?.items ?? [];
  const path = (category: Category): string => {
    const parent = all.find((c) => c.id === category.parent_id);
    return parent ? `${path(parent)} › ${category.name}` : category.name;
  };

  return (
    <>
      <PageHeader title="Nouveau produit">
        <p className="text-muted">
          Il reste en brouillon. Vous ajouterez les photos et les vidéos à l’étape suivante.
        </p>
      </PageHeader>
      <div className="max-w-2xl">
      <Notice code={m} />
      <form action={createProduct} className="card space-y-5 p-5 sm:p-6">
        <Field label="Nom de l’article" name="title" required maxLength={200} />
        <div>
          <label htmlFor="champ-description" className="label">
            Description (matière, dimensions, entretien)
          </label>
          <textarea
            id="champ-description"
            name="description"
            rows={5}
            maxLength={20000}
            className="input"
          />
        </div>
        <div>
          <label htmlFor="champ-type" className="label">
            Type
          </label>
          <select id="champ-type" name="product_type" required className="input">
            {TYPES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label htmlFor="champ-brand" className="label">
              Marque
            </label>
            <select id="champ-brand" name="brand_id" className="input">
              {brands.data?.items.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>
          <Field label="Ou créer ma marque" name="new_brand" maxLength={150} />
          <div>
            <label htmlFor="champ-category" className="label">
              Catégorie
            </label>
            <select id="champ-category" name="category_id" className="input">
              {all.map((c) => (
                <option key={c.id} value={c.id}>
                  {path(c)}
                </option>
              ))}
            </select>
          </div>
          <Field label="Ou créer une catégorie" name="new_category" maxLength={120} />
          <Field label="Prix de vente" name="price" inputMode="decimal" required />
          <div>
            <label htmlFor="champ-currency" className="label">
              Devise
            </label>
            <select id="champ-currency" name="currency" className="input">
              <option>CAD</option>
              <option>USD</option>
            </select>
          </div>
          <Field
            label="Nom du modèle (facultatif)"
            name="variant_name"
            maxLength={150}
            hint="Ex. : Taille 7, 18 pouces, Doré"
          />
          <Field label="Référence (facultatif)" name="sku" maxLength={80} />
        </div>
        <SubmitButton>Créer le produit</SubmitButton>
      </form>
      </div>
    </>
  );
}
