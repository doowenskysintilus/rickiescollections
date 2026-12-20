import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { MissingRates } from "@/components/stats/period";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { cancelReward, giveReward, setRewardDelivered } from "@/features/seller/actions";
import { getT } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import { type Reward, quarterOf } from "@/types/rewards";

export const metadata: Metadata = { title: "Récompenses" };

interface Rewards {
  start: string;
  end: string;
  opens_on: string;
  open: boolean;
  quarters: string[];
  currency: string;
  missing_rates: string[];
  due: {
    seller_id: number;
    display_name: string;
    email: string;
    class_name: string;
    orders: number;
    items: number;
    revenue: string;
    cash: string;
    articles: string;
  }[];
  rewards: (Reward & { display_name: string; email: string; orders: number; revenue: string })[];
}

const PILL =
  "btn btn-secondary btn-sm aria-[current=true]:!border-prune aria-[current=true]:!bg-prune-pale aria-[current=true]:!text-prune";

const quarterName = (start: string) => {
  const [quarter, year] = quarterOf(start);
  return `T${quarter} ${year}`;
};
const count = (value: number, word: string) => `${value} ${word}${value > 1 ? "s" : ""}`;

export default async function RewardsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const t = await getT();
  const { m, period } = await readParams(searchParams);
  const query = new URLSearchParams({ ...(period && { period }) });
  const result = await api<Rewards>(`/admin/rewards?${query}`);
  if (!result.ok) {
    return <Notice code={result.status === 422 ? "invalid_quarter" : result.code} />;
  }
  const page = result.data;
  const money = (value: string) => t.money(value, page.currency);

  return (
    <>
      <PageHeader title="Récompenses" />
      <Notice code={m} />
      <p className="mb-6 max-w-prose text-sm text-muted">
        Le montant vient des résultats du trimestre et des{" "}
        <Link href="/admin/classes" className="lien">
          classes
        </Link>
        . Rien n’est offert sans votre accord. Le vendeur a ensuite 30 jours pour choisir entre
        l’argent et des articles.
      </p>

      <div className="card mb-6 space-y-4 p-4 sm:p-5">
        <nav aria-label="Trimestre">
          <p className="label">Trimestre</p>
          <div className="flex flex-wrap gap-2">
            {page.quarters.map((start, index) => (
              <Link
                key={start}
                href={`/admin/recompenses?period=${start}`}
                aria-current={start === page.start ? "true" : undefined}
                className={PILL}
              >
                {quarterName(start)}
                {index === 0 && " (en cours)"}
              </Link>
            ))}
          </div>
        </nav>
      </div>

      <MissingRates rates={page.missing_rates} currency={page.currency}>
        <Link href="/admin/prix" className="lien">
          Ajouter un taux
        </Link>
      </MissingRates>
      {!page.open && (
        <p role="status" className="mb-6 rounded-control bg-alerte-pale px-4 py-3 text-sm text-alerte">
          Montants provisoires : les cadeaux pourront être offerts à partir du{" "}
          {t.day(page.opens_on)}, 15 jours après la fin du trimestre, une fois les retours reçus.
        </p>
      )}

      <section aria-labelledby="a-offrir">
        <h2 id="a-offrir" className="titre-section mb-4">
          À offrir, du {t.day(page.start)} au {t.day(page.end)}
        </h2>
        {page.due.length === 0 ? (
          <EmptyState
            title="Aucun cadeau à offrir pour ce trimestre"
            detail="Les vendeurs apparaissent ici quand leurs commandes et leurs ventes atteignent les minimums d’une classe avec cadeau."
          />
        ) : (
          <ul className="card divide-y divide-line">
            {page.due.map((row) => (
              <li key={row.seller_id} className="flex flex-wrap items-center gap-4 p-4 sm:p-5">
                <div className="min-w-0 flex-1 basis-56">
                  <p className="flex flex-wrap items-center gap-2 font-semibold">
                    <span className="break-words">{row.display_name}</span>
                    <span className="badge badge-neutre">{row.class_name}</span>
                  </p>
                  <p className="truncate text-sm text-muted">{row.email}</p>
                  <p className="mt-1 text-sm tabular-nums">
                    {count(row.orders, "commande")}, {money(row.revenue)},{" "}
                    {count(row.items, "article")} pour le calcul
                  </p>
                </div>
                <p className="tabular-nums">
                  <span className="block text-xl font-bold">{money(row.cash)}</span>
                  <span className="text-sm text-muted">ou {money(row.articles)} d’articles</span>
                </p>
                {page.open && (
                  <form action={giveReward}>
                    <input type="hidden" name="seller_id" value={row.seller_id} />
                    <input type="hidden" name="period" value={page.start} />
                    <ConfirmButton
                      title={`Offrir ${money(row.cash)} à ${row.display_name} ?`}
                      detail={`Le vendeur recevra un courriel et choisira entre l’argent et ${money(row.articles)} d’articles.`}
                      className="btn btn-primary"
                    >
                      Offrir
                    </ConfirmButton>
                  </form>
                )}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 max-w-prose text-xs text-muted">
          Prix des articles, sans la livraison, en {page.currency}. Les commandes annulées et les
          montants remboursés sont retirés.
        </p>
      </section>

      <section aria-labelledby="attribues" className="mt-10">
        <h2 id="attribues" className="titre-section mb-4">
          Cadeaux offerts
        </h2>
        {page.rewards.length === 0 ? (
          <p className="card p-4 text-sm text-muted">Aucun cadeau offert pour le moment.</p>
        ) : (
          <>
            <ul className="card divide-y divide-line">
              {page.rewards.map((reward) => (
                <li key={reward.id} className="flex flex-wrap items-center gap-4 p-4 sm:p-5">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="flex flex-wrap items-center gap-2 font-semibold">
                      <span className="break-words">{reward.display_name}</span>
                      <span
                        className={`badge ${
                          reward.delivered || (reward.chosen && reward.picks.length === 0)
                            ? "badge-succes"
                            : reward.chosen
                              ? "badge-alerte"
                              : "badge-neutre"
                        }`}
                      >
                        {!reward.chosen
                          ? "Choix en attente"
                          : reward.picks.length === 0
                            ? "Ajouté à ses gains"
                            : reward.delivered
                              ? "Remis"
                              : "À remettre"}
                      </span>
                    </p>
                    <p className="truncate text-sm text-muted">{reward.email}</p>
                    <p className="text-sm text-muted">
                      {quarterName(reward.start)}, {reward.class_name} (
                      {count(reward.orders, "commande")}, {money(reward.revenue)})
                    </p>
                    {reward.chosen ? (
                      <ul className="mt-2 space-y-1 text-sm tabular-nums">
                        {reward.picks.map((pick, index) => (
                          <li key={index} className="break-words">
                            {[pick.title, pick.name, pick.sku].filter(Boolean).join(", ")}
                            {Number(pick.price) > 0 && ` : ${money(pick.price)}`}
                          </li>
                        ))}
                        {Number(reward.cash_due) > 0 && (
                          <li className="font-semibold">
                            {money(reward.cash_due ?? "0")} dans son solde, voir{" "}
                            <Link href="/admin/versements" className="lien">
                              Versements
                            </Link>
                          </li>
                        )}
                      </ul>
                    ) : (
                      <p className="mt-2 text-sm tabular-nums">
                        {money(reward.cash)} ou {money(reward.articles)} d’articles, à choisir avant
                        le {t.day(reward.choose_by)}
                      </p>
                    )}
                  </div>
                  <form action={setRewardDelivered} className="flex flex-wrap gap-2">
                    <input type="hidden" name="reward_id" value={reward.id} />
                    <input type="hidden" name="period" value={page.start} />
                    <input type="hidden" name="delivered" value={String(!reward.delivered)} />
                    {reward.picks.length > 0 && (
                      <SubmitButton className="btn btn-secondary btn-sm">
                        {reward.delivered ? "Pas encore remis" : "Marquer comme remis"}
                      </SubmitButton>
                    )}
                    {!reward.delivered && (
                      <ConfirmButton
                        title="Retirer ce cadeau ?"
                        detail={`${reward.display_name} ne le verra plus dans son espace. Si le courriel est déjà parti, prévenez la personne.`}
                        formAction={cancelReward}
                      >
                        Retirer
                      </ConfirmButton>
                    )}
                  </form>
                </li>
              ))}
            </ul>
            <p className="mt-3 max-w-prose text-xs text-muted">
              Demandez l’adresse au vendeur, puis commandez les articles vous-même, livraison à
              votre charge : le stock et le fournisseur ne sont pas touchés ici.
            </p>
          </>
        )}
      </section>
    </>
  );
}
