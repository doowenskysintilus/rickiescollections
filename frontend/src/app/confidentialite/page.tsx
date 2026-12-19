import type { Metadata } from "next";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY } from "@/lib/company";

export const metadata: Metadata = { title: "Confidentialité" };

export default function PrivacyPage() {
  return (
    <LegalPage
      path="/confidentialite"
      title="Politique de confidentialité"
      intro="Les renseignements que la boutique recueille, pourquoi, et avec qui ils sont partagés."
      draft
      sections={[
        [
          "Ce que nous recueillons",
          <ul key="r">
            <li>
              Compte : prénom, nom, courriel et mot de passe (conservé sous forme chiffrée, jamais
              en clair).
            </li>
            <li>
              Commandes : adresse de livraison, téléphone s’il est donné, articles et montants.
            </li>
            <li>Demandes de retour : le motif et vos précisions.</li>
            <li>
              Recherche par photo : l’image sert à comparer les articles, sur notre serveur. Elle
              n’est ni conservée ni partagée.
            </li>
            <li>Vendeurs : le nom affiché et l’adresse du lien choisis.</li>
            <li>Favoris : les produits que vous gardez, visibles par vous seul.</li>
            <li>
              Avis : la note et le commentaire, publiés avec votre prénom et l’initiale de votre
              nom. L’équipe peut masquer un avis, jamais le modifier.
            </li>
          </ul>,
        ],
        [
          "Avec qui ils sont partagés",
          <ul key="p">
            <li>
              Stripe traite le paiement. Votre numéro de carte ne passe jamais par notre boutique.
            </li>
            <li>
              Le fournisseur qui expédie reçoit le nom, l’adresse et le téléphone nécessaires à la
              livraison.
            </li>
            <li>
              Un vendeur voit le nombre de ventes de son lien et ses commissions, pas votre
              identité.
            </li>
          </ul>,
        ],
        [
          "Témoins (cookies)",
          <>
            <p>La boutique n’utilise ni publicité ni mesure d’audience. Ses témoins servent à :</p>
            <ul>
              <li>garder votre session ouverte (jusqu’à 30 jours) ;</li>
              <li>retrouver votre panier (30 jours) ;</li>
              <li>retenir les parfums que vous comparez (30 jours) ;</li>
              <li>retenir le lien vendeur suivi, pour attribuer la commission (30 jours).</li>
            </ul>
          </>,
        ],
        [
          "Vos droits",
          <p key="d">
            Vous pouvez consulter et corriger votre profil dans votre compte, et demander l’accès à
            vos renseignements ou leur suppression. Responsable :{" "}
            <Fact value={COMPANY.privacyOfficer} label="nom du responsable" />,{" "}
            <Fact value={COMPANY.email} label="courriel" />. Durée de conservation :{" "}
            <Fact value={COMPANY.retention} label="durée de conservation" />.
          </p>,
        ],
      ]}
    />
  );
}
