import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";

export const generateMetadata = titled("Conditions générales");

export default async function TermsPage() {
  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/conditions"
        title="Terms and conditions of sale"
        intro="The rules that apply when you create an account, order or sell with us."
        draft
        sections={[
          [
            "Who sells",
            <p key="q">
              The seller is <Fact value={COMPANY_EN.legalName} label="legal name" />,{" "}
              <Fact value={COMPANY_EN.address} label="address" />. People who share a seller link
              recommend the shop: they are not party to the sale.
            </p>,
          ],
          [
            "Account",
            <p key="c">
              You can order with or without an account. Provide accurate information and, if you
              have an account, keep your password secret.
            </p>,
          ],
          [
            "Prices and payment",
            <>
              <p>
                Prices are shown in Canadian or US dollars. Shipping fees are added before payment.
                Taxes: <Fact value={COMPANY_EN.taxes} label="taxes applied" />.
              </p>
              <p>
                Payment takes place on Stripe’s secure page. The order is confirmed only when the
                payment is accepted. Stock is reserved during payment, then released if it does not go
                through.
              </p>
            </>,
          ],
          [
            "Shipping and returns",
            <p key="l">
              See the{" "}
              <Link href="/livraison" className="lien">
                Shipping
              </Link>{" "}
              page and the{" "}
              <Link href="/retours" className="lien">
                returns and refunds
              </Link>{" "}
              policy.
            </p>,
          ],
          [
            "Seller commissions",
            <ul key="co">
              <li>Each order paid through a seller’s link earns them a commission.</li>
              <li>The link is kept for 30 days; if you follow several links, the last one counts.</li>
              <li>A seller earns nothing on their own orders.</li>
              <li>
                The commission applies to the items, without shipping. Its rate depends on the
                seller’s class and can be lower on some items. A refund takes it back.
              </li>
              <li>
                It does not change the price paid. The shop pays it to the seller; the payout is not
                automatic.
              </li>
            </ul>,
          ],
          [
            "Governing law",
            <p key="d">
              <Fact value={COMPANY_EN.law} label="governing law and competent court" />. Nothing in
              these terms removes the rights that consumer protection law gives you.
            </p>,
          ],
        ]}
      />
    );
  }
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
            Vous pouvez commander avec ou sans compte. Indiquez des renseignements exacts et, si
            vous avez un compte, gardez votre mot de passe secret.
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
              La commission porte sur les articles, sans la livraison. Son taux dépend de la classe
              du vendeur et peut être réduit sur certains articles. Un remboursement la retire.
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
