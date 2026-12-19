/* eslint-disable @next/next/no-img-element */
import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Price } from "@/components/product/Price";
import { EmptyState } from "@/components/ui/empty-state";
import { SubmitButton } from "@/components/ui/submit-button";
import { removeFromCompare } from "@/features/catalog/shopper-actions";
import { COMPARE } from "@/lib/cookies";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { getProduct } from "@/services/catalog";
import type { Product } from "@/types/catalog";
import {
  AUDIENCES,
  CONCENTRATIONS,
  FAMILIES,
  INTENSITIES,
  OCCASIONS,
  SEASONS,
  type Fragrance,
} from "@/types/fragrance";

export const metadata: Metadata = { title: "Comparer des parfums" };

const UNKNOWN = "Non communiqué";
const ROWS: [string, (f: Fragrance) => string][] = [
  ["Concentration", (f) => (f.concentration ? CONCENTRATIONS[f.concentration] : "")],
  ["Famille olfactive", (f) => (f.family ? FAMILIES[f.family] : "")],
  ["Pour", (f) => (f.audience ? AUDIENCES[f.audience] : "")],
  ["Intensité", (f) => (f.intensity ? INTENSITIES[f.intensity] : "")],
  ["Notes de tête", (f) => f.top_notes.join(", ")],
  ["Notes de cœur", (f) => f.heart_notes.join(", ")],
  ["Notes de fond", (f) => f.base_notes.join(", ")],
  ["Occasions", (f) => f.occasions.map((o) => OCCASIONS[o]).join(", ")],
  ["Saisons", (f) => f.seasons.map((s) => SEASONS[s]).join(", ")],
];

export default async function ComparePage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  const slugs = ((await cookies()).get(COMPARE)?.value ?? "").split(",").filter(Boolean);
  // A perfume withdrawn since it was added simply drops out.
  const products = (
    await Promise.all(slugs.slice(0, 4).map((s) => getProduct(s, currency)))
  ).filter((p): p is Product => p !== null && p.product_type === "FRAGRANCE");

  return (
    <>
      <PageHeader title="Comparer des parfums">
        <p className="max-w-prose text-white/75">
          Jusqu’à quatre parfums côte à côte. Ajoutez-en depuis leur fiche avec « Comparer ».
        </p>
      </PageHeader>

      {products.length === 0 ? (
        <EmptyState
          title="Aucun parfum à comparer"
          detail="Ouvrez la fiche d’un parfum et choisissez « Comparer »."
        >
          <Link href="/parfums" className="btn btn-primary">
            Voir les parfums
          </Link>
        </EmptyState>
      ) : (
        <div className="card overflow-x-auto">
          <table
            className="w-full table-fixed border-collapse text-sm"
            style={{ minWidth: `${6 + 7 * products.length}rem` }}
          >
            <caption className="sr-only">Comparaison des parfums choisis</caption>
            <thead>
              <tr>
                <td className="sticky left-0 w-24 bg-surface sm:w-40" />
                {products.map((product) => (
                  <th
                    key={product.id}
                    scope="col"
                    className="break-words p-2 text-left align-top font-normal sm:p-4"
                  >
                    {product.images[0] && (
                      <img
                        src={product.images[0].url}
                        alt=""
                        className="mb-3 aspect-square w-full max-w-36 rounded-control object-cover"
                      />
                    )}
                    <Link href={`/produits/${product.slug}`} className="lien font-semibold">
                      {product.title}
                    </Link>
                    <p className="mt-1 text-muted">{product.brand.name}</p>
                    <form action={removeFromCompare} className="mt-2">
                      <input type="hidden" name="slug" value={product.slug} />
                      <SubmitButton className="btn btn-secondary btn-sm">Retirer</SubmitButton>
                    </form>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-t border-line">
                <th
                  scope="row"
                  className="sticky left-0 break-words bg-surface p-2 text-left align-top font-semibold sm:p-4"
                >
                  Formats et prix
                </th>
                {products.map((product) => (
                  <td key={product.id} className="break-words p-2 align-top sm:p-4">
                    <ul className="space-y-1">
                      {product.variants.map((variant) => (
                        <li key={variant.id} className="flex flex-wrap justify-between gap-x-3">
                          <span>{variant.name}</span>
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
              {ROWS.map(([label, read]) => (
                <tr key={label} className="border-t border-line">
                  <th
                    scope="row"
                    className="sticky left-0 break-words bg-surface p-2 text-left align-top font-semibold sm:p-4"
                  >
                    {label}
                  </th>
                  {products.map((product) => {
                    const value = product.fragrance ? read(product.fragrance) : "";
                    return (
                      <td
                        key={product.id}
                        className={`break-words p-2 align-top sm:p-4 ${value ? "" : "text-muted"}`}
                      >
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
