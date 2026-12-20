/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { EnglishForm } from "@/components/admin/english-form";
import { FashionForm } from "@/components/admin/fashion-form";
import { FragranceForm } from "@/components/admin/fragrance-form";
import { MediaInput } from "@/components/admin/media-input";
import { ShippingReviews, type ShippingReview } from "@/components/admin/shipping-reviews";
import { ProductStatus, reasons } from "@/components/admin/product-status";
import { VariantGenerator } from "@/components/admin/variant-generator";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  addStock,
  addVariant,
  editProduct,
  editStock,
  editVariant,
  makeFirstMedia,
  removeMedia,
  removeVariant,
  setMediaColor,
  setPublication,
  uploadMedia,
} from "@/features/admin/product-actions";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { AdminProduct } from "@/types/admin-catalog";
import { isFashion } from "@/types/fashion";

export const metadata: Metadata = { title: "Modifier le produit" };

const PERFUME_VOLUMES = [10, 15, 30, 50, 75, 90, 100, 125, 150, 200];
const MEASURES = [
  ["weight_g", "Poids emballé (g)"],
  ["length_mm", "Longueur (mm)"],
  ["width_mm", "Largeur (mm)"],
  ["height_mm", "Hauteur (mm)"],
] as const;

type Props = { params: Promise<{ id: string }>; searchParams: SearchParams };

export default async function EditProductPage({ params, searchParams }: Props) {
  const me = await requirePermission("catalog.write");
  const productId = Number((await params).id);
  if (!Number.isInteger(productId)) notFound();
  const { m } = await readParams(searchParams);
  const canStock = me.permissions.includes("suppliers.manage");

  const [result, suppliers, shipping] = await Promise.all([
    api<AdminProduct>(`/admin/products/${productId}`),
    canStock
      ? api<{ items: { id: number; name: string; code: string; is_active: boolean }[] }>(
          "/admin/suppliers",
        )
      : null,
    canStock ? api<{ items: ShippingReview[] }>(`/admin/products/${productId}/shipping`) : null,
  ]);
  if (result.status === 404) notFound();
  if (!result.ok) return <Notice code={result.code} />;
  const product = result.data;
  const hidden = <input type="hidden" name="product_id" value={product.id} />;
  const firstImage = product.media.find((f) => f.kind === "IMAGE")?.id;
  // A photo can be tagged with a colour the variants have (or a makeup shade).
  const colors = [
    ...new Set(product.stored_variants.flatMap((v) => v.color || v.attributes.shade || [])),
  ];

  return (
    <>
      <PageHeader title={product.title}>
        <Link href="/admin/produits" className="lien inline-block py-1">
          Tous les produits
        </Link>
        <p>
          <ProductStatus status={product.status} />
          {product.status === "PENDING_REVIEW" && product.publication_violations.length > 0 && (
            <>
              {" "}
              <a href="#vente" className="lien text-sm">
                Hors de la boutique : voir ce qui manque
              </a>
            </>
          )}
        </p>
      </PageHeader>
      <Notice code={m} />

      <section aria-labelledby="medias" className="card mb-6 p-5 sm:p-6">
        <h2 id="medias" className="titre-section">
          Photos et vidéos
        </h2>
        <p className="mt-1 text-sm text-muted">
          La première photo est celle affichée dans la boutique.
        </p>
        {product.media.length > 0 && (
          <ul className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {product.media.map((file) => (
              <li key={file.id} className="space-y-2">
                {file.kind === "VIDEO" ? (
                  <video
                    src={file.url}
                    controls
                    playsInline
                    preload="metadata"
                    aria-label={file.alt_text || "Vidéo du produit"}
                    className="aspect-[4/5] w-full rounded-control bg-ebene object-contain"
                  />
                ) : (
                  <img
                    src={file.url}
                    alt={file.alt_text || product.title}
                    width={200}
                    height={250}
                    loading="lazy"
                    className="aspect-[4/5] w-full rounded-control object-cover"
                  />
                )}
                <div className="flex flex-wrap items-center gap-2">
                  {file.id === firstImage && <span className="badge badge-succes">Principale</span>}
                  {file.kind === "IMAGE" && file.id !== firstImage && (
                    <form action={makeFirstMedia}>
                      {hidden}
                      <input type="hidden" name="media_id" value={file.id} />
                      <SubmitButton className="btn btn-secondary btn-sm">En premier</SubmitButton>
                    </form>
                  )}
                  <form action={removeMedia}>
                    {hidden}
                    <input type="hidden" name="media_id" value={file.id} />
                    <ConfirmButton
                      title="Supprimer ce fichier ?"
                      detail="Il disparaît définitivement de la fiche du produit."
                    >
                      Supprimer
                    </ConfirmButton>
                  </form>
                </div>
                {file.kind === "IMAGE" && (colors.length > 0 || file.color) && (
                  <form action={setMediaColor} className="flex items-end gap-2">
                    {hidden}
                    <input type="hidden" name="media_id" value={file.id} />
                    <div className="min-w-0 flex-1">
                      <label htmlFor={`couleur-photo-${file.id}`} className="label">
                        Couleur montrée
                      </label>
                      <select
                        id={`couleur-photo-${file.id}`}
                        name="color"
                        defaultValue={file.color ?? ""}
                        className="input"
                      >
                        <option value="">Toutes</option>
                        {[...new Set([...colors, ...(file.color ? [file.color] : [])])].map((c) => (
                          <option key={c}>{c}</option>
                        ))}
                      </select>
                    </div>
                    <SubmitButton className="btn btn-secondary btn-sm">OK</SubmitButton>
                  </form>
                )}
              </li>
            ))}
          </ul>
        )}
        <form action={uploadMedia} className="mt-5 grid items-start gap-4 sm:grid-cols-2">
          {hidden}
          <div>
            <label htmlFor="champ-files" className="label">
              Ajouter des fichiers
            </label>
            <MediaInput />
            <p id="champ-files-aide" className="mt-1.5 text-sm text-muted">
              Les photos sont réduites automatiquement. Vidéos MP4 ou WebM, 50 Mo au total par
              envoi.
            </p>
          </div>
          <Field
            label="Ce que montre l’image (facultatif)"
            name="alt_text"
            maxLength={200}
            hint="Lu aux personnes qui ne voient pas l’image."
          />
          <div className="sm:col-start-2">
            <Field
              label="La même chose en anglais"
              name="alt_text_en"
              lang="en"
              maxLength={200}
              hint="À remplir si vous décrivez l’image en français."
            />
          </div>
          <div className="sm:col-span-2">
            <SubmitButton>Envoyer</SubmitButton>
          </div>
        </form>
      </section>

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <section aria-labelledby="fiche" className="card p-5 sm:p-6">
          <h2 id="fiche" className="titre-section">
            Informations
          </h2>
          <form action={editProduct} className="mt-4 space-y-4">
            {hidden}
            <Field
              label="Nom de l’article"
              name="title"
              required
              maxLength={200}
              defaultValue={product.title}
            />
            <div>
              <label htmlFor="champ-description" className="label">
                Description
              </label>
              <textarea
                id="champ-description"
                name="description"
                rows={8}
                maxLength={20000}
                defaultValue={product.description}
                className="input"
              />
            </div>
            <Field
              label="Nom en anglais"
              name="title_en"
              lang="en"
              required
              maxLength={200}
              defaultValue={product.title_en ?? ""}
            />
            <div>
              <label htmlFor="champ-description-en" className="label">
                Description en anglais
              </label>
              <textarea
                id="champ-description-en"
                name="description_en"
                lang="en"
                aria-describedby="champ-description-en-aide"
                rows={6}
                maxLength={20000}
                defaultValue={product.description_en ?? ""}
                className="input"
              />
              <p id="champ-description-en-aide" className="mt-1.5 text-sm text-muted">
                Obligatoire pour la mise en vente, dès qu’il y a une description en français.
              </p>
            </div>
            <SubmitButton>Enregistrer</SubmitButton>
          </form>
        </section>

        <section aria-labelledby="modeles" className="card p-5 sm:p-6">
          <h2 id="modeles" className="titre-section">
            Prix et stock
          </h2>
          <datalist id="volumes">
            {PERFUME_VOLUMES.map((volume) => (
              <option key={volume} value={volume} />
            ))}
          </datalist>
          {product.stored_variants.map((variant) => (
            <div key={variant.id} className="mt-4 border-t border-line pt-4">
              <form action={editVariant} className="grid gap-3 sm:grid-cols-2">
                {hidden}
                <input type="hidden" name="variant_id" value={variant.id} />
                <Field
                  label="Modèle"
                  id={`nom-${variant.id}`}
                  name="name"
                  required
                  defaultValue={variant.name}
                />
                <Field
                  label={`Prix (${variant.currency})`}
                  id={`prix-${variant.id}`}
                  name="price"
                  inputMode="decimal"
                  required
                  defaultValue={variant.price}
                />
                <Field
                  label={`Prix en ${variant.currency === "CAD" ? "USD" : "CAD"} (facultatif)`}
                  id={`autre-prix-${variant.id}`}
                  name="other_price"
                  inputMode="decimal"
                  autoComplete="off"
                  defaultValue={variant.other_price ?? ""}
                  hint="Vide : converti au taux du jour. Une promo s’y applique aussi."
                />
                <Field
                  label="Couleur"
                  id={`couleur-${variant.id}`}
                  name="color"
                  maxLength={60}
                  defaultValue={variant.color ?? ""}
                />
                <Field
                  label="Longueur (pouces)"
                  id={`longueur-${variant.id}`}
                  name="length_inches"
                  type="number"
                  min={1}
                  max={60}
                  defaultValue={variant.length_inches ?? ""}
                />
                <Field
                  label="Taille"
                  id={`taille-${variant.id}`}
                  name="size"
                  maxLength={100}
                  defaultValue={variant.attributes.size ?? ""}
                />
                {product.product_type === "FOOTWEAR" && (
                  <Field
                    label="Largeur"
                    id={`largeur-${variant.id}`}
                    name="width"
                    maxLength={100}
                    defaultValue={variant.attributes.width ?? ""}
                    hint="Telle que la marque l’écrit : étroite, normale, large, E, 2E…"
                  />
                )}
                <details
                  className="sm:col-span-2"
                  open={product.product_type === "FRAGRANCE" && !variant.volume_ml}
                >
                  <summary className="lien cursor-pointer py-1 text-sm font-semibold">
                    Volume, code-barres et colis
                  </summary>
                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <Field
                      label="Volume (ml)"
                      id={`volume-${variant.id}`}
                      name="volume_ml"
                      inputMode="decimal"
                      list={product.product_type === "FRAGRANCE" ? "volumes" : undefined}
                      defaultValue={variant.volume_ml ?? ""}
                    />
                    <Field
                      label="Code-barres"
                      id={`gtin-${variant.id}`}
                      name="gtin"
                      inputMode="numeric"
                      maxLength={20}
                      autoComplete="off"
                      defaultValue={variant.gtin ?? ""}
                    />
                    {MEASURES.map(([name, label]) => (
                      <Field
                        key={name}
                        label={label}
                        id={`${name}-${variant.id}`}
                        name={name}
                        type="number"
                        min={1}
                        defaultValue={variant[name] ?? ""}
                      />
                    ))}
                  </div>
                  <p className="mt-2 text-sm text-muted">
                    Laissez vide ce que le fournisseur n’indique pas.
                  </p>
                </details>
                <div>
                  <SubmitButton className="btn btn-secondary btn-sm">
                    Enregistrer le modèle
                  </SubmitButton>
                </div>
              </form>
              {product.stored_variants.length > 1 && (
                <form action={removeVariant} className="mt-3">
                  {hidden}
                  <input type="hidden" name="variant_id" value={variant.id} />
                  <ConfirmButton
                    title="Retirer ce modèle ?"
                    detail={`« ${variant.name} » ne sera plus proposé aux clients.`}
                  >
                    Retirer ce modèle
                  </ConfirmButton>
                </form>
              )}
              {variant.offers.length > 0 ? (
                variant.offers.map((offer) =>
                  offer.editable && canStock ? (
                    <form
                      key={offer.id}
                      action={editStock}
                      className="mt-3 flex flex-wrap items-end gap-3"
                    >
                      {hidden}
                      <input type="hidden" name="offer_id" value={offer.id} />
                      <div className="w-40">
                        <Field
                          key={offer.stock}
                          label="Quantité en stock"
                          id={`qte-${offer.id}`}
                          name="stock"
                          type="number"
                          min={0}
                          required
                          defaultValue={offer.stock}
                        />
                      </div>
                      <SubmitButton className="btn btn-secondary btn-sm">
                        Mettre à jour
                      </SubmitButton>
                      <p className="w-full text-sm text-muted">Expédié par {offer.supplier}</p>
                    </form>
                  ) : (
                    <p key={offer.id} className="mt-3 text-sm text-muted">
                      En stock : {offer.stock}, expédié par {offer.supplier}
                    </p>
                  ),
                )
              ) : canStock ? (
                <form action={addStock} className="mt-4 grid gap-3 sm:grid-cols-2">
                  {hidden}
                  <input type="hidden" name="variant_id" value={variant.id} />
                  <input type="hidden" name="sku" value={variant.sku} />
                  <input type="hidden" name="currency" value={variant.currency} />
                  <div className="sm:col-span-2">
                    <label htmlFor={`source-${variant.id}`} className="label">
                      Qui expédie ?
                    </label>
                    <select id={`source-${variant.id}`} name="supplier_id" className="input">
                      <option value="">Moi (mon stock)</option>
                      {suppliers?.data?.items
                        .filter((s) => s.is_active && s.code !== "mon-stock")
                        .map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name}
                          </option>
                        ))}
                    </select>
                  </div>
                  <Field
                    label="Quantité en stock"
                    id={`stock-${variant.id}`}
                    name="stock"
                    type="number"
                    min={0}
                    required
                  />
                  <Field
                    label={`Coût d’achat (${variant.currency})`}
                    id={`cout-${variant.id}`}
                    name="cost"
                    inputMode="decimal"
                    required
                  />
                  <Field
                    label="Frais d’envoi"
                    id={`envoi-${variant.id}`}
                    name="shipping_cost"
                    inputMode="decimal"
                    defaultValue="0"
                  />
                  <fieldset>
                    <legend className="label">Livraison</legend>
                    {[
                      ["CA", "Canada"],
                      ["US", "États-Unis"],
                    ].map(([code, label]) => (
                      <label key={code} className="mr-5 inline-flex items-center gap-2 py-2">
                        <input type="checkbox" name="countries" value={code} defaultChecked />
                        {label}
                      </label>
                    ))}
                  </fieldset>
                  <div className="sm:col-span-2">
                    <SubmitButton className="btn btn-secondary btn-sm">
                      Enregistrer le stock
                    </SubmitButton>
                  </div>
                </form>
              ) : (
                <p className="mt-3 text-sm text-muted">
                  Le stock doit être saisi par une personne qui gère les fournisseurs.
                </p>
              )}
            </div>
          ))}
          <details className="mt-5 border-t border-line pt-4">
            <summary className="lien cursor-pointer py-1 font-semibold">
              Créer toutes les combinaisons (tailles, couleurs, longueurs, teintes, finis)
            </summary>
            <VariantGenerator
              productId={product.id}
              currency={product.stored_variants[0]?.currency ?? "CAD"}
              existing={product.stored_variants}
            />
          </details>
          <details className="mt-5 border-t border-line pt-4">
            <summary className="lien cursor-pointer py-1 font-semibold">Ajouter un modèle</summary>
            <form action={addVariant} className="mt-3 grid gap-3 sm:grid-cols-2">
              {hidden}
              <Field
                label="Taille, couleur…"
                id="nouveau-nom"
                name="name"
                required
                maxLength={150}
              />
              <Field label="Prix" id="nouveau-prix" name="price" inputMode="decimal" required />
              <div>
                <label htmlFor="nouveau-devise" className="label">
                  Devise
                </label>
                <select
                  id="nouveau-devise"
                  name="currency"
                  className="input"
                  defaultValue={product.stored_variants[0]?.currency}
                >
                  <option>CAD</option>
                  <option>USD</option>
                </select>
              </div>
              <Field label="Référence (facultatif)" id="nouveau-ref" name="sku" maxLength={80} />
              <p className="text-sm text-muted sm:col-span-2">
                Un article en vente est retiré de la boutique tant que le stock du nouveau modèle
                n’est pas saisi. Remettez-le ensuite en vente.
              </p>
              <div className="sm:col-span-2">
                <SubmitButton className="btn btn-secondary btn-sm">Ajouter</SubmitButton>
              </div>
            </form>
          </details>
        </section>
      </div>

      {isFashion(product.product_type) && (
        <FashionForm
          productId={product.id}
          fashion={product.fashion}
          bag={product.product_type === "BAG"}
        />
      )}
      {product.product_type === "FRAGRANCE" && (
        <FragranceForm productId={product.id} fragrance={product.fragrance} />
      )}
      <EnglishForm product={product} />
      {product.product_type === "FRAGRANCE" && shipping?.ok && (
        <ShippingReviews productId={product.id} items={shipping.data.items} />
      )}

      {me.permissions.includes("catalog.publish") && (
        <section aria-labelledby="vente" className="card mt-6 p-5 sm:p-6">
          <h2 id="vente" className="titre-section">
            Mise en vente
          </h2>
          {product.publication_violations.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">
              {reasons(product.publication_violations).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap gap-3">
            {product.status === "PUBLISHED" ? (
              <>
                <Link href={`/produits/${product.slug}`} className="btn btn-secondary">
                  Voir dans la boutique
                </Link>
                <form action={setPublication}>
                  {hidden}
                  <input type="hidden" name="action" value="archive" />
                  <ConfirmButton
                    className="btn btn-danger"
                    title="Retirer de la vente ?"
                    detail="Le produit ne sera plus visible dans la boutique."
                  >
                    Retirer de la vente
                  </ConfirmButton>
                </form>
              </>
            ) : (
              <form action={setPublication}>
                {hidden}
                <input type="hidden" name="action" value="publish" />
                <SubmitButton disabled={product.publication_violations.length > 0}>
                  Mettre en vente
                </SubmitButton>
              </form>
            )}
          </div>
        </section>
      )}
    </>
  );
}
