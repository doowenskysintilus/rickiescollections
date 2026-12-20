import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";

export const generateMetadata = titled("À propos");

export default async function AboutPage() {
  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/a-propos"
        title="About us"
        intro="Rickie Collection brings together wigs, hair extensions, hair care and jewelry for Canada and the United States."
        sections={[
          [
            "What we sell",
            <>
              <p>
                The shop offers our own brand and items from suppliers. Some parcels ship directly
                from the supplier.
              </p>
              <p>The material of a supplier’s jewelry must be verified before it goes on sale.</p>
            </>,
          ],
          [
            "Our sellers",
            <p key="v">
              Anyone can <Link href="/vendeur" className="lien">become a seller</Link> and share their
              link. Each paid purchase made from this link earns them a commission, at no extra cost
              to the buyer.
            </p>,
          ],
          [
            "The company",
            <ul key="e">
              <li>Legal name: <Fact value={COMPANY_EN.legalName} label="legal name" /></li>
              <li>Business number: <Fact value={COMPANY_EN.registration} label="NEQ" /></li>
              <li>Address: <Fact value={COMPANY_EN.address} label="address" /></li>
            </ul>,
          ],
        ]}
      />
    );
  }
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
