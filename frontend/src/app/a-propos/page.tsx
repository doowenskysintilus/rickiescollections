import type { Metadata } from "next";
import Link from "next/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { title: "À propos" };

export default function AboutPage() {
  return (
    <LegalPage
      path="/a-propos"
      title="À propos"
      intro="Rickie Collection réunit perruques, mèches, soins capillaires et bijoux pour le Canada et les États-Unis."
      sections={[
        [
          "Ce que nous vendons",
          <>
            <p>
              La boutique propose notre propre marque et des articles de fournisseurs. Certains
              colis partent directement de chez le fournisseur.
            </p>
            <p>
              La matière d’un bijou de fournisseur doit être vérifiée avant sa mise en vente.
            </p>
          </>,
        ],
        [
          "Nos vendeurs",
          <p key="v">
            Toute personne peut <Link href="/vendeur" className="lien">devenir vendeur</Link> et
            partager son lien. Chaque achat payé à partir de ce lien lui rapporte une commission,
            sans coûter davantage à l’acheteur.
          </p>,
        ],
        [
          "L’entreprise",
          <ul key="e">
            <li>Raison sociale : <Fact value={COMPANY.legalName} label="raison sociale" /></li>
            <li>Numéro d’entreprise : <Fact value={COMPANY.registration} label="NEQ" /></li>
            <li>Adresse : <Fact value={COMPANY.address} label="adresse" /></li>
          </ul>,
        ],
      ]}
    />
  );
}
