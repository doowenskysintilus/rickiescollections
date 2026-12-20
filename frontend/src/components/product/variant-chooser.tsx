"use client";

import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { useT } from "#i18n";
import { Strand } from "@/components/catalog/strand";
import { OptionPicker } from "@/components/product/option-picker";
import { Price } from "@/components/product/Price";
import { BagIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addToCart } from "@/features/cart/actions";
import {
  COLOR_PARAM,
  LABELS,
  colorOf,
  dimensions,
  optionsOf,
  sameColor,
} from "@/lib/variant-options";
import type { Variant } from "@/types/catalog";

const COUNTRIES: Record<string, string> = { CA: "Canada", US: "États-Unis" };

/** The product's combinations as questions, then one price, one stock state and one button. */
export function VariantChooser({ variants }: { variants: Variant[] }) {
  const t = useT();
  const linked = useSearchParams().get(COLOR_PARAM);
  // The id, not the object: a currency switch sends the same variants with new prices.
  const [chosenId, setChosenId] = useState(() => {
    const shown = variants.filter((v) => !linked || sameColor(colorOf(v), linked));
    const pool = shown.length ? shown : variants;
    return (pool.find((v) => v.in_stock) ?? pool[0])?.id;
  });
  const choose = (next: Variant) => {
    setChosenId(next.id);
    // In the address, so the gallery shows this colour's photos and the link can be shared.
    const params = new URLSearchParams(window.location.search);
    const color = colorOf(next);
    if (color) params.set(COLOR_PARAM, color);
    else params.delete(COLOR_PARAM);
    const query = params.toString();
    window.history.replaceState(null, "", query ? `?${query}` : window.location.pathname);
  };
  const current = variants.find((v) => v.id === chosenId) ?? variants[0];
  if (!current) return null;
  const dims = dimensions(variants);
  const asked = new Set(dims.map((d) => d.key));
  const options = optionsOf(current);
  const facts = LABELS.filter(([key]) => key !== "title" && !asked.has(key) && options[key]);

  return (
    <div className="card mt-4 p-5">
      {dims.length > 0 && (
        <OptionPicker items={variants} dims={dims} current={current} onChange={choose} />
      )}
      <div
        className={`flex flex-wrap items-start justify-between gap-3 ${dims.length ? "mt-5 border-t border-line pt-5" : ""}`}
      >
        <div className="min-w-0">
          <p className="font-semibold">{t.variant(current.name)}</p>
          {facts.length > 0 && (
            <dl className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm">
              {facts.map(([key, label]) => (
                <div key={key} className="flex gap-1">
                  <dt className="text-muted">{t("{0} :", t.text(label))}</dt>
                  <dd className="font-medium">{t.variant(options[key], current.options_en)}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
        <p className="text-xl" aria-live="polite">
          <Price
            price={current.price}
            compareAt={current.compare_at_price}
            currency={current.currency}
          />
        </p>
      </div>
      {current.texture && (
        <Strand
          key={current.texture}
          texture={current.texture}
          draw
          className="mt-3 h-8 w-40 text-or"
        />
      )}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className={`badge ${current.in_stock ? "badge-succes" : "badge-neutre"}`}>
          {current.in_stock ? t("En stock") : t("Épuisé")}
        </span>
        <span className="text-sm text-muted">
          {t("Livraison : {0}", current.destinations.map((d) => t.text(COUNTRIES[d] ?? d)).join(t.text(" et ")))}
        </span>
      </div>
      <form action={addToCart} className="mt-4">
        <input type="hidden" name="variant_id" value={current.id} />
        <SubmitButton disabled={!current.in_stock} className="btn btn-primary w-full">
          <BagIcon />
          {current.in_stock ? t("Ajouter au panier") : t("Cette combinaison est épuisée")}
        </SubmitButton>
      </form>
    </div>
  );
}
