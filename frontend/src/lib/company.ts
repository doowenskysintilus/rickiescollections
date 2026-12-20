// Facts only the owner knows. Fill them here: every information page reads this file.
// An empty value is shown on the site as « à compléter ».
// TEST VALUES: fictional placeholders (example.com, 555 number). Replace every one before launch,
// then have the texts reviewed by a legal advisor.
export const COMPANY = {
  legalName: "Rickie Collection inc. (test)", // raison sociale
  registration: "NEQ 0000000000 (test)", // numéro d'entreprise (NEQ au Québec)
  address: "123, rue Exemple, Montréal (Québec) H0H 0H0, Canada (test)", // adresse postale
  email: "service@example.com", // courriel du service à la clientèle
  phone: "+1 514 555-0100",
  hours: "du lundi au vendredi, de 9 h à 17 h (heure de l'Est)", // heures de réponse
  privacyOfficer: "Responsable test", // responsable de la protection des renseignements personnels
  returnDays: "14", // jours pour demander un retour
  refundDays: "10", // jours pour rembourser après acceptation
  shippingDelay: "5 à 10 jours ouvrables",
  taxes: "TPS, TVQ ou TVH selon la province au Canada, taxe de vente de l'État aux États-Unis",
  law: "Lois du Québec et du Canada ; tribunaux du district de Montréal (test)",
  finalSale:
    "perruques et mèches portées ou dont l'emballage hygiénique est ouvert, maquillage ouvert, parfums descellés",
  returnShipping: "à la charge du client, sauf article défectueux ou erreur de notre part",
  retention: "7 ans pour les commandes (obligations fiscales) ; le compte, jusqu'à sa suppression",
};

/** The same facts for the English pages: only what is written differently. */
export const COMPANY_EN: typeof COMPANY = {
  ...COMPANY,
  address: "123 Exemple Street, Montréal, Quebec H0H 0H0, Canada (test)",
  hours: "Monday to Friday, 9 a.m. to 5 p.m. (Eastern Time)",
  privacyOfficer: "Test officer",
  shippingDelay: "5 to 10 business days",
  taxes: "GST, QST or HST depending on the province in Canada, state sales tax in the United States",
  law: "Laws of Quebec and Canada; courts of the district of Montreal (test)",
  finalSale:
    "wigs and extensions that were worn or whose hygiene packaging is open, opened makeup, unsealed perfumes",
  returnShipping: "paid by the customer, except for a defective item or an error on our part",
  retention: "7 years for orders (tax obligations); the account, until it is deleted",
};

export const INFO_PAGES = [
  ["/a-propos", "À propos"],
  ["/conditions", "Conditions générales"],
  ["/confidentialite", "Confidentialité"],
  ["/retours", "Retours et remboursements"],
  ["/livraison", "Livraison"],
  ["/contact", "Nous joindre"],
] as const;
