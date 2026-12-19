import type { Metadata } from "next";
import Link from "next/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { title: "Conditions générales" };

export default function TermsPage() {
  return (
    <LegalPage
      path="/conditions"
      title="Conditions générales de vente"
      intro="Les règles qui s’appliquent quand vous créez un compte, commandez ou vendez avec nous."
      draft
      sections={[
        [
          "Qui vend",
          <p key="q">
            Le vendeur est <Fact value={COMPANY.legalName} label="raison sociale" />,{" "}
            <Fact value={COMPANY.address} label="adresse" />. Les personnes qui partagent un lien
            vendeur recommandent la boutique : elles ne sont pas parties à la vente.
          </p>,
        ],
        [
          "Compte",
          <p key="c">
            Un compte est nécessaire pour commander. Gardez votre mot de passe secret et indiquez
            des renseignements exacts.
          </p>,
        ],
        [
          "Prix et paiement",
          <>
            <p>
              Les prix sont affichés en dollars canadiens ou américains. Les frais de livraison sont
              ajoutés avant le paiement. Taxes :{" "}
              <Fact value={COMPANY.taxes} label="taxes appliquées" />.
            </p>
            <p>
              Le paiement se fait sur la page sécurisée de Stripe. La commande est confirmée
              seulement quand le paiement est accepté. Le stock est réservé pendant le paiement,
              puis libéré si celui-ci n’aboutit pas.
            </p>
          </>,
        ],
        [
          "Livraison et retours",
          <p key="l">
            Voir la page{" "}
            <Link href="/livraison" className="lien">
              Livraison
            </Link>{" "}
            et la politique de{" "}
            <Link href="/retours" className="lien">
              retours et remboursements
            </Link>
            .
          </p>,
        ],
        [
          "Commission des vendeurs",
          <ul key="co">
            <li>
              Chaque commande payée à partir du lien d’un vendeur lui rapporte une commission.
            </li>
            <li>
              Le lien est retenu 30 jours ; si vous suivez plusieurs liens, le dernier compte.
            </li>
            <li>Un vendeur ne touche rien sur ses propres commandes.</li>
            <li>
              La commission porte sur les articles, sans la livraison. Son taux est le même pour
              tous.
            </li>
            <li>
              Elle ne change pas le prix payé. La boutique la verse au vendeur ; le versement n’est
              pas automatique.
            </li>
          </ul>,
        ],
        [
          "Droit applicable",
          <p key="d">
            <Fact value={COMPANY.law} label="droit applicable et tribunal compétent" />. Rien dans
            ces conditions ne retire les droits que la loi sur la protection du consommateur vous
            accorde.
          </p>,
        ],
      ]}
    />
  );
}
