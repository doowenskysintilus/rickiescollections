import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";
import { api } from "@/services/api";

export const generateMetadata = titled("Livraison");

export default async function ShippingPage() {
  // The fee shown is the one the checkout charges.
  const config = await api<{ shipping: Record<"CAD" | "USD", string> }>("/checkout/config");

  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/livraison"
        title="Shipping"
        intro="We ship to Canada and the United States."
        draft
        sections={[
          [
            "Fees",
            <p key="f">
              {config.ok
                ? `Flat fee per order: ${t.money(config.data.shipping.CAD, "CAD")} or ${t.money(config.data.shipping.USD, "USD")}.`
                : "The fees are shown before payment."}
            </p>,
          ],
          [
            "Delivery times",
            <p key="d">
              Usual time: <Fact value={COMPANY_EN.shippingDelay} label="delivery time" />. An order of
              several items may arrive in several parcels.
            </p>,
          ],
          [
            "Tracking",
            <p key="s">
              The carrier and the tracking number appear in{" "}
              <Link href="/compte/commandes" className="lien">
                My orders
              </Link>{" "}
              as soon as the parcel ships, with its history. You also receive an email, in French and
              English, when a parcel leaves and when it is delivered.
            </p>,
          ],
        ]}
      />
    );
  }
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
              ? `Frais fixes par commande : ${t.money(config.data.shipping.CAD, "CAD")} ou ${t.money(config.data.shipping.USD, "USD")}.`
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
