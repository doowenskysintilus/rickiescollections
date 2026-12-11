import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { StatTile } from "@/components/admin/stat-tile";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { AlertIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { clearSale, setSale } from "@/features/admin/actions";
import { formatDay, formatMoney } from "@/lib/format";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { Article } from "@/types/shop";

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
  const { m, vue } = await readParams(searchParams);
  const [articles, alerts] = await Promise.all([
    api<{ items: Article[] }>("/admin/articles"),
    api<{ items: { variant_id: number }[] }>("/admin/pricing/alerts"),
  ]);
  if (!articles.ok) return <Notice code={articles.code} />;
  const losing = new Set(alerts.ok ? alerts.data.items.map((a) => a.variant_id) : []);
  const all = articles.data.items;
  const views = {
    tous: all,
    actives: all.filter((a) => a.on_sale),
    inactives: all.filter((a) => a.sale_price && !a.on_sale),
    alertes: all.filter((a) => losing.has(a.variant_id)),
  };
  const view = vue && vue in views ? (vue as keyof typeof views) : "tous";
  const shown = views[view];
  const tiles = [
    ["tous", "Articles", "text-ink"],
    ["actives", "Promos actives", "text-prune"],
    ["inactives", "Hors période", "text-ink"],
    ["alertes", "Vendus à perte", views.alertes.length ? "text-danger" : "text-ink"],
  ] as const;

  return (
    <>
      <PageHeader title="Articles en promo" />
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
            <li
              key={article.variant_id}
              className="grid gap-4 p-4 sm:p-5 xl:grid-cols-[1fr_34rem] xl:items-center"
            >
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
                      Prix promo {formatMoney(article.sale_price, article.currency)}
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
                    Attention : ce prix ne couvre pas le coût et les frais.
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-end gap-3 xl:justify-end">
                <form
                  action={setSale}
                  className="grid flex-1 grid-cols-2 items-end gap-3 sm:grid-cols-[7rem_1fr_1fr_auto]"
                  key={`${article.sale_price}-${article.sale_starts_at}-${article.sale_ends_at}`}
                >
                  <input type="hidden" name="variant_id" value={article.variant_id} />
                  <label className="text-sm font-semibold">
                    Prix promo
                    <input
                      name="sale_price"
                      inputMode="decimal"
                      autoComplete="off"
                      required
                      defaultValue={article.sale_price ?? ""}
                      className="input mt-1.5 tabular-nums"
                    />
                  </label>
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
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-sm text-muted">
        Les dates sont en temps universel (UTC). Les prix promo se saisissent dans la devise de
        l’article.
      </p>
    </>
  );
}
