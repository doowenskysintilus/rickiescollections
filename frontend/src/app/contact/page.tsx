import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";

export const generateMetadata = titled("Nous joindre");

export default async function ContactPage() {
  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/contact"
        title="Contact us"
        intro="For a question about an item, an order or your seller link."
        sections={[
          [
            "Contact details",
            <ul key="c">
              <li>Email: <Fact value={COMPANY_EN.email} label="email" /></li>
              <li>Phone: <Fact value={COMPANY_EN.phone} label="phone" /></li>
              <li>Address: <Fact value={COMPANY_EN.address} label="address" /></li>
              <li>Hours: <Fact value={COMPANY_EN.hours} label="hours" /></li>
            </ul>,
          ],
          [
            "A problem with an order",
            <p key="p">
              The fastest way is to report it from{" "}
              <Link href="/compte/commandes" className="lien">My orders</Link>. See also{" "}
              <Link href="/retours" className="lien">Returns and refunds</Link>.
            </p>,
          ],
        ]}
      />
    );
  }
  return (
    <LegalPage
      path="/contact"
      title="Nous joindre"
      intro="Pour une question sur un article, une commande ou votre lien vendeur."
      sections={[
        [
          "Coordonnées",
          <ul key="c">
            <li>Courriel : <Fact value={COMPANY.email} label="courriel" /></li>
            <li>Téléphone : <Fact value={COMPANY.phone} label="téléphone" /></li>
            <li>Adresse : <Fact value={COMPANY.address} label="adresse" /></li>
            <li>Réponses : <Fact value={COMPANY.hours} label="heures" /></li>
          </ul>,
        ],
        [
          "Un problème avec une commande",
          <p key="p">
            Le plus rapide est de le signaler depuis{" "}
            <Link href="/compte/commandes" className="lien">Mes commandes</Link>. Voir aussi{" "}
            <Link href="/retours" className="lien">Retours et remboursements</Link>.
          </p>,
        ],
      ]}
    />
  );
}
