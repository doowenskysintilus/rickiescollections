"use client";

import { useMemo, useState, type ReactNode } from "react";

import { formatMoney } from "@/lib/format";
import type { Article } from "@/types/shop";

/** Payment fees, seller's commission and minimum margin, the same for every article. */
export interface Rates {
  feeRate: number;
  feeFixed: number;
  commission: number; // a fraction: 0.10 for 10 %
  minMargin: number; // the share of the sale price the shop must keep
}

interface Outcome {
  sale: number;
  fees: number;
  commission: number;
  margin: number;
  fullMargin: number;
}

const cents = (value: number) => Math.round(value * 100) / 100;
const money = (value: number, currency: string) => formatMoney(value.toFixed(2), currency);
const percentLabel = (value: number) => `${value.toLocaleString("fr-CA")} %`;

/** What one unit leaves the shop at this discount; null when the supplier cost is unknown.
 * The API rounds the same way and stays the authority: it refuses any discount under the minimum margin. */
function outcome(article: Article, percent: number, rates: Rates): Outcome | null {
  if (article.cost === null) return null;
  const cost = Number(article.cost);
  const keep = (price: number) =>
    price - cost - (price * rates.feeRate + rates.feeFixed) - price * rates.commission;
  const price = Number(article.price);
  const sale = cents((price * (100 - percent)) / 100);
  return {
    sale,
    fees: cents(sale * rates.feeRate + rates.feeFixed),
    commission: cents(sale * rates.commission),
    margin: cents(keep(sale)),
    fullMargin: cents(keep(price)),
  };
}

/** The margin as a percentage of the sale price, cut (not rounded up) to one decimal. */
const share = (result: Outcome) =>
  result.sale > 0 ? Math.floor((result.margin / result.sale) * 1000) / 10 : -100;

/** The typed percentage, or null while it is empty or not a number in range. */
function parse(value: string): number | null {
  const number = Number(value.replace(",", "."));
  return value.trim() && Number.isFinite(number) && number > 0 && number < 100 ? number : null;
}

function PercentInput({
  value,
  max,
  onChange,
  describedBy,
}: {
  value: string;
  max: number | null;
  onChange: (value: string) => void;
  describedBy: string;
}) {
  const typed = parse(value);
  const over = typed !== null && max !== null && typed > max;
  return (
    <input
      name="percent"
      type="number"
      inputMode="decimal"
      step="0.01"
      min="0.01"
      max={max ?? 99.99}
      autoComplete="off"
      required
      placeholder="20"
      value={value}
      aria-invalid={over || undefined}
      aria-describedby={describedBy}
      onChange={(event) => {
        const input = event.currentTarget;
        const next = parse(input.value);
        input.setCustomValidity(
          max !== null && next !== null && next > max
            ? `Maximum ${percentLabel(max)} : au-delà, votre marge minimale n’est plus respectée.`
            : "",
        );
        onChange(input.value);
      }}
      className="input mt-1.5 tabular-nums"
    />
  );
}

function Breakdown({
  article,
  result,
  short,
}: {
  article: Article;
  result: Outcome;
  short: boolean;
}) {
  const { currency } = article;
  const drop = result.fullMargin - result.margin;
  const rows: [string, string][] = [
    ["Le client paie", money(result.sale, currency)],
    ["Coût fournisseur", `− ${money(Number(article.cost), currency)}`],
    ["Frais de paiement", `− ${money(result.fees, currency)}`],
    ["Commission vendeur", `− ${money(result.commission, currency)}`],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-muted">{label}</dt>
          <dd className="font-semibold tabular-nums">{value}</dd>
        </div>
      ))}
      <div className="col-span-full flex flex-wrap items-baseline gap-x-2 border-t border-line pt-2">
        <dt className="text-muted">Marge par article</dt>
        <dd className={`font-bold tabular-nums ${short ? "text-danger" : "text-succes"}`}>
          {money(result.margin, currency)} ({percentLabel(share(result))})
        </dd>
        {drop > 0 && (
          <dd className="text-muted tabular-nums">
            soit {money(drop, currency)} de moins qu’au prix courant
          </dd>
        )}
      </div>
    </dl>
  );
}

/** The discount field of one article, with what the shop keeps at that discount. */
export function ArticleSaleFields({
  article,
  rates,
  initial,
}: {
  article: Article;
  rates: Rates;
  initial: string;
}) {
  const [value, setValue] = useState(initial);
  const max = article.max_percent === null ? null : Number(article.max_percent);
  const typed = parse(value);
  const result = typed === null ? null : outcome(article, typed, rates);
  const help = `calcul-${article.variant_id}`;
  return (
    <>
      <label className="text-sm font-semibold">
        Rabais (%)
        <PercentInput value={value} max={max} onChange={setValue} describedBy={help} />
      </label>
      <div id={help} className="order-last col-span-full" aria-live="polite">
        {max === null ? (
          <p className="text-sm text-alerte">
            Coût fournisseur inconnu : aucune limite ne protège la marge de cet article.
          </p>
        ) : (
          <>
            <p
              className={`text-sm ${typed !== null && typed > max ? "font-semibold text-danger" : "text-muted"}`}
            >
              {max > 0
                ? `Rabais maximum : ${percentLabel(max)}, pour garder au moins ${percentLabel(rates.minMargin * 100)} de marge`
                : "Aucun rabais possible : le prix courant laisse tout juste la marge minimale, ou moins."}
            </p>
            {result && (
              <div className="mt-2 rounded-lg bg-canvas p-3">
                <Breakdown
                  article={article}
                  result={result}
                  short={typed !== null && typed > max}
                />
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}

/** Whether an article belongs to a group target such as "category:4" or "brand:2". */
function inGroup(article: Article, target: string): boolean {
  const [kind, value] = target.split(":");
  if (kind === "category") return article.category_ids.includes(Number(value));
  if (kind === "brand") return article.brand_id === Number(value);
  if (kind === "type") return article.product_type === value;
  return true;
}

const SHOWN = 6;

/** The group and discount fields, with the margin of every article the discount would reach. */
export function GroupSaleFields({
  articles,
  rates,
  children,
}: {
  articles: Article[];
  rates: Rates;
  children: ReactNode; // the <option>s of the group select
}) {
  const [target, setTarget] = useState("all");
  const [value, setValue] = useState("");
  const members = useMemo(() => articles.filter((a) => inGroup(a, target)), [articles, target]);
  const known = members.filter((a) => a.max_percent !== null);
  const max = known.length ? Math.min(...known.map((a) => Number(a.max_percent))) : null;
  const typed = parse(value);
  const results =
    typed === null ? [] : known.map((a) => ({ article: a, result: outcome(a, typed, rates)! }));
  const worst = [...results].sort((a, b) => share(a.result) - share(b.result));
  const short = (a: Article) => typed !== null && typed > Number(a.max_percent);
  const losing = known.filter(short).length;
  const currencies = new Set(results.map((r) => r.article.currency));
  const total = (pick: (r: Outcome) => number) =>
    results.reduce((sum, r) => sum + pick(r.result), 0);

  return (
    <>
      <label className="col-span-2 text-sm font-semibold lg:col-span-1">
        Groupe
        <select
          name="target"
          required
          value={target}
          onChange={(event) => setTarget(event.currentTarget.value)}
          className="input mt-1.5"
        >
          {children}
        </select>
      </label>
      <label className="col-span-2 text-sm font-semibold sm:col-span-1">
        Rabais (%)
        <PercentInput value={value} max={max} onChange={setValue} describedBy="calcul-groupe" />
      </label>
      <div id="calcul-groupe" className="order-last col-span-full text-sm" aria-live="polite">
        <p className="text-muted">
          {members.length} article{members.length > 1 ? "s" : ""} dans ce groupe
          {max !== null &&
            (max > 0
              ? ` · rabais maximum : ${percentLabel(max)}, pour garder au moins ${percentLabel(rates.minMargin * 100)} de marge`
              : " · aucun rabais possible : un article est déjà à la marge minimale ou en dessous")}
          {members.length > known.length &&
            ` · ${members.length - known.length} sans coût fournisseur, donc sans limite`}
        </p>
        {typed !== null && results.length > 0 && (
          <div className="mt-3 rounded-lg bg-canvas p-3">
            <p className={`font-semibold ${losing ? "text-danger" : "text-succes"}`}>
              {losing
                ? `${losing} article${losing > 1 ? "s" : ""} sous la marge minimale : la promo sera refusée.`
                : "Marge minimale respectée partout."}
              {currencies.size === 1 &&
                ` Marge totale (une unité de chaque) : ${money(
                  total((r) => r.margin),
                  [...currencies][0],
                )}, contre ${money(
                  total((r) => r.fullMargin),
                  [...currencies][0],
                )} au prix courant.`}
            </p>
            <div className="mt-2 overflow-x-auto">
              <table className="w-full min-w-[34rem] text-left tabular-nums">
                <caption className="sr-only">Marge par article, les plus faibles d’abord</caption>
                <thead className="text-muted">
                  <tr>
                    <th className="py-1 pr-3 font-normal">Article</th>
                    <th className="whitespace-nowrap py-1 pr-3 text-right font-normal">
                      Le client paie
                    </th>
                    <th className="whitespace-nowrap py-1 pr-3 text-right font-normal">Coût</th>
                    <th className="whitespace-nowrap py-1 pr-3 text-right font-normal">
                      Frais + commission
                    </th>
                    <th className="whitespace-nowrap py-1 text-right font-normal">Marge</th>
                  </tr>
                </thead>
                <tbody>
                  {worst.slice(0, SHOWN).map(({ article, result }) => (
                    <tr key={article.variant_id} className="border-t border-line">
                      <td className="max-w-[14rem] truncate py-1 pr-3">
                        {article.product_title}, {article.name}
                      </td>
                      <td className="py-1 pr-3 text-right">
                        {money(result.sale, article.currency)}
                      </td>
                      <td className="py-1 pr-3 text-right">
                        {money(Number(article.cost), article.currency)}
                      </td>
                      <td className="py-1 pr-3 text-right">
                        {money(result.fees + result.commission, article.currency)}
                      </td>
                      <td
                        className={`whitespace-nowrap py-1 text-right font-semibold ${short(article) ? "text-danger" : ""}`}
                      >
                        {money(result.margin, article.currency)} ({percentLabel(share(result))})
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {worst.length > SHOWN && (
              <p className="mt-1 text-muted">
                Les {SHOWN} marges les plus faibles sur {worst.length} articles au coût connu.
              </p>
            )}
          </div>
        )}
      </div>
    </>
  );
}
