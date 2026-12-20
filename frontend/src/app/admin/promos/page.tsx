import type { Metadata } from "next";
import Link from "next/link";

import { ListTools, PAGE_SIZE, pageOf } from "@/components/admin/list-tools";
import { PageHeader } from "@/components/layout/page-header";
import { Pagination } from "@/components/ui/pagination";
import { ArticleSaleFields, GroupSaleFields } from "@/components/admin/sale-calculator";
import { StatTile } from "@/components/admin/stat-tile";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { AlertIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { clearGroupSale, clearSale, setGroupSale, setSale } from "@/features/admin/actions";
import { formatDay, formatMoney } from "@/lib/format";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { getBrands, getCategories } from "@/services/catalog";
import { requirePermission } from "@/services/session";
import { PRODUCT_TYPES, type Category } from "@/types/catalog";
import type { Article, ArticleList } from "@/types/shop";

export const metadata: Metadata = { title: "Promos" };

function period(article: Article): string {
  const { sale_starts_at: from, sale_ends_at: to } = article;
  if (from && to) return `du ${formatDay(from)} au ${formatDay(to)}`;
  if (from) return `à partir du ${formatDay(from)}`;
  if (to) return `jusqu’au ${formatDay(to)}`;
  return "sans date de fin";
}

export default async function SalesPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("pricing.manage");
  const params = await readParams(searchParams);
  const { m, vue } = params;
  const [articles, alerts, brands, categories] = await Promise.all([
    api<ArticleList>("/admin/articles"),
    api<{ items: { variant_id: number }[] }>("/admin/pricing/alerts"),
    getBrands(),
    getCategories(),
  ]);
  const path = (category: Category): string => {
    const parent = categories.find((c) => c.id === category.parent_id);
    return parent ? `${path(parent)} › ${category.name}` : category.name;
  };
  const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name, "fr");
  if (!articles.ok) return <Notice code={articles.code} />;
  const losing = new Set(alerts.ok ? alerts.data.items.map((a) => a.variant_id) : []);
  const all = articles.data.items;
  const rates = {
    feeRate: Number(articles.data.fee_rate),
    feeFixed: Number(articles.data.fee_fixed),
    commission: Number(articles.data.commission_percent) / 100,
    minMargin: Number(articles.data.min_margin_percent) / 100,
  };
  const views = {
    tous: all,
    actives: all.filter((a) => a.on_sale),
    inactives: all.filter((a) => a.sale_price && !a.on_sale),
    alertes: all.filter((a) => losing.has(a.variant_id)),
  };
  const view = vue && vue in views ? (vue as keyof typeof views) : "tous";
  const { rows: shown, total } = pageOf(
    views[view],
    params,
    (a) => `${a.product_title} ${a.name}`,
  );
  const tiles = [
    ["tous", "Articles", "text-ink"],
    ["actives", "Promos actives", "text-prune"],
    ["inactives", "Hors période", "text-ink"],
    ["alertes", "Marge insuffisante", views.alertes.length ? "text-danger" : "text-ink"],
  ] as const;

  return (
    <>
      <PageHeader title="Articles en promo" />
      <details className="card mb-6 p-5 sm:p-6">
        <summary className="titre-section cursor-pointer">Mettre un groupe en promo</summary>
      <form action={setGroupSale}>
        <p className="mt-2 text-sm text-muted">
          Le même rabais pour tous les articles du groupe ; une famille comprend toutes ses
          catégories. Les articles ajoutés plus tard au groupe ne sont pas inclus : appliquez de
          nouveau pour eux.
        </p>
        <div className="mt-4 grid grid-cols-2 items-end gap-3 lg:grid-cols-[1fr_7rem_10rem_10rem]">
          <GroupSaleFields articles={all} rates={rates}>
            <option value="all">Toute la boutique</option>
            <optgroup label="Familles">
              {categories
                .filter((c) => c.parent_id === null)
                .sort(byName)
                .map((c) => (
                  <option key={c.id} value={`category:${c.id}`}>
                    {c.name}
                  </option>
                ))}
            </optgroup>
            <optgroup label="Catégories">
              {categories
                .filter((c) => c.parent_id !== null)
                .map((c) => ({ id: c.id, name: path(c) }))
                .sort(byName)
                .map((c) => (
                  <option key={c.id} value={`category:${c.id}`}>
                    {c.name}
                  </option>
                ))}
            </optgroup>
            <optgroup label="Marques">
              {[...brands].sort(byName).map((b) => (
                <option key={b.id} value={`brand:${b.id}`}>
                  {b.name}
                </option>
              ))}
            </optgroup>
            <optgroup label="Types de produit">
              {Object.entries(PRODUCT_TYPES).map(([value, label]) => (
                <option key={value} value={`type:${value}`}>
                  {label}
                </option>
              ))}
            </optgroup>
          </GroupSaleFields>
          <label className="text-sm font-semibold">
            Début
            <input name="starts_on" type="date" className="input mt-1.5" />
          </label>
          <label className="text-sm font-semibold">
            Fin
            <input name="ends_on" type="date" className="input mt-1.5" />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap gap-3">
          <SubmitButton>Appliquer au groupe</SubmitButton>
          <ConfirmButton
            title="Retirer la promo de ce groupe ?"
            detail="Tous les articles du groupe choisi reviendront immédiatement à leur prix courant."
            className="btn btn-secondary"
            formAction={clearGroupSale}
          >
            Retirer la promo du groupe
          </ConfirmButton>
        </div>
      </form>
      </details>
      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {tiles.map(([key, label, tone], index) => (
          <StatTile
            key={key}
            label={label}
            value={views[key].length}
            tone={tone}
            href={key === "tous" ? "/admin/promos" : `/admin/promos?vue=${key}`}
            current={view === key}
            delay={index * 50}
          />
        ))}
      </div>
      <Notice code={m} />
      <ListTools
        path="/admin/promos"
        params={params}
        total={total}
        placeholder="Produit ou modèle"
      />

      {shown.length === 0 ? (
        <EmptyState
          title="Aucun article dans cette vue"
          detail="Choisissez un autre indicateur pour afficher des articles."
        >
          <Link href="/admin/promos" className="btn btn-primary">
            Voir tous les articles
          </Link>
        </EmptyState>
      ) : (
        <ul className="cascade card divide-y divide-line">
          {shown.map((article) => (
            <li key={article.variant_id} className="px-4 py-3 sm:px-5">
              <div className="min-w-0">
                <p className="font-semibold">{article.product_title}</p>
                <p className="text-sm text-muted">
                  {article.name}, prix courant{" "}
                  <span className="font-semibold tabular-nums text-ink">
                    {formatMoney(article.price, article.currency)}
                  </span>
                </p>
                {article.sale_price && (
                  <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-bold tabular-nums text-prune">
                      −{Number(article.percent).toLocaleString("fr-CA")} % · Prix promo{" "}
                      {formatMoney(article.sale_price, article.currency)}
                    </span>
                    <span className={`badge ${article.on_sale ? "badge-succes" : "badge-alerte"}`}>
                      {article.on_sale ? "Active" : "Inactive"}
                    </span>
                    <span className="text-muted">{period(article)}</span>
                  </p>
                )}
                {losing.has(article.variant_id) && (
                  <p className="mt-2 flex items-start gap-2 text-sm font-semibold text-danger">
                    <AlertIcon />
                    Attention : ce prix ne vous laisse pas la marge minimale.
                  </p>
                )}
              </div>

              <details className="mt-1">
                <summary className="lien cursor-pointer text-sm font-semibold">
                  {article.sale_price ? "Modifier la promo" : "Mettre en promo"}
                  <span className="sr-only"> : {article.product_title}</span>
                </summary>
              <div className="mt-3 flex flex-wrap items-end gap-3">
                <form
                  action={setSale}
                  className="grid flex-1 grid-cols-2 items-end gap-3 sm:grid-cols-[6rem_1fr_1fr_auto]"
                  key={`${article.percent}-${article.sale_starts_at}-${article.sale_ends_at}`}
                >
                  <input type="hidden" name="variant_id" value={article.variant_id} />
                  <ArticleSaleFields
                    article={article}
                    rates={rates}
                    initial={article.percent ? String(Number(article.percent)) : ""}
                  />
                  <label className="text-sm font-semibold">
                    Début
                    <input
                      name="starts_on"
                      type="date"
                      defaultValue={article.sale_starts_at?.slice(0, 10)}
                      className="input mt-1.5"
                    />
                  </label>
                  <label className="text-sm font-semibold">
                    Fin
                    <input
                      name="ends_on"
                      type="date"
                      defaultValue={article.sale_ends_at?.slice(0, 10)}
                      className="input mt-1.5"
                    />
                  </label>
                  <SubmitButton>Appliquer</SubmitButton>
                </form>
                {article.sale_price && (
                  <form action={clearSale}>
                    <input type="hidden" name="variant_id" value={article.variant_id} />
                    <ConfirmButton
                      title="Retirer la promo ?"
                      detail={`${article.product_title} reviendra immédiatement à son prix courant.`}
                    >
                      Retirer la promo
                    </ConfirmButton>
                  </form>
                )}
              </div>
              </details>
            </li>
          ))}
        </ul>
      )}
      <Pagination path="/admin/promos" params={params} total={total} pageSize={PAGE_SIZE} />
      <p className="mt-3 text-sm text-muted">
        Les dates sont en temps universel (UTC). Le prix promo est calculé à partir du rabais et
        arrondi au cent ; si le prix courant change, le rabais en pourcentage est conservé. La marge
        compte le fournisseur le plus cher, les frais de paiement{" "}
        {`(${(rates.feeRate * 100).toLocaleString("fr-CA")} % + ${rates.feeFixed.toLocaleString("fr-CA", { minimumFractionDigits: 2 })} par vente)`}{" "}
        et la commission vendeur la plus haute ({(rates.commission * 100).toLocaleString("fr-CA")} %), comme si
        chaque vente passait par un vendeur.
      </p>
    </>
  );
}
