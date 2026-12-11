import type { Metadata } from "next";
import Link from "next/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { title: "Nous joindre" };

export default function ContactPage() {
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
