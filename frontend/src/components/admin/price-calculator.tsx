"use client";

import { startTransition, useActionState } from "react";

import { Notice } from "@/components/ui/form";
import { quotePrice } from "@/features/admin/price-actions";
import { formatMoney } from "@/lib/format";

const COSTS = [
  ["supplier_cost", "Prix fournisseur", true],
  ["supplier_shipping", "Port du fournisseur", true],
  ["personalization", "Personnalisation", false],
  ["packaging", "Emballage", false],
  ["import_fees", "Frais d’importation", false],
  ["advertising", "Publicité par vente", false],
  ["operating_costs", "Frais d’exploitation", false],
] as const;

/** Full cost of one article: every figure comes from the API, nothing is computed here. */
export function PriceCalculator({ categories }: { categories: { id: number; name: string }[] }) {
  const [quote, action, pending] = useActionState(quotePrice, null);
  const a = quote?.analysis;
  const money = (value?: string) => (value ? formatMoney(value, quote?.currency ?? "CAD") : "—");

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      {/* Submitted by hand: an action prop would empty the form after each calculation. */}
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          startTransition(() => action(form));
        }}
        className="grid grid-cols-2 gap-3 sm:grid-cols-3"
      >
        {COSTS.map(([name, label, supplier]) => (
          <div key={name}>
            <label htmlFor={`calc-${name}`} className="label">
              {label}
              <span className="block text-xs font-normal text-muted">
                {supplier ? "devise du fournisseur" : "devise de vente"}
              </span>
            </label>
            <input
              id={`calc-${name}`}
              name={name}
              inputMode="decimal"
              autoComplete="off"
              required={name === "supplier_cost"}
              placeholder="0,00"
              className="input"
            />
          </div>
        ))}
        <div>
          <label htmlFor="calc-douane" className="label">
            Douane (%)
            <span className="block text-xs font-normal text-muted">si elle s’applique</span>
          </label>
          <input id="calc-douane" name="duty" inputMode="decimal" placeholder="0" className="input" />
        </div>
        <div>
          <label htmlFor="calc-tax" className="label">
            Taxes de vente (%)
            <span className="block text-xs font-normal text-muted">pour les frais de paiement</span>
          </label>
          <input id="calc-tax" name="tax" inputMode="decimal" placeholder="0" className="input" />
        </div>
        <div>
          <label htmlFor="calc-fournisseur" className="label">
            Devise du fournisseur
          </label>
          <select id="calc-fournisseur" name="supplier_currency" className="input">
            <option>USD</option>
            <option>CAD</option>
            <option>EUR</option>
          </select>
        </div>
        <div>
          <label htmlFor="calc-vente" className="label">
            Devise de vente
          </label>
          <select id="calc-vente" name="selling_currency" className="input">
            <option>CAD</option>
            <option>USD</option>
          </select>
        </div>
        <div>
          <label htmlFor="calc-categorie" className="label">
            Catégorie
          </label>
          <select id="calc-categorie" name="category_id" className="input" defaultValue="">
            <option value="">Aucune (30 %)</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="calc-marge" className="label">
            Marge visée (%)
          </label>
          <input
            id="calc-marge"
            name="target"
            inputMode="decimal"
            placeholder="selon la catégorie"
            className="input"
          />
        </div>
        <div>
          <label htmlFor="calc-prix" className="label">
            Prix à tester
          </label>
          <input
            id="calc-prix"
            name="list_price"
            inputMode="decimal"
            placeholder="prix conseillé"
            className="input"
          />
        </div>
        <label className="col-span-2 flex items-start gap-3 text-sm sm:col-span-3">
          <input type="checkbox" name="with_commission" className="mt-1 shrink-0" />
          Vente par le lien d’un vendeur (sa commission est comptée)
        </label>
        <div className="col-span-2 sm:col-span-3">
          <button type="submit" className="btn btn-primary" disabled={pending} aria-busy={pending}>
            {pending && (
              <span
                aria-hidden="true"
                className="size-4 shrink-0 animate-spin rounded-full border-2 border-current border-r-transparent"
              />
            )}
            Calculer
          </button>
        </div>
      </form>

      <div aria-live="polite">
        {quote && quote.code !== "ok" ? (
          <Notice code={quote.code} />
        ) : (
          <div className="rounded-control bg-canvas p-4 sm:p-5">
            <dl className="grid grid-cols-2 gap-3">
              <div>
                <dt className="text-sm text-muted">Prix minimum rentable</dt>
                <dd className="font-display text-xl font-bold tabular-nums">
                  {money(quote?.break_even_price)}
                </dd>
              </div>
              <div>
                <dt className="text-sm text-muted">
                  Prix conseillé
                  {quote?.target_margin_percent && ` (${quote.target_margin_percent} %)`}
                </dt>
                <dd className="font-display text-xl font-bold tabular-nums text-prune">
                  {money(quote?.minimum_selling_price)}
                </dd>
              </div>
            </dl>
            <p className="mt-4 text-sm font-semibold">Au prix de {money(quote?.analyzed_price)}</p>
            <dl className="mt-2 divide-y divide-line text-sm">
              {(
                [
                  ["Coût total", a?.total_cost],
                  ["dont douane et importation", quote?.customs],
                  ["dont publicité", quote?.advertising],
                  [
                    "Marge brute",
                    a?.gross_profit,
                    a ? `${Number(a.gross_margin_percent).toLocaleString("fr-CA")} %` : undefined,
                  ],
                  ["Frais de paiement", a?.payment_fee],
                  ["Commission vendeur", a?.commission],
                  ["Marge après frais variables", a?.net_contribution],
                  ["Bénéfice estimé", a?.estimated_profit],
                ] as const
              ).map(([label, value, extra]) => (
                <div key={label} className="flex justify-between gap-3 py-2">
                  <dt>{label}</dt>
                  <dd
                    className={`text-right font-semibold tabular-nums ${Number(value) < 0 ? "text-danger" : ""}`}
                  >
                    {money(value)}
                    {extra && a && (
                      <span className="block text-xs font-normal text-muted">{extra}</span>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 text-xs text-muted">
              La marge brute ne retire que le fournisseur et son port : ce n’est pas un bénéfice. Le
              bénéfice estimé retire aussi les frais, l’emballage, la publicité et l’exploitation, avant
              impôts. La douane et l’importation comptent dans le coût des marchandises.
              {quote?.fx_rate && quote.fx_rate !== "1" && ` Taux appliqué : ${quote.fx_rate}.`}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
