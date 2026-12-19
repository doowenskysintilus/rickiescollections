import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Strand } from "@/components/catalog/strand";
import { FragranceFacts } from "@/components/product/fragrance-facts";
import { Gallery } from "@/components/product/gallery";
import { Price } from "@/components/product/Price";
import { ReviewSection, type Reviews } from "@/components/product/reviews";
import { BagIcon, ChevronIcon, HeartIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addToCart } from "@/features/cart/actions";
import { addToCompare, toggleFavorite } from "@/features/catalog/shopper-actions";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { getProduct, getSimilar } from "@/services/catalog";
import { getMe } from "@/services/session";
import type { Product } from "@/types/catalog";

type Props = { params: Promise<{ slug: string }>; searchParams: SearchParams };

const loadProduct = cache(getProduct);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const product = await loadProduct((await params).slug, currency);
  return { title: product?.title ?? "Produit introuvable" };
}

const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };
const ATTRIBUTES = {
  shade: "Teinte",
  finish: "Fini",
  size: "Format",
  formulation: "Formule",
  skin_tone: "Carnation",
} as const;
const MARKETS: Record<string, string> = {
  CA: "Canada",
  US: "États-Unis",
  EU: "Union européenne",
};

export default async function ProductDetailPage({ params, searchParams }: Props) {
  const { slug } = await params;
  const { currency: code, m } = await readParams(searchParams);
  const currency = toCurrency(code);
  const [product, me, similar, reviews] = await Promise.all([
    loadProduct(slug, currency),
    getMe(),
    getSimilar(slug, currency),
    api<Reviews>(`/products/${encodeURIComponent(slug)}/reviews`),
  ]);
  if (!product) notFound();
  const favorites = me ? await api<{ items: Product[] }>("/account/favorites") : null;
  const isFavorite = favorites?.ok && favorites.data.items.some((p) => p.id === product.id);
  const perfume = product.product_type === "FRAGRANCE";

  return (
    <>
      <PageHeader title={product.title}>
        <nav aria-label="Fil d’Ariane">
          <ol className="flex flex-wrap items-center gap-1 text-sm text-muted">
            <li>
              <Link href="/produits" className="lien">
                Boutique
              </Link>
            </li>
            <ChevronIcon className="size-4" />
            <li>
              <Link href={`/produits?category=${product.category.slug}`} className="lien">
                {product.category.name}
              </Link>
            </li>
            <ChevronIcon className="size-4" />
            <li aria-current="page" className="min-w-0 truncate">
              {product.title}
            </li>
          </ol>
        </nav>
      </PageHeader>

      <div className="grid items-start gap-8 md:grid-cols-2 lg:gap-12">
        <Gallery title={product.title} images={product.images} videos={product.videos} />

        <div className="cascade min-w-0">
          <Link href={`/produits?brand=${product.brand.slug}`} className="lien inline-block py-1">
            {product.brand.name}
          </Link>
          <div className="mt-3 flex flex-wrap gap-2">
            <form action={toggleFavorite}>
              <input type="hidden" name="product_id" value={product.id} />
              <input type="hidden" name="on" value={isFavorite ? "1" : "0"} />
              <input type="hidden" name="back" value={`/produits/${product.slug}`} />
              <SubmitButton className="btn btn-secondary btn-sm" aria-pressed={Boolean(isFavorite)}>
                <HeartIcon filled={Boolean(isFavorite)} className="size-4 text-prune" />
                {isFavorite ? "Dans mes favoris" : "Ajouter aux favoris"}
              </SubmitButton>
            </form>
            {perfume && (
              <form action={addToCompare}>
                <input type="hidden" name="slug" value={product.slug} />
                <SubmitButton className="btn btn-secondary btn-sm">Comparer</SubmitButton>
              </form>
            )}
          </div>
          <p className="mt-2 max-w-prose whitespace-pre-line leading-relaxed text-muted">
            {product.description}
          </p>

          {product.fragrance && <FragranceFacts fragrance={product.fragrance} />}

          <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
            <h2 className="titre-section">Options</h2>
            <div
              role="group"
              aria-label="Devise"
              className="flex rounded-control bg-surface p-1 shadow-card"
            >
              {["CAD", "USD"].map((code) => (
                <Link
                  key={code}
                  href={`?currency=${code}`}
                  replace
                  scroll={false}
                  aria-current={code === currency ? "true" : undefined}
                  className="rounded-lg px-4 py-2 text-sm font-semibold text-muted transition-colors aria-[current=true]:bg-ebene aria-[current=true]:text-white"
                >
                  {code}
                </Link>
              ))}
            </div>
          </div>

          <ul className="mt-4 space-y-3">
            {product.variants.map((variant) => (
              <li key={variant.id} className="card p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{variant.name}</p>
                    <p className="mt-1 text-sm text-muted">
                      {[
                        variant.color,
                        variant.texture && `Texture ${variant.texture}`,
                        variant.volume_ml && `${variant.volume_ml.replace(".", ",")} ml`,
                      ]
                        .filter(Boolean)
                        .join(", ")}
                    </p>
                    {Object.keys(variant.attributes ?? {}).length > 0 && (
                      <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                        {(Object.keys(ATTRIBUTES) as (keyof typeof ATTRIBUTES)[]).map(
                          (key) =>
                            variant.attributes[key] && (
                              <div key={key} className="flex gap-1">
                                <dt className="text-muted">{ATTRIBUTES[key]} :</dt>
                                <dd className="font-medium">{variant.attributes[key]}</dd>
                              </div>
                            ),
                        )}
                      </dl>
                    )}
                  </div>
                  <p className="text-xl">
                    <Price
                      price={variant.price}
                      compareAt={variant.compare_at_price}
                      currency={variant.currency}
                    />
                  </p>
                </div>
                {variant.texture && (
                  <Strand
                    texture={variant.texture}
                    draw
                    delay={400}
                    className="mt-3 h-8 w-40 text-or"
                  />
                )}
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <span className={`badge ${variant.in_stock ? "badge-succes" : "badge-neutre"}`}>
                    {variant.in_stock ? "En stock" : "Épuisé"}
                  </span>
                  <span className="text-sm text-muted">
                    Livraison : {variant.destinations.map((d) => COUNTRIES[d] ?? d).join(" et ")}
                  </span>
                </div>
                <form action={addToCart} className="mt-4">
                  <input type="hidden" name="variant_id" value={variant.id} />
                  <SubmitButton disabled={!variant.in_stock} className="btn btn-primary w-full">
                    <BagIcon />
                    Ajouter au panier
                  </SubmitButton>
                </form>
              </li>
            ))}
          </ul>

          {product.cosmetic && (
            <section aria-labelledby="composition" className="mt-8">
              <h2 id="composition" className="titre-section">
                Composition et informations
              </h2>
              <dl className="mt-3 space-y-3 text-sm">
                <div>
                  <dt className="font-semibold">Ingrédients (INCI)</dt>
                  <dd className="mt-1 break-words leading-relaxed text-muted">
                    {product.cosmetic.ingredients || "Liste non communiquée."}
                  </dd>
                </div>
                {product.cosmetic.country_of_manufacture && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">Fabriqué en :</dt>
                    <dd>{product.cosmetic.country_of_manufacture}</dd>
                  </div>
                )}
                {product.cosmetic.period_after_opening_months && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">Après ouverture :</dt>
                    <dd>à utiliser sous {product.cosmetic.period_after_opening_months} mois</dd>
                  </div>
                )}
                {product.cosmetic.approved_markets.length > 0 && (
                  <div className="flex gap-2">
                    <dt className="font-semibold">Conformité vérifiée pour :</dt>
                    <dd>
                      {product.cosmetic.approved_markets.map((m) => MARKETS[m] ?? m).join(", ")}
                    </dd>
                  </div>
                )}
              </dl>
              <p className="mt-3 text-sm text-muted">
                En cas d’allergie connue, lisez la liste des ingrédients avant l’achat. Un produit
                ouvert ou dont l’opercule est retiré n’est pas remis en vente : son retour est
                examiné au cas par cas.
              </p>
            </section>
          )}
        </div>
      </div>

      {reviews.ok && (
        <ReviewSection
          slug={product.slug}
          reviews={reviews.data}
          signedIn={Boolean(me)}
          message={m}
        />
      )}

      {similar.length > 0 && (
        <section aria-labelledby="similaires" className="mt-12">
          <h2 id="similaires" className="titre-section">
            {perfume ? "Parfums proches" : "Vous aimerez aussi"}
          </h2>
          {perfume && (
            <p className="mt-1 text-sm text-muted">
              Choisis d’après les notes, la famille et le public indiqués par les marques.
            </p>
          )}
          <div className="mt-4 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {similar.map((other) => (
              <ProductCard key={other.id} product={other} currency={currency} />
            ))}
          </div>
        </section>
      )}
    </>
  );
}
