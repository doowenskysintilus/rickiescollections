import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Votre paiement" };

/** Shows where the order stands; /commande/retour has already checked with Stripe. */
export default async function PaymentResultPage({ searchParams }: { searchParams: SearchParams }) {
  await requireUser();
  const { order } = await readParams(searchParams);
  if (!order) redirect("/compte/commandes");
  const number = encodeURIComponent(order);
  const result = await api<{ status: string }>(`/account/orders/${number}`);
  const status = result.ok ? result.data.status : "";
  const [title, detail] =
    status === "PENDING_PAYMENT" || !status
      ? [
          "Paiement en cours de vérification",
          "Vérifiez à nouveau dans un instant. Ne payez pas une seconde fois.",
        ]
      : status === "CANCELLED"
        ? ["Commande annulée", "Aucun paiement n’a été retenu pour cette commande."]
        : status === "REQUIRES_ATTENTION"
          ? [
              "Paiement reçu, vérification en cours",
              "Nous contrôlons votre commande avant de la préparer.",
            ]
          : ["Merci, votre commande est payée", "Nous la préparons."];

  return (
    <>
      <PageHeader title={title} />
      <div className="card entree mx-auto max-w-xl p-8 text-center">
      <p className="text-muted">{detail}</p>
      <p className="mt-2 text-sm">Commande {order}</p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        {status === "PENDING_PAYMENT" && (
          <a href={`/commande/retour?order=${number}`} className="btn btn-secondary">
            Vérifier à nouveau
          </a>
        )}
        <Link href={`/compte/commandes/${number}`} className="btn btn-primary">
          Voir ma commande
        </Link>
        <Link href="/produits" className="btn btn-secondary">
          Continuer mes achats
        </Link>
      </div>
      </div>
    </>
  );
}
