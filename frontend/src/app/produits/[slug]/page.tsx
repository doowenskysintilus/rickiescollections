import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { Strand } from "@/components/catalog/strand";
import { Gallery } from "@/components/product/gallery";
import { Price } from "@/components/product/Price";
import { BagIcon, ChevronIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addToCart } from "@/features/cart/actions";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getProduct } from "@/services/catalog";

type Props = { params: Promise<{ slug: string }>; searchParams: SearchParams };

const loadProduct = cache(getProduct);

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const product = await loadProduct((await params).slug, currency);
  return { title: product?.title ?? "Produit introuvable" };
}

const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };

export default async function ProductDetailPage({ params, searchParams }: Props) {
  const { slug } = await params;
  const currency = toCurrency((await readParams(searchParams)).currency);
  const product = await loadProduct(slug, currency);
  if (!product) notFound();

  return (
    <>
      <PageHeader title={product.title}>
      <nav aria-label="Fil d’Ariane" >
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
          <Link
            href={`/produits?brand=${product.brand.slug}`}
            className="lien inline-block py-1"
          >
            {product.brand.name}
          </Link>
          <p className="mt-2 max-w-prose whitespace-pre-line leading-relaxed text-muted">{product.description}</p>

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
                      {[variant.color, variant.texture && `Texture ${variant.texture}`]
                        .filter(Boolean)
                        .join(", ")}
                    </p>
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
                  <Strand texture={variant.texture} draw delay={400} className="mt-3 h-8 w-40 text-or" />
                )}
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <span className={`badge ${variant.in_stock ? "badge-succes" : "badge-neutre"}`}>
                    {variant.in_stock ? "En stock" : "Épuisé"}
                  </span>
                  <span className="text-sm text-muted">
                    Livraison :{" "}
                    {variant.destinations.map((d) => COUNTRIES[d] ?? d).join(" et ")}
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
        </div>
      </div>
    </>
  );
}
