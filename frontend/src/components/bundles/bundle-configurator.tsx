"use client";
/* eslint-disable @next/next/no-img-element */

import { useState } from "react";

import { useT } from "#i18n";
import { OptionPicker } from "@/components/product/option-picker";
import { BagIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { addBundleToCart } from "@/features/cart/actions";
import { dimensions } from "@/lib/variant-options";
import type { PublicBundle } from "@/types/bundles";

const cents = (amount: string) => Math.round(Number(amount) * 100);

/** Contents, choices, packaging and card message. The price here is indicative: the API decides. */
export function BundleConfigurator({ bundle }: { bundle: PublicBundle }) {
  const t = useT();
  const [chosen, setChosen] = useState(() =>
    bundle.items.map(
      (item) => (item.choices.find((c) => c.in_stock) ?? item.choices[0])?.variant_id ?? 0,
    ),
  );
  const [extras, setExtras] = useState<number[]>([]);
  const [message, setMessage] = useState("");

  const selected = bundle.items.map((item, i) =>
    item.choices.find((choice) => choice.variant_id === chosen[i]),
  );
  const pickable = bundle.items.map((item) =>
    item.choices.map((c) => ({ ...c, id: c.variant_id })),
  );
  const available = bundle.items.length > 0 && selected.every((choice) => choice?.in_stock);
  const separate = selected.reduce((sum, c) => sum + cents(c?.separate_price ?? "0"), 0);
  const price =
    bundle.discount_percent === null
      ? cents(bundle.price ?? "0")
      : Math.round(
          (separate * (10000 - Math.round(Number(bundle.discount_percent) * 100))) / 10000,
        );
  const packaging = bundle.packaging.filter((p) => p.included || extras.includes(p.id));
  const total = price + packaging.reduce((sum, p) => sum + cents(p.price), 0);
  const money = (value: number) => t.money((value / 100).toFixed(2), bundle.currency);

  return (
    <form action={addBundleToCart}>
      <input type="hidden" name="bundle_id" value={bundle.id} />
      <input type="hidden" name="slug" value={bundle.slug} />

      <h2 className="titre-section">{t("Ce que contient l’ensemble")}</h2>
      <ul className="card mt-4 divide-y divide-line">
        {bundle.items.map((item, i) => {
          const current = selected[i];
          const single = item.choices.length === 1;
          return (
            <li key={i} className="flex gap-4 p-4">
              {current?.image_url && (
                <img
                  src={current.image_url}
                  alt=""
                  width={64}
                  height={80}
                  className="h-20 w-16 shrink-0 rounded-control bg-prune-pale object-cover"
                />
              )}
              <div className="min-w-0 flex-1">
                {single ? (
                  <>
                    <p className="font-semibold">
                      {item.quantity} × {item.choices[0].title}
                    </p>
                    <p className="text-sm text-muted">{t.variant(item.choices[0].name)}</p>
                    <input type="hidden" name="variant_ids" value={item.choices[0].variant_id} />
                  </>
                ) : (
                  <>
                    <p className="font-semibold">
                      {item.quantity} × {(item.label && t.text(item.label)) || t("Article {0}, au choix", i + 1)}
                    </p>
                    {current && (
                      <p className="text-sm text-muted">
                        {current.title} ({t.variant(current.name)})
                      </p>
                    )}
                    <input type="hidden" name="variant_ids" value={chosen[i]} />
                    {current && (
                      <div className="mt-3">
                        <OptionPicker
                          items={pickable[i]}
                          dims={dimensions(pickable[i])}
                          current={{ ...current, id: current.variant_id }}
                          onChange={(next) =>
                            setChosen(chosen.map((v, k) => (k === i ? next.id : v)))
                          }
                        />
                      </div>
                    )}
                  </>
                )}
                {current && !current.in_stock && <p className="badge badge-danger mt-2">{t("Épuisé")}</p>}
              </div>
            </li>
          );
        })}
      </ul>

      {bundle.packaging.length > 0 && (
        <fieldset className="mt-8">
          <legend className="titre-section">{t("Emballage et carte")}</legend>
          <div className="mt-4 space-y-3">
            {bundle.packaging.map((option) => (
              <label key={option.id} className="card flex items-start gap-3 p-4">
                <input
                  type="checkbox"
                  name="packaging_ids"
                  value={option.id}
                  checked={option.included || extras.includes(option.id)}
                  disabled={option.included}
                  onChange={(event) =>
                    setExtras(
                      event.target.checked
                        ? [...extras, option.id]
                        : extras.filter((id) => id !== option.id),
                    )
                  }
                  className="mt-1 size-5 shrink-0"
                />
                <span className="min-w-0 flex-1">
                  <span className="font-semibold">{t.text(option.label)}</span>
                  {!bundle.physical && option.covers.length > 0 && (
                    <span className="block text-sm text-muted">
                      {t("S’applique seulement à : {0}", option.covers.join(", "))}
                    </span>
                  )}
                </span>
                <span className="text-sm font-semibold tabular-nums">
                  {cents(option.price)
                    ? `+ ${t.money(option.price, bundle.currency)}`
                    : option.included
                      ? t("Compris")
                      : t("Gratuit")}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      )}

      {packaging.some((option) => option.card) && (
        <div className="entree mt-4">
          <label htmlFor="message-cadeau" className="label">
            {t("Message sur la carte (facultatif)")}
          </label>
          <textarea
            id="message-cadeau"
            name="gift_message"
            rows={3}
            maxLength={300}
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            aria-describedby="message-aide"
            className="input"
          />
          <p id="message-aide" className="mt-1.5 text-sm text-muted">
            {t("{0} caractères sur 300. Le texte est transmis au fournisseur qui prépare la carte.", message.length)}
          </p>
        </div>
      )}

      <div className="card mt-8 p-5">
        <p className="flex flex-wrap items-baseline justify-between gap-3">
          <span className="font-semibold">{t("Total")}</span>
          <span className="text-2xl font-bold tabular-nums" aria-live="polite">
            {money(total)}
          </span>
        </p>
        {separate > price && (
          <p className="mt-1 text-right text-sm text-succes">
            {t("{0} de moins que les articles achetés un par un", money(separate - price))}
          </p>
        )}
        <SubmitButton className="btn btn-primary mt-4 w-full" disabled={!available}>
          <BagIcon />
          {available ? t("Ajouter au panier") : t("Indisponible")}
        </SubmitButton>
      </div>
    </form>
  );
}
