/* eslint-disable @next/next/no-img-element */
import { cookies } from "next/headers";
import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { composition, country } from "@/components/product/fashion-facts";
import { Price } from "@/components/product/Price";
import { EmptyState } from "@/components/ui/empty-state";
import { SubmitButton } from "@/components/ui/submit-button";
import { removeFromCompare } from "@/features/catalog/shopper-actions";
import { COMPARE_FASHION } from "@/lib/cookies";
import type { Key, Translate } from "@/lib/i18n/core";
import { getT, titled } from "@/lib/i18n/server";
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

export const generateMetadata = titled("Comparer des articles de mode");

const ROWS: [Key, (f: Fashion, t: Translate) => string][] = [
  ["Matières", (f, t) => composition(f, t).map(([part, text]) => `${t("{0} :", part)} ${text}`).join(" · ")],
  ["Pour", (f, t) => t.text(f.audience ? FASHION_AUDIENCES[f.audience] : "")],
  ["Coupe", (f, t) => t.text(f.fit ? FITS[f.fit] : "")],
  ["Tailles", (f, t) => t.text(f.size_system ? SIZE_SYSTEMS[f.size_system] : "")],
  ["Fabriqué en", (f, t) => (f.origin_country ? country(f.origin_country, t) : "")],
  ["Saisons", (f, t) => f.seasons.map((s) => t.text(FASHION_SEASONS[s])).join(", ")],
  ["Entretien", (f) => f.care],
];
const BAG_ROWS: [Key, (f: Fashion, t: Translate) => string][] = [
  ["Fermeture", (f) => f.closure ?? ""],
  ["Compartiments", (f) => f.compartments?.toString() ?? ""],
  [
    "Bandoulière",
    (f, t) => (f.strap_drop_mm ? `${(f.strap_drop_mm / 10).toLocaleString(t.tag)} cm` : ""),
  ],
];

const cell = "break-words hyphens-auto p-2 align-top sm:p-4";
const rowHead = `sticky left-0 bg-surface text-left font-semibold ${cell}`;

export default async function CompareFashionPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const slugs = ((await cookies()).get(COMPARE_FASHION)?.value ?? "").split(",").filter(Boolean);
  // An item withdrawn since it was added simply drops out.
  const products = (
    await Promise.all(slugs.slice(0, 4).map((s) => getProduct(s, currency)))
  ).filter((p): p is Product => p !== null && isFashion(p.product_type));
  const rows = products.some((p) => p.product_type === "BAG") ? [...ROWS, ...BAG_ROWS] : ROWS;

  return (
    <>
      <PageHeader title={t("Comparer des articles")}>
        <p className="max-w-prose text-white/75">
          {t("Jusqu’à quatre vêtements, chaussures, sacs ou accessoires côte à côte, avec ce que la marque ou le fournisseur indique. Ajoutez-en depuis leur fiche avec « Comparer ».")}
        </p>
      </PageHeader>

      {products.length === 0 ? (
        <EmptyState
          title={t("Aucun article à comparer")}
          detail={t("Ouvrez la fiche d’un vêtement, d’une paire de chaussures ou d’un sac et choisissez « Comparer ».")}
        >
          <Link href="/mode" className="btn btn-primary">
            {t("Voir la mode")}
          </Link>
        </EmptyState>
      ) : (
        <div className="card overflow-x-auto">
          <table
            className="w-full table-fixed border-collapse text-sm"
            style={{ minWidth: `${6 + 8 * products.length}rem` }}
          >
            <caption className="sr-only">{t("Comparaison des articles choisis")}</caption>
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
                      <SubmitButton className="btn btn-secondary btn-sm">{t("Retirer")}</SubmitButton>
                    </form>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="border-t border-line">
                <th scope="row" className={rowHead}>
                  {t("Tailles et prix")}
                </th>
                {products.map((product) => (
                  <td key={product.id} className={cell}>
                    <ul className="space-y-1">
                      {product.variants.map((variant) => (
                        <li key={variant.id} className="flex flex-wrap justify-between gap-x-3">
                          <span className={variant.in_stock ? "" : "text-muted line-through"}>
                            {t.variant(variant.name)}
                            {!variant.in_stock && <span className="sr-only">{" "}{t("(épuisé)")}</span>}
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
                    {t(label)}
                  </th>
                  {products.map((product) => {
                    const value = product.fashion ? read(product.fashion, t) : "";
                    return (
                      <td key={product.id} className={`${cell} ${value ? "" : "text-muted"}`}>
                        {value || t("Non communiqué")}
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
