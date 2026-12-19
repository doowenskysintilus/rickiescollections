import type { Metadata } from "next";
import Link from "next/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { title: "Retours et remboursements" };

export default function ReturnsPage() {
  return (
    <LegalPage
      path="/retours"
      title="Retours et remboursements"
      intro="Que faire si un article arrive abîmé, ne correspond pas, ou n’arrive pas."
      draft
      sections={[
        [
          "Faire une demande",
          <ul key="f">
            <li>
              Ouvrez{" "}
              <Link href="/compte/commandes" className="lien">
                Mes commandes
              </Link>
              , puis la commande concernée.
            </li>
            <li>Sous l’article, choisissez « Signaler un problème ».</li>
            <li>
              Indiquez le motif : défaut, dommage au transport, mauvais article, colis non reçu ou
              changement d’avis.
            </li>
            <li>La réponse apparaît sur la commande : remboursement, remplacement ou refus.</li>
          </ul>,
        ],
        [
          "Délais",
          <>
            <p>
              Demandez le retour dans les <Fact value={COMPANY.returnDays} label="nombre de" />{" "}
              jours suivant la livraison. Un remboursement accepté est effectué dans les{" "}
              <Fact value={COMPANY.refundDays} label="nombre de" /> jours.
            </p>
            <p>
              Les conditions peuvent varier selon le fournisseur qui a expédié l’article. Vos droits
              légaux en cas de défaut demeurent.
            </p>
          </>,
        ],
        [
          "État des articles retournés",
          <p key="e">
            Pour un changement d’avis : article non porté, non lavé, non coupé, dans son emballage.
            Pour des raisons d’hygiène, les articles à exclure sont :{" "}
            <Fact value={COMPANY.finalSale} label="liste des articles non repris" />. Frais de
            retour : <Fact value={COMPANY.returnShipping} label="qui les paie" />.
          </p>,
        ],
      ]}
    />
  );
}
