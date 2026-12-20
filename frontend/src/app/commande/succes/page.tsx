import Link from "@/components/ui/link";

import { ChoosePassword } from "@/components/account/choose-password";
import { PageHeader } from "@/components/layout/page-header";
import { getT, go, titled } from "@/lib/i18n/server";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import { readParams, type SearchParams } from "@/lib/params";

export const generateMetadata = titled("Votre paiement");

/** Shows where the order stands; /commande/retour has already checked with Stripe. */
export default async function PaymentResultPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const me = await requireUser();
  const { order } = await readParams(searchParams);
  if (!order) return go("/compte/commandes");
  const number = encodeURIComponent(order);
  const result = await api<{ status: string }>(`/account/orders/${number}`);
  const status = result.ok ? result.data.status : "";
  const [title, detail] =
    status === "PENDING_PAYMENT" || !status
      ? [
          t("Paiement en cours de vérification"),
          t("Vérifiez à nouveau dans un instant. Ne payez pas une seconde fois."),
        ]
      : status === "CANCELLED"
        ? [t("Commande annulée"), t("Aucun paiement n’a été retenu pour cette commande.")]
        : status === "REQUIRES_ATTENTION"
          ? [
              t("Paiement reçu, vérification en cours"),
              t("Nous contrôlons votre commande avant de la préparer."),
            ]
          : [
              t("Merci, votre commande est payée"),
              t("Nous la préparons. Une confirmation part à {0}.", me.email),
            ];

  return (
    <>
      <PageHeader title={title} />
      <div className="card entree mx-auto max-w-xl p-8 text-center">
      <p className="text-muted">{detail}</p>
      <p className="mt-2 text-sm">{t("Commande {0}", order)}</p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        {status === "PENDING_PAYMENT" && (
          <a href={`/commande/retour?order=${number}`} className="btn btn-secondary">
            {t("Vérifier à nouveau")}
          </a>
        )}
        <Link href={`/compte/commandes/${number}`} className="btn btn-primary">
          {t("Voir ma commande")}
        </Link>
        <Link href="/produits" className="btn btn-secondary">
          {t("Continuer mes achats")}
        </Link>
      </div>
      </div>
      {me.guest && status !== "CANCELLED" && (
        <div className="mx-auto mt-5 max-w-xl">
          <ChoosePassword email={me.email} />
        </div>
      )}
    </>
  );
}
