import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { createProduct } from "@/features/admin/product-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { PRODUCT_TYPES, type Brand, type Category } from "@/types/catalog";

export const metadata: Metadata = { title: "Nouveau produit" };

interface Preview {
  source_url: string;
  title: string;
  description: string;
  images: string[];
  price: string;
  currency: string;
  brand: string;
  brand_id: number | null;
  sku: string;
}

export default async function NewProductPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("catalog.write");
  const { m, lien } = await readParams(searchParams);
  const [brands, categories, read] = await Promise.all([
    api<{ items: Brand[] }>("/brands"),
    api<{ items: Category[] }>("/categories"),
    lien
      ? api<Preview>("/admin/products/from-link", { method: "POST", body: { url: lien } })
      : null,
  ]);
  const found = read?.ok ? read.data : null;
  // The form only sells in CAD or USD: another currency is shown, not converted.
  const sellable = found && ["CAD", "USD"].includes(found.currency);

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
          Il reste en brouillon : vous pourrez tout modifier, ajouter des photos et des vidéos avant
          de le publier.
        </p>
      </PageHeader>
      <div className="max-w-2xl space-y-6">
        <form className="card space-y-3 p-5 sm:p-6">
          <h2 className="titre-section">Remplir depuis la page du produit</h2>
          <p className="text-sm text-muted">
            Collez l’adresse de la page du produit chez le fournisseur : le nom, la description, les
            photos, le prix, la marque et la référence publiés par la page remplissent le
            formulaire. Les produits d’un fournisseur relié par API s’importent depuis sa fiche dans
            Fournisseurs.
          </p>
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-0 flex-1 basis-64">
              <Field
                label="Adresse de la page"
                name="lien"
                type="url"
                required
                defaultValue={lien}
                placeholder="https://"
              />
            </div>
            <SubmitButton>Lire la page</SubmitButton>
          </div>
          {read && !read.ok && <Notice code={read.code} />}
          {found && (
            <p
              role="status"
              className="rounded-control bg-succes-pale px-4 py-3 text-sm text-succes"
            >
              Informations trouvées : vérifiez-les ci-dessous, complétez la catégorie, puis créez le
              produit.{" "}
              <Link href="/admin/produits/nouveau" className="lien">
                Vider le formulaire
              </Link>
            </p>
          )}
        </form>

        <Notice code={m} />
        <form
          action={createProduct}
          key={found?.source_url ?? "vide"}
          className="card space-y-5 p-5 sm:p-6"
        >
          {found && <input type="hidden" name="lien" value={found.source_url} />}
          <Field
            label="Nom de l’article"
            name="title"
            required
            maxLength={200}
            defaultValue={found?.title.slice(0, 200)}
          />
          <div>
            <label htmlFor="champ-description" className="label">
              Description (matière, dimensions, entretien)
            </label>
            <textarea
              id="champ-description"
              name="description"
              rows={found?.description ? 10 : 5}
              maxLength={20000}
              defaultValue={found?.description}
              className="input"
            />
            {found && (
              <p className="mt-1 text-xs text-muted">
                Texte du fournisseur : relisez-le et retirez toute promesse que vous ne pouvez pas
                prouver (matière, qualité, délais).
              </p>
            )}
          </div>

          <Field
            label="Nom en anglais"
            name="title_en"
            lang="en"
            required
            maxLength={200}
          />
          <div>
            <label htmlFor="champ-description-en" className="label">
              Description en anglais
            </label>
            <textarea
              id="champ-description-en"
              name="description_en"
              lang="en"
              rows={5}
              maxLength={20000}
              aria-describedby="champ-description-en-aide"
              className="input"
            />
            <p id="champ-description-en-aide" className="mt-1.5 text-sm text-muted">
              Obligatoire pour la mise en vente. Les autres textes (modèles, couleurs, photos) se
              traduisent ensuite sur la fiche.
            </p>
          </div>

          {found && found.images.length > 0 && (
            <fieldset>
              <legend className="label">Photos trouvées ({found.images.length})</legend>
              <p className="mb-3 text-xs text-muted">
                Décochez celles à ne pas garder. Elles restent hébergées chez le fournisseur ; vous
                pourrez en ajouter d’autres sur la fiche du produit.
              </p>
              <ul className="grid grid-cols-3 gap-3 sm:grid-cols-5">
                {found.images.map((url, i) => (
                  <li key={url}>
                    <label className="block cursor-pointer rounded-control border border-line p-1.5 has-[:checked]:border-prune">
                      {/* eslint-disable-next-line @next/next/no-img-element -- any supplier host */}
                      <img
                        src={url}
                        alt={`Photo ${i + 1}`}
                        loading="lazy"
                        className="aspect-square w-full rounded-sm bg-canvas object-cover"
                      />
                      <span className="mt-1.5 flex items-center gap-1.5 text-xs">
                        <input type="checkbox" name="image_urls" value={url} defaultChecked />
                        Garder
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            </fieldset>
          )}

          <div>
            <label htmlFor="champ-type" className="label">
              Type
            </label>
            <select id="champ-type" name="product_type" required className="input">
              {Object.entries(PRODUCT_TYPES).map(([value, label]) => (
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
              <select
                id="champ-brand"
                name="brand_id"
                defaultValue={found?.brand_id ?? undefined}
                className="input"
              >
                {brands.data?.items.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <Field
              label="Ou créer une marque"
              name="new_brand"
              maxLength={150}
              defaultValue={found && !found.brand_id ? found.brand : undefined}
              hint={
                found?.brand && !found.brand_id
                  ? "Marque lue sur la page : videz ce champ pour garder la marque choisie."
                  : undefined
              }
            />
            <div className="sm:col-span-2">
              <label htmlFor="champ-brand-type" className="label">
                La marque créée est
              </label>
              <select id="champ-brand-type" name="brand_type" className="input">
                <option value="THIRD_PARTY_BRAND">une marque existante</option>
                <option value="OWN_BRAND">notre marque</option>
              </select>
              <p className="mt-1.5 text-sm text-muted">
                Une marque existante ne se vend qu’avec une autorisation vérifiée, à ajouter dans
                Marques.
              </p>
            </div>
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
            <Field
              label="Prix de vente"
              name="price"
              inputMode="decimal"
              required
              defaultValue={sellable ? found.price : undefined}
              hint={
                found?.price
                  ? `Prix affiché sur la page : ${found.price} ${found.currency}. Ajoutez votre marge.`
                  : undefined
              }
            />
            <div>
              <label htmlFor="champ-currency" className="label">
                Devise
              </label>
              <select
                id="champ-currency"
                name="currency"
                defaultValue={sellable ? found.currency : "CAD"}
                className="input"
              >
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
            <Field
              label="Référence (facultatif)"
              name="sku"
              maxLength={80}
              defaultValue={found?.sku.slice(0, 80)}
            />
          </div>
          <SubmitButton>Créer le produit</SubmitButton>
        </form>
      </div>
    </>
  );
}
