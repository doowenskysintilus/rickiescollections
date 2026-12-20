import { PageHeader } from "@/components/layout/page-header";
import { type GiftArticle, GiftPicker } from "@/components/seller/gift-picker";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { Notice } from "@/components/ui/form";
import Link from "@/components/ui/link";
import { chooseReward } from "@/features/seller/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import { type Reward, quarterOf } from "@/types/rewards";

export const generateMetadata = titled("Choisir mon cadeau");

export default async function GiftPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: SearchParams;
}) {
  await requireUser();
  const [t, { id }, { m }] = await Promise.all([getT(), params, readParams(searchParams)]);
  const result = await api<{ reward: Reward; items: GiftArticle[] }>(
    `/account/seller/rewards/${Number(id) || 0}`,
  );
  const back = (
    <Link href="/vendeur" className="lien text-sm">
      {t("Retour à mon espace vendeur")}
    </Link>
  );
  if (!result.ok || result.data.reward.chosen) {
    return (
      <div className="mx-auto max-w-3xl">
        <PageHeader title={t("Choisir mon cadeau")} />
        <Notice code={result.ok ? "reward_chosen" : "reward_gone"} />
        {back}
      </div>
    );
  }
  const { reward, items } = result.data;
  const money = (value: string) => t.money(value, reward.currency);

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <PageHeader title={t("Choisir mon cadeau")}>
        <p className="max-w-xl text-white/75">
          {t(
            "Trimestre {0} de {1}, classe {2}. Choisissez avant le {3} : sans réponse, l’argent est ajouté à vos gains.",
            ...quarterOf(reward.start),
            reward.class_name,
            t.day(reward.choose_by),
          )}
        </p>
      </PageHeader>
      <p>{back}</p>
      <Notice code={m} />

      <section aria-labelledby="argent" className="card flex flex-wrap items-center gap-5 p-6">
        <div className="min-w-0 flex-1 basis-56">
          <h2 id="argent" className="titre-section">
            {t("{0} en argent", money(reward.cash))}
          </h2>
          <p className="mt-1 text-sm text-muted">{t("Ajoutés à vos prochains gains.")}</p>
        </div>
        <form action={chooseReward}>
          <input type="hidden" name="reward_id" value={reward.id} />
          <ConfirmButton
            title={t("Prendre l’argent ?")}
            detail={t("{0} seront ajoutés à vos gains. Ce choix est définitif.", money(reward.cash))}
            className="btn btn-primary"
          >
            {t("Prendre l’argent")}
          </ConfirmButton>
        </form>
      </section>

      <section aria-labelledby="articles" className="card p-6">
        <h2 id="articles" className="titre-section">
          {t("Ou jusqu’à {0} d’articles", money(reward.articles))}
        </h2>
        <p className="mb-5 mt-1 text-sm text-muted">
          {t("La boutique paie la livraison et vous écrit pour l’adresse.")}
        </p>
        {items.length === 0 ? (
          <p>
            {t("Aucun article ne correspond à ce montant pour le moment. Vous pouvez prendre l’argent.")}
          </p>
        ) : (
          <GiftPicker reward={reward} items={items} />
        )}
      </section>
    </div>
  );
}
