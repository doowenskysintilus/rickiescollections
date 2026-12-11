// Facts only the owner knows. Fill them here: every information page reads this file.
// An empty value is shown on the site as « à compléter ».
export const COMPANY = {
  legalName: "", // raison sociale
  registration: "", // numéro d'entreprise (NEQ au Québec)
  address: "", // adresse postale
  email: "", // courriel du service à la clientèle
  phone: "",
  hours: "", // heures de réponse
  privacyOfficer: "", // responsable de la protection des renseignements personnels
  returnDays: "", // jours pour demander un retour, ex. "14"
  refundDays: "", // jours pour rembourser après acceptation
  shippingDelay: "", // ex. "5 à 10 jours ouvrables"
};

export const INFO_PAGES = [
  ["/a-propos", "À propos"],
  ["/conditions", "Conditions générales"],
  ["/confidentialite", "Confidentialité"],
  ["/retours", "Retours et remboursements"],
  ["/livraison", "Livraison"],
  ["/contact", "Nous joindre"],
] as const;
