/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { composition, country } from "@/components/product/fashion-facts";
import { Price } from "@/components/product/Price";
import { EmptyState } from "@/components/ui/empty-state";
import { SubmitButton } from "@/components/ui/submit-button";
import { removeFromCompare } from "@/features/catalog/shopper-actions";
import { COMPARE_FASHION } from "@/lib/cookies";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getProduct } from "@/services/catalog";
import type { Product } from "@/types/catalog";
import {
  FASHION_AUDIENCES,
  FASHION_SEASONS,
  FITS,
  SIZE_SYSTEMS,
  isFashion,
  type Fashion,
} from "@/types/fashion";

export const metadata: Metadata = { title: "Comparer des articles de mode" };

const UNKNOWN = "Non communiqué";
const ROWS: [string, (f: Fashion) => string][] = [
  ["Matières", (f) => composition(f).map(([part, text]) => `${part} : ${text}`).join(" · ")],
  ["Pour", (f) => (f.audience ? FASHION_AUDIENCES[f.audience] : "")],
  ["Coupe", (f) => (f.fit ? FITS[f.fit] : "")],
  ["Tailles", (f) => (f.size_system ? SIZE_SYSTEMS[f.size_system] : "")],
  ["Fabriqué en", (f) => (f.origin_country ? country(f.origin_country) : "")],
  ["Saisons", (f) => f.seasons.map((s) => FASHION_SEASONS[s]).join(", ")],
  ["Entretien", (f) => f.care],
];
const BAG_ROWS: [string, (f: Fashion) => string][] = [
  ["Fermeture", (f) => f.closure ?? ""],
  ["Compartiments", (f) => f.compartments?.toString() ?? ""],
  [
    "Bandoulière",
    (f) => (f.strap_drop_mm ? `${(f.strap_drop_mm / 10).toLocaleString("fr-CA")} cm` : ""),
  ],
];

const cell = "break-words hyphens-auto p-2 align-top sm:p-4";
const rowHead = `sticky left-0 bg-surface text-left font-semibold ${cell}`;

export default async function CompareFashionPage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const slugs = ((await cookies()).get(COMPARE_FASHION)?.value ?? "").split(",").filter(Boolean);
  // An item withdrawn since it was added simply drops out.
  const products = (
    await Promise.all(slugs.slice(0, 4).map((s) => getProduct(s, currency)))
  ).filter((p): p is Product => p !== null && isFashion(p.product_type));
  const rows = products.some((p) => p.product_type === "BAG") ? [...ROWS, ...BAG_ROWS] : ROWS;

  return (
    <>
      <PageHeader title="Comparer des articles">
        <p className="max-w-prose text-white/75">
          Jusqu’à quatre vêtements, chaussures, sacs ou accessoires côte à côte, avec ce que la
          marque ou le fournisseur indique. Ajoutez-en depuis leur fiche avec « Comparer ».
        </p>
      </PageHeader>

      {products.length === 0 ? (
        <EmptyState
          title="Aucun article à comparer"
          detail="Ouvrez la fiche d’un vêtement, d’une paire de chaussures ou d’un sac et choisissez « Comparer »."
        >
          <Link href="/mode" className="btn btn-primary">
            Voir la mode
          </Link>
        </EmptyState>
      ) : (
        <div className="card overflow-x-auto">
          <table
            className="w-full table-fixed border-collapse text-sm"
            style={{ minWidth: `${6 + 8 * products.length}rem` }}
          >
            <caption className="sr-only">Comparaison des articles choisis</caption>
            <thead>
              <tr>
                <td className="sticky left-0 w-24 bg-surface sm:w-40" />
                {products.map((product) => (
                  <th key={product.id} scope="col" className={`${cell} text-left font-normal`}>
                    {product.images[0] && (
                      <img
                        src={product.images[0].url}
                        alt=""
                        className="mb-3 aspect-[4/5] w-full max-w-36 rounded-control object-cover"
                      />
                    )}
                    <Link href={`/produits/${product.slug}`} className="lien font-semibold">
                      {product.title}
                    </Link>
                    <p className="mt-1 text-muted">{product.brand.name}</p>
                    <form action={removeFromCompare} className="mt-2">
                      <input type="hidden" name="slug" value={product.slug} />
                      <input type="hidden" name="kind" value="mode" />
                      <SubmitButton className="btn btn-secondary btn-sm">Retirer</SubmitButton>
                    </form>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-t border-line">
                <th scope="row" className={rowHead}>
                  Tailles et prix
                </th>
                {products.map((product) => (
                  <td key={product.id} className={cell}>
                    <ul className="space-y-1">
                      {product.variants.map((variant) => (
                        <li key={variant.id} className="flex flex-wrap justify-between gap-x-3">
                          <span className={variant.in_stock ? "" : "text-muted line-through"}>
                            {variant.name}
                            {!variant.in_stock && <span className="sr-only"> (épuisé)</span>}
                          </span>
                          <Price
                            price={variant.price}
                            compareAt={variant.compare_at_price}
                            currency={variant.currency}
                          />
                        </li>
                      ))}
                    </ul>
                  </td>
                ))}
              </tr>
              {rows.map(([label, read]) => (
                <tr key={label} className="border-t border-line">
                  <th scope="row" className={rowHead}>
                    {label}
                  </th>
                  {products.map((product) => {
                    const value = product.fashion ? read(product.fashion) : "";
                    return (
                      <td key={product.id} className={`${cell} ${value ? "" : "text-muted"}`}>
                        {value || UNKNOWN}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
