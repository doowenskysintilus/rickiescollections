import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { PriceCalculator } from "@/components/admin/price-calculator";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import {
  applyPrices,
  refreshRates,
  setCategoryMargin,
  setRates,
} from "@/features/admin/price-actions";
import { formatDay, formatMoney } from "@/lib/format";

import { Pagination } from "@/components/ui/pagination";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

const PAGE_SIZE = 10;

export const metadata: Metadata = { title: "Prix et marges" };

interface Rates {
  automatic: boolean;
  rates: { base: string; quote: string; rate: string; source: string; effective_at: string }[];
}
interface CategoryMargin {
  id: number;
  name: string;
  parent_id: number | null;
  percent: string | null;
  applied_percent: string;
}
interface Suggestion {
  variant_id: number;
  title: string;
  name: string;
  currency: string;
  price: string;
  other_price: string | null;
  cost: string | null;
  target_percent: string;
  recommended: string | null;
  below_minimum: boolean;
  reason: string | null;
}

const PAIRS = ["USD/CAD", "EUR/CAD", "CAD/USD", "EUR/USD"];

export default async function PricesPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("pricing.manage");
  const params = await readParams(searchParams);
  const { m } = params;
  const [rates, margins, suggestions] = await Promise.all([
    api<Rates>("/admin/exchange-rates"),
    api<{ items: CategoryMargin[] }>("/admin/pricing/categories"),
    api<{ items: Suggestion[] }>("/admin/pricing/suggestions"),
  ]);
  if (!rates.ok || !margins.ok || !suggestions.ok) {
    return <Notice code={rates.code || margins.code || suggestions.code} />;
  }
  const categories = margins.data.items;
  const path = (category: CategoryMargin): string => {
    const parent = categories.find((c) => c.id === category.parent_id);
    return parent && parent.id !== category.id
      ? `${path(parent)} › ${category.name}`
      : category.name;
  };
  const named = categories
    .map((c) => ({ ...c, path: path(c) }))
    .sort((a, b) => a.path.localeCompare(b.path, "fr"));
  const row = (c: (typeof named)[number]) => (
    <li key={c.id}>
      <form
        action={setCategoryMargin}
        className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5"
      >
        <input type="hidden" name="category_id" value={c.id} />
        <label htmlFor={`marge-${c.id}`} className="min-w-0 flex-1 basis-56 text-sm">
          <span className="block font-semibold">{c.path}</span>
          <span className="text-muted">
            {c.percent === null ? `Hérite de ${c.applied_percent} %` : "Fixée ici"}
          </span>
        </label>
        <div className="flex items-center gap-2">
          <input
            id={`marge-${c.id}`}
            name="percent"
            inputMode="decimal"
            autoComplete="off"
            defaultValue={c.percent ?? ""}
            placeholder={c.applied_percent}
            className="input !w-24 text-right tabular-nums"
          />
          <span aria-hidden="true" className="text-sm text-muted">
            %
          </span>
          <SubmitButton className="btn btn-secondary btn-sm">Enregistrer</SubmitButton>
        </div>
      </form>
    </li>
  );
  const byPair = new Map(rates.data.rates.map((r) => [`${r.base}/${r.quote}`, r]));
  const usd = byPair.get("USD/CAD");
  const eur = byPair.get("EUR/CAD");
  const items = suggestions.data.items;
  const changes = items
    .filter((s) => s.recommended && s.recommended !== s.price)
    .sort((a, b) => Number(b.below_minimum) - Number(a.below_minimum));
  const pages = Math.max(1, Math.ceil(changes.length / PAGE_SIZE));
  const page = Math.min(Math.max(Number(params.page) || 1, 1), pages);
  const losing = items.filter((s) => s.below_minimum);
  const unknown = items.filter((s) => s.reason);

  return (
    <>
      <PageHeader title="Prix et marges" />
      <Notice code={m} />

      <section aria-labelledby="taux" className="card mb-6 scroll-mt-24 p-5 sm:p-6">
        <h2 id="taux" className="titre-section">
          Taux de change
        </h2>
        <p className="mt-1 max-w-prose text-sm text-muted">
          Ils convertissent les coûts des fournisseurs et les prix sans montant fixé dans l’autre
          devise. Chaque commande garde les taux du jour où elle est passée.
          {rates.data.automatic && " Ils sont relus chaque matin auprès de la Banque du Canada."}
        </p>
        {rates.data.rates.length === 0 ? (
          <p className="mt-4 rounded-control bg-alerte-pale px-4 py-3 text-sm text-alerte">
            Aucun taux enregistré : les articles d’une autre devise ne peuvent pas être vendus.
          </p>
        ) : (
          <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {PAIRS.map((pair) => {
              const row = byPair.get(pair);
              return (
                <div key={pair} className="rounded-control bg-canvas px-4 py-3">
                  <dt className="text-sm text-muted">1 {pair.replace("/", " en ")}</dt>
                  <dd className="font-display text-xl font-bold tabular-nums">
                    {row
                      ? Number(row.rate).toLocaleString("fr-CA", { maximumFractionDigits: 4 })
                      : "—"}
                  </dd>
                  {row && (
                    <dd className="text-xs text-muted">
                      {row.source}, {formatDay(row.effective_at)}
                    </dd>
                  )}
                </div>
              );
            })}
          </dl>
        )}
        <form
          action={setRates}
          className="mt-5 grid grid-cols-2 items-end gap-3 sm:grid-cols-[10rem_10rem_1fr]"
        >
          <div>
            <label htmlFor="taux-usd" className="label">
              1 USD en CAD
            </label>
            <input
              id="taux-usd"
              name="usd"
              inputMode="decimal"
              required
              autoComplete="off"
              defaultValue={usd ? Number(usd.rate).toFixed(4) : ""}
              className="input"
            />
          </div>
          <div>
            <label htmlFor="taux-eur" className="label">
              1 EUR en CAD
            </label>
            <input
              id="taux-eur"
              name="eur"
              inputMode="decimal"
              autoComplete="off"
              defaultValue={eur ? Number(eur.rate).toFixed(4) : ""}
              className="input"
            />
          </div>
          <div className="col-span-2 flex flex-wrap items-center gap-3 sm:col-span-1">
            <SubmitButton>Enregistrer les taux</SubmitButton>
            {rates.data.automatic && (
              <SubmitButton formAction={refreshRates} formNoValidate className="btn btn-secondary">
                Relire la Banque du Canada
              </SubmitButton>
            )}
          </div>
          <label className="col-span-2 flex items-start gap-3 text-sm sm:col-span-3">
            <input type="checkbox" name="confirmed" className="mt-1 shrink-0" />
            <span className="max-w-prose">
              Je confirme un écart de plus de 20 % avec le taux précédent (sinon il est refusé, pour
              éviter une faute de frappe).
            </span>
          </label>
        </form>
      </section>

      <section aria-labelledby="calcul" className="card mb-6 p-5 sm:p-6">
        <h2 id="calcul" className="titre-section">
          Calculateur de prix
        </h2>
        <p className="mb-4 mt-1 max-w-prose text-sm text-muted">
          Pour un article : ce qu’il coûte vraiment, le prix sous lequel il fait perdre de l’argent
          et le prix qui atteint la marge visée.
        </p>
        <PriceCalculator categories={named.map((c) => ({ id: c.id, name: c.path }))} />
      </section>

      <section aria-labelledby="marges" className="card mb-6 scroll-mt-24 p-5 sm:p-6">
        <h2 id="marges" className="titre-section">
          Marge visée par catégorie
        </h2>
        <p className="mt-1 max-w-prose text-sm text-muted">
          Part du prix qui reste après le fournisseur et les frais de paiement. Vide : celle de la
          catégorie au-dessus, sinon 30 %. Elle sert aux prix conseillés et aux imports.
        </p>
        {named.length === 0 ? (
          <p className="mt-4 text-sm text-muted">Aucune catégorie pour le moment.</p>
        ) : (
          <>
            <ul className="mt-4 divide-y divide-line">
              {named.filter((c) => c.parent_id === null || c.percent !== null).map(row)}
            </ul>
            <details className="mt-2 border-t border-line pt-3">
              <summary className="lien cursor-pointer py-1 text-sm font-semibold">
                Toutes les sous-catégories ({named.filter((c) => c.parent_id !== null).length})
              </summary>
              <ul className="mt-2 divide-y divide-line">
                {named.filter((c) => c.parent_id !== null && c.percent === null).map(row)}
              </ul>
            </details>
          </>
        )}
      </section>

      <section aria-labelledby="suggestions" className="card scroll-mt-24 p-5 sm:p-6">
        <h2 id="suggestions" className="titre-section">
          Prix conseillés
        </h2>
        <p className="mt-1 max-w-prose text-sm text-muted">
          Le prix qui atteint la marge de la catégorie avec le fournisseur le plus cher, sans
          descendre sous la marge minimale même avec un vendeur. Rien ne change sans votre accord ;
          une promo en cours garde son pourcentage.
        </p>
        {losing.length > 0 && (
          <p className="mt-4 rounded-control bg-danger-pale px-4 py-3 text-sm font-semibold text-danger">
            {losing.length} article{losing.length > 1 ? "s" : ""} sous la marge minimale dans au
            moins une devise.
          </p>
        )}
        {changes.length === 0 ? (
          <p className="mt-4 rounded-control bg-canvas px-4 py-3 text-sm">
            Tous les prix suivent leur marge visée.
          </p>
        ) : (
          <form action={applyPrices} className="mt-4">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[44rem] text-sm">
                <caption className="sr-only">Prix actuels et prix conseillés</caption>
                <thead className="border-b border-line text-left text-muted">
                  <tr>
                    <th scope="col" className="w-10 py-3 pr-2">
                      <span className="sr-only">Choisir</span>
                    </th>
                    <th scope="col" className="py-3 pr-4 font-semibold">
                      Article
                    </th>
                    <th scope="col" className="py-3 pr-4 text-right font-semibold">
                      Coût livré
                    </th>
                    <th scope="col" className="py-3 pr-4 text-right font-semibold">
                      Prix actuel
                    </th>
                    <th scope="col" className="py-3 text-right font-semibold">
                      Prix conseillé
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {changes.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((s) => {
                    const up = Number(s.recommended) > Number(s.price);
                    return (
                      <tr key={s.variant_id} className="hover:bg-canvas">
                        <td className="py-3 pr-2 align-top">
                          <input
                            type="checkbox"
                            name="pick"
                            value={`${s.variant_id}:${s.recommended}`}
                            defaultChecked={s.below_minimum}
                            aria-label={`Appliquer le prix conseillé à ${s.title} (${s.name})`}
                            className="mt-0.5"
                          />
                        </td>
                        <th scope="row" className="max-w-72 py-3 pr-4 text-left font-semibold">
                          <span className="block truncate">{s.title}</span>
                          <span className="block truncate font-normal text-muted">
                            {s.name}, marge visée {s.target_percent} %
                          </span>
                          {s.below_minimum && (
                            <span className="badge badge-danger mt-1">Sous la marge minimale</span>
                          )}
                        </th>
                        <td className="py-3 pr-4 text-right tabular-nums">
                          {s.cost ? formatMoney(s.cost, s.currency) : "—"}
                        </td>
                        <td className="py-3 pr-4 text-right tabular-nums">
                          {formatMoney(s.price, s.currency)}
                          {s.other_price && (
                            <span className="block text-xs text-muted">
                              + prix fixé dans l’autre devise
                            </span>
                          )}
                        </td>
                        <td className="py-3 text-right font-semibold tabular-nums">
                          {formatMoney(s.recommended!, s.currency)}
                          <span
                            className={`block text-xs font-normal ${up ? "text-succes" : "text-alerte"}`}
                          >
                            {up ? "+" : "−"}
                            {formatMoney(
                              Math.abs(Number(s.recommended) - Number(s.price)).toFixed(2),
                              s.currency,
                            )}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <SubmitButton>Appliquer les prix cochés</SubmitButton>
              <p className="text-sm text-muted">
                Un prix fixé dans l’autre devise ne change pas : modifiez-le sur la fiche produit.
              </p>
            </div>
          </form>
        )}
        <Pagination
          path="/admin/prix"
          params={params}
          total={changes.length}
          pageSize={PAGE_SIZE}
          anchor="suggestions"
        />
        {unknown.length > 0 && (
          <p className="mt-4 text-sm text-muted">
            Sans prix conseillé : {unknown.length} article{unknown.length > 1 ? "s" : ""} sans
            fournisseur ou sans taux de change.
          </p>
        )}
      </section>
    </>
  );
}
