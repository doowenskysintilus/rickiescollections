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
import { type Reward, type RewardBasis, quarterOf } from "@/types/rewards";

export const metadata: Metadata = { title: "Récompenses" };

interface Rewards {
  start: string;
  end: string;
  opens_on: string;
  open: boolean;
  basis: RewardBasis;
  quarters: string[];
  winners: number;
  min_orders: number;
  currency: string;
  missing_rates: string[];
  ranking: {
    place: number;
    seller_id: number;
    display_name: string;
    email: string;
    orders: number;
    revenue: string;
    eligible: boolean;
    rewarded: boolean;
  }[];
  rewards: (Reward & { display_name: string; email: string; orders: number; revenue: string })[];
  gifts: { id: number; title: string }[];
}

const BASES: Record<RewardBasis, string> = {
  SALES: "Plus de ventes",
  REVENUE: "Plus de chiffre d’affaires",
};
const PILL =
  "btn btn-secondary btn-sm aria-[current=true]:!border-prune aria-[current=true]:!bg-prune-pale aria-[current=true]:!text-prune";

const quarterName = (start: string) => {
  const [quarter, year] = quarterOf(start);
  return `T${quarter} ${year}`;
};
const ordinal = (place: number) => (place === 1 ? "1er" : `${place}e`);
const sales = (count: number) => `${count} vente${count > 1 ? "s" : ""}`;

export default async function RewardsPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const t = await getT();
  const { m, period, basis } = await readParams(searchParams);
  const query = new URLSearchParams({ ...(period && { period }), ...(basis && { basis }) });
  const result = await api<Rewards>(`/admin/rewards?${query}`);
  if (!result.ok) {
    return <Notice code={result.status === 422 ? "invalid_quarter" : result.code} />;
  }
  const page = result.data;
  const link = (change: Record<string, string>) =>
    `/admin/recompenses?${new URLSearchParams({ period: page.start, basis: page.basis, ...change })}`;

  return (
    <>
      <PageHeader title="Récompenses" />
      <Notice code={m} />
      <p className="mb-6 max-w-prose text-sm text-muted">
        Chaque trimestre, offrez un article de la boutique aux {page.winners} premiers vendeurs, à
        partir de {page.min_orders} ventes. Rien n’est attribué sans votre accord, et un vendeur
        reçoit un seul cadeau par trimestre.
      </p>

      <div className="card mb-6 space-y-4 p-4 sm:p-5">
        <nav aria-label="Trimestre">
          <p className="label">Trimestre</p>
          <div className="flex flex-wrap gap-2">
            {page.quarters.map((start, index) => (
              <Link
                key={start}
                href={link({ period: start })}
                aria-current={start === page.start ? "true" : undefined}
                className={PILL}
              >
                {quarterName(start)}
                {index === 0 && " (en cours)"}
              </Link>
            ))}
          </div>
        </nav>
        <nav aria-label="Classement">
          <p className="label">Classement</p>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(BASES) as RewardBasis[]).map((key) => (
              <Link
                key={key}
                href={link({ basis: key })}
                aria-current={key === page.basis ? "true" : undefined}
                className={PILL}
              >
                {BASES[key]}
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
          Classement provisoire : les cadeaux pourront être attribués à partir du{" "}
          {t.day(page.opens_on)}, 15 jours après la fin du trimestre, une fois les retours reçus.
        </p>
      )}

      <section aria-labelledby="classement">
        <h2 id="classement" className="titre-section mb-4">
          Classement du {t.day(page.start)} au {t.day(page.end)}
        </h2>
        {page.ranking.length === 0 ? (
          <EmptyState
            title="Aucune vente sur ce trimestre"
            detail="Les vendeurs apparaissent ici dès qu’une commande passée par leur lien est payée."
          />
        ) : (
          <ol className="card divide-y divide-line">
            {page.ranking.map((row) => (
              <li key={row.seller_id} className="flex flex-wrap items-center gap-4 p-4 sm:p-5">
                <span
                  className={`grid size-11 shrink-0 place-items-center rounded-full font-bold ${
                    row.eligible ? "bg-prune text-white" : "bg-canvas text-muted"
                  }`}
                >
                  {ordinal(row.place)}
                </span>
                <div className="min-w-0 flex-1 basis-40">
                  <p className="truncate font-semibold">{row.display_name}</p>
                  <p className="truncate text-sm text-muted">{row.email}</p>
                  <p className="mt-1 text-sm tabular-nums">
                    <span className={page.basis === "SALES" ? "font-bold" : "text-muted"}>
                      {sales(row.orders)}
                    </span>
                    {" · "}
                    <span className={page.basis === "REVENUE" ? "font-bold" : "text-muted"}>
                      {t.money(row.revenue, page.currency)}
                    </span>
                  </p>
                </div>
                {row.rewarded ? (
                  <span className="badge badge-succes">Déjà récompensé</span>
                ) : !row.eligible ? (
                  <span className="text-sm text-muted">
                    {row.orders < page.min_orders
                      ? `Moins de ${page.min_orders} ventes`
                      : `Après la ${page.winners}e place`}
                  </span>
                ) : (
                  page.open &&
                  (page.gifts.length === 0 ? (
                    <span className="text-sm text-muted">Aucun article en vente à offrir</span>
                  ) : (
                    <form
                      action={giveReward}
                      className="flex w-full flex-wrap items-end gap-3 sm:w-auto"
                    >
                      <input type="hidden" name="seller_id" value={row.seller_id} />
                      <input type="hidden" name="period" value={page.start} />
                      <input type="hidden" name="basis" value={page.basis} />
                      <div className="w-full sm:w-64">
                        <label htmlFor={`cadeau-${row.seller_id}`} className="label">
                          Cadeau
                        </label>
                        <select
                          id={`cadeau-${row.seller_id}`}
                          name="product_id"
                          required
                          defaultValue=""
                          className="input"
                        >
                          <option value="" disabled>
                            Choisir un article
                          </option>
                          {page.gifts.map((gift) => (
                            <option key={gift.id} value={gift.id}>
                              {gift.title}
                            </option>
                          ))}
                        </select>
                      </div>
                      <ConfirmButton
                        title={`Offrir ce cadeau à ${row.display_name} ?`}
                        detail="Le vendeur le verra dans son espace et recevra un courriel."
                        className="btn btn-primary"
                      >
                        Attribuer
                      </ConfirmButton>
                    </form>
                  ))
                )}
              </li>
            ))}
          </ol>
        )}
        <p className="mt-3 max-w-prose text-xs text-muted">
          Prix des articles, sans la livraison, en {page.currency}. Les commandes annulées et les
          montants remboursés sont retirés. À égalité, l’autre classement départage.
        </p>
      </section>

      <section aria-labelledby="attribues" className="mt-10">
        <h2 id="attribues" className="titre-section mb-4">
          Cadeaux attribués
        </h2>
        {page.rewards.length === 0 ? (
          <p className="card p-4 text-sm text-muted">Aucun cadeau attribué pour le moment.</p>
        ) : (
          <>
            <ul className="card divide-y divide-line">
              {page.rewards.map((reward) => (
                <li key={reward.id} className="flex flex-wrap items-center gap-4 p-4 sm:p-5">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="flex flex-wrap items-center gap-2 font-semibold">
                      <span className="break-words">{reward.gift}</span>
                      <span className={`badge ${reward.delivered ? "badge-succes" : "badge-alerte"}`}>
                        {reward.delivered ? "Remis" : "À remettre"}
                      </span>
                    </p>
                    <p className="truncate text-sm text-muted">
                      {reward.display_name}, {reward.email}
                    </p>
                    <p className="text-sm text-muted">
                      {quarterName(reward.start)}, {ordinal(reward.place)} :{" "}
                      {BASES[reward.basis].toLowerCase()} ({sales(reward.orders)},{" "}
                      {t.money(reward.revenue, page.currency)})
                    </p>
                  </div>
                  <form action={setRewardDelivered} className="flex flex-wrap gap-2">
                    <input type="hidden" name="reward_id" value={reward.id} />
                    <input type="hidden" name="period" value={page.start} />
                    <input type="hidden" name="basis" value={page.basis} />
                    <input type="hidden" name="delivered" value={String(!reward.delivered)} />
                    <SubmitButton className="btn btn-secondary btn-sm">
                      {reward.delivered ? "Pas encore remis" : "Marquer comme remis"}
                    </SubmitButton>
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
              Convenez de la taille, de la couleur et de l’adresse avec le vendeur, puis commandez
              l’article vous-même : le stock et le fournisseur ne sont pas touchés ici.
            </p>
          </>
        )}
      </section>
    </>
  );
}
