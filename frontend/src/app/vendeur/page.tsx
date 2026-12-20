import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { Strand } from "@/components/catalog/strand";
import { ClassTable } from "@/components/seller/class-table";
import { CopyButton } from "@/components/seller/copy-button";
import { StandingCard } from "@/components/seller/standing";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { becomeSeller } from "@/features/seller/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { STORE_DOMAIN, sellerLink } from "@/lib/seller";
import { api } from "@/services/api";
import { getMe } from "@/services/session";
import { type Earnings, type Payout, type CurrentRules, type Reward, type Standing, quarterOf } from "@/types/rewards";

export const generateMetadata = titled("Devenir vendeur");

interface SellerProfile {
  seller: { slug: string; display_name: string; is_active: boolean } | null;
  earnings: Earnings[];
  payouts: Payout[];
  standing: Standing | null;
  rewards: Reward[];
}

const STEPS = [
  ["Créez votre lien", "Choisissez le nom de votre adresse personnelle."],
  ["Partagez-le", "La boutique complète s’affiche sous votre nom."],
  ["Gagnez sur chaque vente", "Une commission pour chaque commande passée par votre lien."],
] as const;

const RULES = [
  [
    "Un lien à votre nom",
    "Vos clients voient la boutique complète, avec la mention « Boutique recommandée par » suivie de votre nom.",
  ],
  [
    "Mémorisé 30 jours",
    "Un client qui passe par votre lien reste rattaché à vous pendant 30 jours. S’il visite ensuite le lien d’un autre vendeur, c’est le dernier qui compte.",
  ],
  [
    "Seules les ventes payées comptent",
    "Un panier abandonné ou un paiement refusé ne donne pas de commission.",
  ],
  [
    "Calcul sur les articles",
    "Le pourcentage de votre classe porte sur le prix de chaque article, sans la livraison. Il peut être réduit sur un article qui laisse peu à la boutique : vous voyez le montant exact de chaque vente.",
  ],
  [
    "Remboursements",
    "Si un client est remboursé, la commission de cet article est retirée.",
  ],
  ["Pas sur vos propres achats", "Une commande passée avec votre compte ne vous rapporte rien."],
  [
    "Versement",
    "La commission est calculée automatiquement et versée par la boutique. Le versement n’est pas automatique.",
  ],
] as const;

const FAQ = [
  [
    "Est-ce que je dois acheter du stock ?",
    "Non. Vous ne vendez que les produits de la boutique, qui s’occupe de l’expédition.",
  ],
  ["Qui peut devenir vendeur ?", "Toute personne qui a un compte. Un seul lien par compte."],
  [
    "Puis-je changer le nom de mon lien ?",
    "Non, il est définitif : choisissez-le bien. La boutique garde certains noms réservés.",
  ],
  [
    "Puis-je fixer mes prix ?",
    "Non. Les prix et les promotions sont les mêmes que dans la boutique.",
  ],
  [
    "Où suivre mes gains ?",
    "Dans « Mes ventes », une fois connecté : vos gains, vos ventes par produit et leur évolution sur la période de votre choix.",
  ],
  [
    "La commission peut-elle changer ?",
    "Oui, elle suit votre classe. Chaque vente garde le taux en vigueur au moment de l’achat. Si la boutique modifie les classes, c’est à partir du trimestre suivant.",
  ],
] as const;

const SHARE = [
  "Ajoutez votre lien à la bio de vos réseaux sociaux.",
  "Montrez le produit porté ou utilisé, en photo ou en courte vidéo.",
  "Répondez aux questions sur les longueurs et les textures avant de partager le lien d’un article.",
  "Dites clairement que vous touchez une commission : vos abonnés doivent le savoir.",
] as const;

function Guide({ rules, current }: { rules: CurrentRules; current?: string }) {
  const t = useT();
  const percent = (value: string) => Number(value).toLocaleString(t.tag);
  const money = (value: string) => t.money(value, rules.currency);
  const gradual = rules.classes.filter((c) => c.gradual).map((c) => c.class_name);
  const caption = t("Minimums par trimestre, commission et cadeau de chaque classe");
  return (
    <>
      <section aria-labelledby="classes" className="space-y-4">
        <h2 id="classes" className="titre-section">
          {t("Les classes")}
        </h2>
        <p className="max-w-prose leading-relaxed">
          {t("Plus vous vendez dans un trimestre, plus votre classe monte, avec sa commission et son cadeau. Il faut atteindre les deux minimums : les commandes et les ventes.")}
        </p>
        <ClassTable rules={rules} current={current} caption={caption} />
        {rules.upcoming && (
          <>
            <h3 className="pt-2 font-semibold">{t("À partir du {0}", t.day(rules.upcoming_on))}</h3>
            <ClassTable rules={rules.upcoming} caption={caption} />
          </>
        )}
        <ul className="max-w-prose list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted">
          <li>
            {t("Vous montez dès que les deux minimums sont atteints. La nouvelle commission vaut pour les ventes suivantes.")}
          </li>
          {gradual.length > 0 && (
            <li>{t("Ces classes s’atteignent une par trimestre : {0}.", gradual.join(", "))}</li>
          )}
          <li>
            {t("Votre classe est vérifiée 15 jours après la fin de chaque trimestre. Si un minimum n’est pas atteint, vous descendez d’une seule classe.")}
          </li>
          <li>
            {t(
              "Au-delà de {0} % de commandes remboursées dans le trimestre, vous ne montez pas.",
              percent(rules.max_refunded),
            )}
          </li>
          <li>
            {t(
              "Le cadeau part du minimum de la classe, plus {0} % des ventes et {1} par article de {2} ou plus au-dessus de ses minimums, sans dépasser le maximum.",
              percent(rules.revenue_bonus),
              money(rules.item_bonus),
              money(rules.item_price),
            )}
          </li>
          <li>
            {t("Vous le prenez en argent ou en articles de la boutique, qui valent alors plus. Sans choix sous 30 jours, il est ajouté à vos gains.")}
          </li>
          <li>
            {t("Montants en dollars canadiens. La livraison, les commandes annulées et les montants remboursés ne comptent pas.")}
          </li>
        </ul>
      </section>
      <section aria-labelledby="regles">
        <h2 id="regles" className="titre-section">
          {t("Comment la commission est comptée")}
        </h2>
        <ul className="mt-4 grid gap-4 sm:grid-cols-2">
          {RULES.map(([title, detail]) => (
            <li key={title} className="card p-5">
              <h3 className="font-semibold">{t(title)}</h3>
              <p className="mt-1 text-sm leading-relaxed text-muted">{t(detail)}</p>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="partage" className="card p-6 sm:p-8">
        <h2 id="partage" className="titre-section">
          {t("Bien partager votre lien")}
        </h2>
        <ul className="mt-4 list-disc space-y-2 pl-5 leading-relaxed">
          {SHARE.map((tip) => (
            <li key={tip}>{t(tip)}</li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="questions">
        <h2 id="questions" className="titre-section">
          {t("Questions fréquentes")}
        </h2>
        <div className="mt-4 space-y-3">
          {FAQ.map(([question, answer]) => (
            <details key={question} className="card px-5 py-4">
              <summary className="font-semibold">{t(question)}</summary>
              <p className="mt-2 text-sm leading-relaxed text-muted">{t(answer)}</p>
            </details>
          ))}
        </div>
      </section>
    </>
  );
}

export default async function SellerPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const [me, { m }] = await Promise.all([getMe(), readParams(searchParams)]);
  const [result, classes] = await Promise.all([
    me ? api<SellerProfile>("/account/seller") : null,
    api<CurrentRules>("/seller-classes"),
  ]);
  const rules = classes.ok ? classes.data : null;
  const profile = result?.ok ? result.data : null;

  if (profile?.seller) {
    const { seller } = profile;
    const link = sellerLink(seller.slug);
    return (
      <div className="cascade mx-auto max-w-3xl space-y-5">
        <PageHeader title={t("Mon espace vendeur")} />
        <Notice code={m} />
        <section className="card p-6 sm:p-8">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="titre-section">{seller.display_name}</h2>
            <span className={`badge ${seller.is_active ? "badge-succes" : "badge-danger"}`}>
              {seller.is_active ? t("Actif") : t("Suspendu")}
            </span>
          </div>
          <p className="mt-4 text-sm text-muted">{t("Votre lien personnel")}</p>
          <p className="mt-1 break-all font-display text-xl font-semibold text-prune">{link}</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <CopyButton value={link} />
            <a href={link} className="btn btn-secondary">
              {t("Voir ma boutique")}
            </a>
          </div>
        </section>
        {profile.standing && rules && (
          <StandingCard standing={profile.standing} rules={rules} />
        )}
        <section className="card p-6 sm:p-8">
          <h2 className="titre-section">{t("Mes gains")}</h2>
          <p className="mt-2 text-muted">
            {t("Calculés sur chaque commande payée par votre lien.")}
          </p>
          {profile.earnings.length === 0 ? (
            <p className="mt-4 text-sm text-muted">{t("Aucune vente pour le moment.")}</p>
          ) : (
            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              {profile.earnings.map((row) => (
                <div key={row.currency} className="rounded-control border border-line p-4">
                  <dt className="text-sm text-muted">
                    {t("{0} vente{1} en {2}", row.orders, row.orders > 1 ? "s" : "", row.currency)}
                  </dt>
                  <dd>
                    <span className="block text-2xl font-bold tabular-nums">
                      {t.money(row.commission, row.currency)}
                    </span>
                    <span className="mt-2 block text-sm text-muted">
                      {Number(row.gifts) > 0 && (
                        <span className="block">
                          {t("Cadeaux en argent : {0}", t.money(row.gifts, row.currency))}
                        </span>
                      )}
                      <span className="block">
                        {t("Déjà versé : {0}", t.money(row.paid, row.currency))}
                      </span>
                    </span>
                    <span className="mt-2 block font-semibold tabular-nums">
                      {Number(row.left) < 0
                        ? t(
                            "Versé en trop : {0}, retiré de vos prochains gains",
                            t.money(row.left.replace("-", ""), row.currency),
                          )
                        : t("Reste à recevoir : {0}", t.money(row.left, row.currency))}
                    </span>
                  </dd>
                </div>
              ))}
            </dl>
          )}
          {profile.payouts.length > 0 && (
            <details className="mt-4 text-sm">
              <summary className="font-semibold">
                {t("Versements reçus ({0})", profile.payouts.length)}
              </summary>
              <ul className="mt-2 space-y-1.5 tabular-nums">
                {profile.payouts.map((payout) => (
                  <li key={payout.id} className="break-words">
                    {t.day(payout.paid_on)}, {t.money(payout.amount, payout.currency)}{" "}
                    {payout.currency}
                    {payout.reference && <span className="text-muted">, {payout.reference}</span>}
                  </li>
                ))}
              </ul>
            </details>
          )}
          <Link href="/vendeur/ventes" className="btn btn-primary mt-5">
            {t("Voir mes ventes et mes gains")}
          </Link>
        </section>
        {profile.rewards.length > 0 && (
          <section aria-labelledby="recompenses" className="card p-6 sm:p-8">
            <h2 id="recompenses" className="titre-section">
              {t("Mes récompenses")}
            </h2>
            <ul className="mt-2 divide-y divide-line">
              {profile.rewards.map((reward) => {
                const money = (value: string) => t.money(value, reward.currency);
                const received = [
                  ...reward.picks.map((pick) => pick.title),
                  ...(Number(reward.cash_due) > 0
                    ? [t("{0} avec vos gains", money(reward.cash_due ?? "0"))]
                    : []),
                ];
                return (
                  <li key={reward.id} className="flex flex-wrap items-center gap-3 py-4">
                    <div className="min-w-0 flex-1 basis-56">
                      <p className="break-words font-semibold">
                        {reward.chosen
                          ? received.join(", ")
                          : t(
                              "{0} en argent ou {1} d’articles",
                              money(reward.cash),
                              money(reward.articles),
                            )}
                      </p>
                      <p className="text-sm text-muted">
                        {t("Trimestre {0} de {1}", ...quarterOf(reward.start))}, {reward.class_name}
                      </p>
                      {!reward.chosen && (
                        <p className="text-sm text-muted">
                          {t("À choisir avant le {0}", t.day(reward.choose_by))}
                        </p>
                      )}
                    </div>
                    {reward.chosen ? (
                      <span
                        className={`badge ${reward.delivered || reward.picks.length === 0 ? "badge-succes" : "badge-alerte"}`}
                      >
                        {reward.picks.length === 0
                          ? t("Ajouté à vos gains")
                          : reward.delivered
                            ? t("Remis")
                            : t("À recevoir")}
                      </span>
                    ) : (
                      <Link href={`/vendeur/cadeau/${reward.id}`} className="btn btn-primary btn-sm">
                        {t("Choisir mon cadeau")}
                      </Link>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        )}
        {rules && <Guide rules={rules} current={profile.standing?.class_name} />}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title={t("Vendez nos produits avec votre propre lien")}>
        <p className="max-w-xl text-white/75">
          {t("Perruques, mèches, soins et bijoux : partagez la boutique, elle s’occupe du stock, du paiement et de la livraison.")}
          {rules &&
            t(
              " Vous touchez de {0} à {1} % par article vendu, selon votre classe.",
              Number(rules.classes[0].commission).toLocaleString(t.tag),
              Number(rules.highest).toLocaleString(t.tag),
            )}
        </p>
        <p>
          <a href="#inscription" className="btn btn-or">
            {t("Créer ma boutique")}
          </a>
        </p>
        <Strand texture="bouclée" draw className="h-14 w-full text-or" />
      </PageHeader>
      <ol className="cascade grid gap-4 sm:grid-cols-3">
        {STEPS.map(([title, detail], index) => (
          <li key={title} className="card p-5">
            <span className="grid size-9 place-items-center rounded-full bg-prune font-bold text-white">
              {index + 1}
            </span>
            <h2 className="mt-4 text-lg font-semibold">{t(title)}</h2>
            <p className="mt-1 text-sm text-muted">{t(detail)}</p>
          </li>
        ))}
      </ol>

      <div className="mt-10 space-y-10">
        {rules && <Guide rules={rules} />}
      </div>

      <section id="inscription" className="card mt-10 p-6 sm:p-8">
        <Notice code={m} />
        {me ? (
          <form action={becomeSeller} className="space-y-4">
            <h2 className="titre-section">{t("Créer ma boutique")}</h2>
            <Field
              label={t("Nom affiché sur votre boutique")}
              name="display_name"
              minLength={2}
              maxLength={100}
              autoComplete="off"
              required
            />
            <Field
              label={t("Nom de votre lien")}
              name="slug"
              minLength={3}
              maxLength={40}
              pattern="[a-z0-9][a-z0-9\-]*[a-z0-9]"
              autoComplete="off"
              spellCheck={false}
              required
              hint={t("Lettres minuscules, chiffres et tirets. Votre adresse : votre-nom.{0}. Il ne pourra plus être changé.", STORE_DOMAIN)}
            />
            <SubmitButton>{t("Devenir vendeur")}</SubmitButton>
          </form>
        ) : (
          <>
            <h2 className="titre-section">{t("Un compte suffit pour commencer")}</h2>
            <div className="mt-4 flex flex-wrap gap-3">
              <Link href="/inscription" className="btn btn-primary">
                {t("Créer un compte")}
              </Link>
              <Link href="/connexion" className="btn btn-secondary">
                {t("Se connecter")}
              </Link>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
