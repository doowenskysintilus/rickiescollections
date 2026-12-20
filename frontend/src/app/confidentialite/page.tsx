import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";

export const generateMetadata = titled("Confidentialité");

export default async function PrivacyPage() {
  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/confidentialite"
        title="Privacy policy"
        intro="The information the shop collects, why, and who it is shared with."
        draft
        sections={[
          [
            "What we collect",
            <ul key="r">
              <li>
                Account: first name, last name, email and password (stored in encrypted form, never in
                clear text).
              </li>
              <li>
                Orders, with or without an account: email, shipping address, phone number if given,
                items and amounts.
              </li>
              <li>
                Backups: an encrypted copy of all this is kept for 30 days, to repair the shop after a
                failure.
              </li>
              <li>Saved addresses: only those you choose to keep. You can delete them at any time.</li>
              <li>Return requests: the reason and your details.</li>
              <li>
                Photo search: the image is used to compare items, on our server. It is neither kept nor
                shared.
              </li>
              <li>Sellers: the display name and the link address they chose.</li>
              <li>Favorites: the products you keep, visible only to you.</li>
              <li>
                Reviews: the rating and the comment, published with your first name and last initial.
                The team can hide a review, never change it.
              </li>
            </ul>,
          ],
          [
            "Counting visits",
            <p key="m">
              We count the pages viewed, the site visitors come from and the language, without any
              cookie. Your IP address and browser name are used to compute a code that changes every
              day: they are not kept, and we cannot recognize you from one day to the next. Nothing is
              counted if your browser sends “Do Not Track” or “Global Privacy Control”. These counts are
              kept for 400 days at most and are shared with no one.
            </p>,
          ],
          [
            "Who it is shared with",
            <ul key="p">
              <li>Stripe processes the payment. Your card number never goes through our shop.</li>
              <li>
                The supplier who ships receives the name, address and phone number needed for the
                delivery.
              </li>
              <li>
                A seller sees the number of sales made through their link and their commissions, not
                your identity.
              </li>
            </ul>,
          ],
          [
            "Cookies",
            <>
              <p>The shop uses no advertising. Its cookies are used to:</p>
              <ul>
                <li>keep you signed in (up to 30 days);</li>
                <li>find your cart again (30 days);</li>
                <li>remember the items you compare (30 days);</li>
                <li>remember the seller link you followed, to credit the commission (30 days).</li>
              </ul>
            </>,
          ],
          [
            "Your rights",
            <p key="d">
              You can view and correct your profile, and delete your account yourself, in{" "}
              <Link href="/compte" className="lien">your account</Link>. Orders are then kept with their
              shipping address, for our tax obligations. You can also ask for access to your
              information. Person in charge:{" "}
              <Fact value={COMPANY_EN.privacyOfficer} label="name of the person in charge" />,{" "}
              <Fact value={COMPANY_EN.email} label="email" />. Retention period:{" "}
              <Fact value={COMPANY_EN.retention} label="retention period" />.
            </p>,
          ],
        ]}
      />
    );
  }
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
              Commandes, avec ou sans compte : courriel, adresse de livraison, téléphone s’il est
              donné, articles et montants.
            </li>
            <li>
              Sauvegardes : une copie chiffrée de ces données est gardée 30 jours, pour réparer la
              boutique après une panne.
            </li>
            <li>
              Adresses enregistrées : seulement celles que vous choisissez de garder. Vous pouvez les
              supprimer à tout moment.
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
          "Mesure des visites",
          <p key="m">
            Nous comptons les pages vues, le site d’où vient le visiteur et la langue, sans aucun
            témoin. Votre adresse IP et le nom de votre navigateur servent à calculer un code qui
            change chaque jour : ils ne sont pas conservés, et nous ne pouvons pas vous reconnaître
            d’un jour à l’autre. Rien n’est compté si votre navigateur envoie « Do Not Track » ou
            « Global Privacy Control ». Ces comptes sont gardés 400 jours au plus et ne sont
            partagés avec personne.
          </p>,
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
            <p>La boutique n’utilise aucune publicité. Ses témoins servent à :</p>
            <ul>
              <li>garder votre session ouverte (jusqu’à 30 jours) ;</li>
              <li>retrouver votre panier (30 jours) ;</li>
              <li>retenir les articles que vous comparez (30 jours) ;</li>
              <li>retenir le lien vendeur suivi, pour attribuer la commission (30 jours).</li>
            </ul>
          </>,
        ],
        [
          "Vos droits",
          <p key="d">
            Vous pouvez consulter et corriger votre profil, et supprimer vous-même votre compte, dans{" "}
            <Link href="/compte" className="lien">votre compte</Link>. Les commandes sont alors
            conservées avec leur adresse de livraison, pour nos obligations fiscales. Vous pouvez
            aussi demander l’accès à vos renseignements. Responsable :{" "}
            <Fact value={COMPANY.privacyOfficer} label="nom du responsable" />,{" "}
            <Fact value={COMPANY.email} label="courriel" />. Durée de conservation :{" "}
            <Fact value={COMPANY.retention} label="durée de conservation" />.
          </p>,
        ],
      ]}
    />
  );
}
