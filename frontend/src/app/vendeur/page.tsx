import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { Strand } from "@/components/catalog/strand";
import { CopyButton } from "@/components/seller/copy-button";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { becomeSeller } from "@/features/seller/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { STORE_DOMAIN, sellerLink } from "@/lib/seller";
import { api } from "@/services/api";
import { getMe } from "@/services/session";
import { type Reward, quarterOf } from "@/types/rewards";

export const generateMetadata = titled("Devenir vendeur");

interface SellerProfile {
  seller: { slug: string; display_name: string; is_active: boolean } | null;
  commission_percent: string;
  earnings: { currency: string; orders: number; commission: string }[];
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
  ["Calcul sur les articles", "La commission porte sur le prix des articles, sans la livraison."],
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
    "Oui, la boutique fixe un pourcentage commun à tous. Chaque vente garde le taux en vigueur au moment de l’achat.",
  ],
] as const;

const SHARE = [
  "Ajoutez votre lien à la bio de vos réseaux sociaux.",
  "Montrez le produit porté ou utilisé, en photo ou en courte vidéo.",
  "Répondez aux questions sur les longueurs et les textures avant de partager le lien d’un article.",
  "Dites clairement que vous touchez une commission : vos abonnés doivent le savoir.",
] as const;

function Guide() {
  const t = useT();
  return (
    <>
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
  const result = me ? await api<SellerProfile>("/account/seller") : null;
  const profile = result?.ok ? result.data : null;
  const percent = profile && Number(profile.commission_percent).toLocaleString(t.tag);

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
        <section className="card p-6 sm:p-8">
          <h2 className="titre-section">{t("Commission")}</h2>
          <p className="mt-3 font-display text-4xl font-bold">{t("{0} %", percent ?? "")}</p>
          <p className="mt-2 text-muted">{t("Calculée sur chaque commande payée par votre lien.")}</p>
          {profile.earnings.length === 0 ? (
            <p className="mt-4 text-sm text-muted">{t("Aucune vente pour le moment.")}</p>
          ) : (
            <dl className="mt-4 grid gap-3 sm:grid-cols-2">
              {profile.earnings.map((row) => (
                <div key={row.currency} className="rounded-control border border-line p-4">
                  <dt className="text-sm text-muted">
                    {t("{0} vente{1} en {2}", row.orders, row.orders > 1 ? "s" : "", row.currency)}
                  </dt>
                  <dd className="text-2xl font-bold tabular-nums">
                    {row.commission} {row.currency}
                  </dd>
                </div>
              ))}
            </dl>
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
              {profile.rewards.map((reward) => (
                <li key={reward.id} className="flex flex-wrap items-center gap-3 py-4">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="break-words font-semibold">{reward.gift}</p>
                    <p className="text-sm text-muted">
                      {t("Trimestre {0} de {1}", ...quarterOf(reward.start))}
                      {" · "}
                      {t(
                        reward.basis === "REVENUE"
                          ? "n° {0} par chiffre d’affaires"
                          : "n° {0} par nombre de ventes",
                        reward.place,
                      )}
                    </p>
                  </div>
                  <span className={`badge ${reward.delivered ? "badge-succes" : "badge-alerte"}`}>
                    {reward.delivered ? t("Remis") : t("À recevoir")}
                  </span>
                </li>
              ))}
            </ul>
            <p className="text-sm text-muted">
              {t("Bravo ! Nous vous écrivons pour convenir de la remise de chaque cadeau.")}
            </p>
          </section>
        )}
        <Guide />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title={t("Vendez nos produits avec votre propre lien")}>
        <p className="max-w-xl text-white/75">
          {t("Perruques, mèches, soins et bijoux : partagez la boutique, elle s’occupe du stock, du paiement et de la livraison.")}
          {percent && t(" Vous touchez {0} % sur chaque vente passée par votre lien.", percent)}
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
        <Guide />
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
