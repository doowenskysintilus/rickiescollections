"use client";
/* eslint-disable @next/next/no-img-element */

import { useT } from "#i18n";
import Link from "@/components/ui/link";
import { useState } from "react";

import { OptionPicker } from "@/components/product/option-picker";
import { Price } from "@/components/product/Price";
import { BagIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addLookToCart } from "@/features/cart/actions";
import { dimensions } from "@/lib/variant-options";
import type { CollectionPage } from "@/types/collections";

const cents = (amount: string) => Math.round(Number(amount) * 100);

/** Each piece keeps its own size, colour and price; the shopper keeps the pieces they want. */
export function LookBuilder({ look }: { look: CollectionPage }) {
  const t = useT();
  const [chosen, setChosen] = useState(() =>
    look.items.map(({ product }) => (product.variants.find((v) => v.in_stock) ?? product.variants[0])?.id),
  );
  const [kept, setKept] = useState(() =>
    look.items.map(({ product }) => product.variants.some((v) => v.in_stock)),
  );

  const current = look.items.map(({ product }, i) =>
    product.variants.find((v) => v.id === chosen[i]),
  );
  const picked = current.filter((v, i) => kept[i] && v?.in_stock);
  const currencies = new Set(picked.map((v) => v!.currency));
  const total = picked.reduce((sum, v) => sum + cents(v!.price), 0);
  const count = picked.length;
  const blocked = current.some((v, i) => kept[i] && !v?.in_stock);

  return (
    <form action={addLookToCart}>
      <input type="hidden" name="slug" value={look.slug} />
      <h2 className="titre-section">{t("Les pièces du look")}</h2>
      <p className="mt-1 text-sm text-muted">
        {t("Gardez les pièces qui vous plaisent et choisissez la taille de chacune.")}
      </p>
      <ul className="card mt-4 divide-y divide-line">
        {look.items.map(({ label, product }, i) => {
          const variant = current[i];
          const dims = dimensions(product.variants);
          const image = product.images[0];
          const available = product.variants.some((v) => v.in_stock);
          return (
            <li key={product.id} className={`flex gap-4 p-4 ${kept[i] ? "" : "opacity-60"}`}>
              <input
                type="checkbox"
                id={`piece-${product.id}`}
                checked={kept[i]}
                disabled={!available}
                onChange={(e) => setKept(kept.map((k, j) => (j === i ? e.target.checked : k)))}
                className="mt-1 size-5 shrink-0"
              />
              {image && (
                <img
                  src={image.url}
                  alt=""
                  width={80}
                  height={100}
                  className="h-24 w-20 shrink-0 rounded-control bg-prune-pale object-cover sm:h-28 sm:w-24"
                />
              )}
              <div className="min-w-0 flex-1">
                {label && <p className="text-sm text-muted">{t.text(label)}</p>}
                <label htmlFor={`piece-${product.id}`} className="block font-semibold leading-snug">
                  {product.title}
                </label>
                <p className="text-sm text-muted">{product.brand.name}</p>
                {variant && kept[i] && dims.length > 0 && (
                  <div className="mt-3">
                    <OptionPicker
                      items={product.variants}
                      dims={dims}
                      current={variant}
                      onChange={(next) => setChosen(chosen.map((v, j) => (j === i ? next.id : v)))}
                    />
                  </div>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
                  {variant && (
                    <Price
                      price={variant.price}
                      compareAt={variant.compare_at_price}
                      currency={variant.currency}
                    />
                  )}
                  {!available ? (
                    <span className="badge badge-neutre">{t("Épuisé")}</span>
                  ) : (
                    variant &&
                    !variant.in_stock && (
                      <span className="badge badge-danger">{t("Cette combinaison est épuisée")}</span>
                    )
                  )}
                  <Link
                    href={`/produits/${product.slug}?currency=${look.currency}`}
                    className="lien py-1 text-sm"
                  >
                    {t("Voir la fiche")}{" "}<span className="sr-only">{product.title}</span>
                  </Link>
                </div>
                {kept[i] && variant?.in_stock && (
                  <input type="hidden" name="variant_ids" value={variant.id} />
                )}
              </div>
            </li>
          );
        })}
      </ul>

      <div className="card mt-6 p-5">
        <p className="flex flex-wrap items-baseline justify-between gap-3">
          <span className="font-semibold">
            {t("{0} pièce{1} sur {2}", count, count > 1 ? "s" : "", look.items.length)}
          </span>
          {currencies.size === 1 && (
            <span className="text-2xl font-bold tabular-nums" aria-live="polite">
              {t.money((total / 100).toFixed(2), [...currencies][0])}
            </span>
          )}
        </p>
        <p className="mt-1 text-sm text-muted">
          {t("Chaque pièce est au prix de sa fiche ; le panier recalcule le total.")}
        </p>
        <SubmitButton className="btn btn-primary mt-4 w-full" disabled={count === 0 || blocked}>
          <BagIcon />
          {blocked
            ? t("Choisissez une combinaison en stock")
            : count === 0
              ? t("Choisissez au moins une pièce")
              : count === look.items.length
                ? t("Ajouter le look au panier")
                : t("Ajouter {0} pièce{1} au panier", count, count > 1 ? "s" : "")}
        </SubmitButton>
      </div>
    </form>
  );
}
