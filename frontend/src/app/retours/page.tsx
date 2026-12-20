import Link from "@/components/ui/link";

import { Fact, LegalPage } from "@/components/legal/legal-page";
import { COMPANY, COMPANY_EN } from "@/lib/company";
import { getT, titled } from "@/lib/i18n/server";

export const generateMetadata = titled("Retours et remboursements");

export default async function ReturnsPage() {
  const t = await getT();
  if (t.locale === "en") {
    return (
      <LegalPage
        path="/retours"
        title="Returns and refunds"
        intro="What to do if an item arrives damaged, does not match, or does not arrive."
        draft
        sections={[
          [
            "Making a request",
            <ul key="f">
              <li>
                Open{" "}
                <Link href="/compte/commandes" className="lien">
                  My orders
                </Link>
                , then the order concerned.
              </li>
              <li>Under the item, choose “Report a problem”.</li>
              <li>
                Give the reason: defect, damage in transit, wrong item, parcel not received or change
                of mind.
              </li>
              <li>The answer appears on the order: refund, replacement or refusal.</li>
            </ul>,
          ],
          [
            "Time limits",
            <>
              <p>
                Request the return within <Fact value={COMPANY_EN.returnDays} label="number of" /> days
                of delivery. An accepted refund is made within{" "}
                <Fact value={COMPANY_EN.refundDays} label="number of" /> days.
              </p>
              <p>
                Conditions may vary with the supplier who shipped the item. Your legal rights in case
                of a defect remain.
              </p>
            </>,
          ],
          [
            "Condition of returned items",
            <p key="e">
              For a change of mind: item not worn, not washed, not cut, in its packaging. For hygiene
              reasons, the excluded items are:{" "}
              <Fact value={COMPANY_EN.finalSale} label="list of items not taken back" />. Return
              shipping: <Fact value={COMPANY_EN.returnShipping} label="who pays for it" />.
            </p>,
          ],
        ]}
      />
    );
  }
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
