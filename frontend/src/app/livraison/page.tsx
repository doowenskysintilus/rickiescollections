import type { Metadata } from "next";
import Link from "next/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";
import { formatMoney } from "@/lib/format";
import { api } from "@/services/api";

export const metadata: Metadata = { title: "Livraison" };

export default async function ShippingPage() {
  // The fee shown is the one the checkout charges.
  const config = await api<{ shipping: Record<"CAD" | "USD", string> }>("/checkout/config");

  return (
    <LegalPage
      path="/livraison"
      title="Livraison"
      intro="Nous livrons au Canada et aux États-Unis."
      draft
      sections={[
        [
          "Frais",
          <p key="f">
            {config.ok
              ? `Frais fixes par commande : ${formatMoney(config.data.shipping.CAD, "CAD")} ou ${formatMoney(config.data.shipping.USD, "USD")}.`
              : "Les frais sont indiqués avant le paiement."}
          </p>,
        ],
        [
          "Délais",
          <p key="d">
            Délai habituel : <Fact value={COMPANY.shippingDelay} label="délai de livraison" />. Une
            commande de plusieurs articles peut arriver en plusieurs colis.
          </p>,
        ],
        [
          "Suivi",
          <p key="s">
            Le transporteur et le numéro de suivi apparaissent dans{" "}
            <Link href="/compte/commandes" className="lien">
              Mes commandes
            </Link>{" "}
            dès l’expédition, avec l’historique du colis. Vous recevez aussi un courriel, en
            français et en anglais, quand un colis part et quand il est livré.
          </p>,
        ],
      ]}
    />
  );
}
