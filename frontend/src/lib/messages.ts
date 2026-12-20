// API error codes -> text shown to the visitor. Never echo raw URL parameters.
const MESSAGES: Record<string, string> = {
  invalid_credentials: "Courriel ou mot de passe incorrect.",
  email_taken:
    "Ce courriel est déjà utilisé. Si vous avez commandé sans compte, choisissez un mot de passe avec « Mot de passe oublié ».",
  validation_error: "Vérifiez les champs (mot de passe : 12 caractères minimum).",
  invalid_period:
    "Période invalide : la date de début doit précéder la date de fin, sur trois ans au plus.",
  wrong_password: "Le mot de passe actuel est incorrect.",
  insufficient_stock: "La quantité demandée n'est pas disponible.",
  resource_not_found: "Cet article n'est plus disponible.",
  collection_empty:
    "Publication impossible : aucun de ses articles n’est publié. Publiez au moins un article, puis réessayez.",
  slug_taken: "Cette adresse web est déjà utilisée par une autre collection. Choisissez-en une autre.",
  invalid_sale_price:
    "Rabais invalide : saisissez un pourcentage entre 0 et 100, qui laisse un prix d’au moins 0,01.",
  sale_below_margin:
    "Rabais refusé : il ne vous laisserait pas la marge minimale après le fournisseur, les frais de paiement et la commission du vendeur. Restez sous le maximum indiqué.",
  self_lockout: "Vous ne pouvez pas retirer votre propre accès administrateur.",
  too_many_requests: "Trop de tentatives. Réessayez dans une minute.",
  seller_exists: "Ce compte est déjà vendeur.",
  seller_slug_taken: "Ce nom de lien n’est pas disponible. Choisissez-en un autre.",
  invalid_seller:
    "Vérifiez les noms : le lien accepte 3 à 40 lettres minuscules, chiffres et tirets.",
  invalid_quarter: "Ce trimestre n’existe pas. Choisissez-en un dans la liste.",
  reward_not_open:
    "Trop tôt : attendez 15 jours après la fin du trimestre, le temps de recevoir les retours.",
  reward_exists: "Ce vendeur a déjà un cadeau pour ce trimestre.",
  reward_not_eligible: "Ce vendeur n’a pas gagné de cadeau pour ce trimestre.",
  reward_delivered: "Ce cadeau est déjà remis : il ne peut plus être retiré.",
  reward_waiting: "Le vendeur n’a pas encore choisi. Attendez sa réponse ou la date limite.",
  reward_chosen: "Votre choix est déjà enregistré.",
  reward_gone: "Ce cadeau n’est pas disponible.",
  reward_expired: "Le délai pour choisir est passé : l’argent est ajouté à vos gains.",
  reward_article: "Un des articles n’est plus proposé. Choisissez-en un autre.",
  reward_too_dear: "Ces articles dépassent la valeur de votre cadeau. Retirez-en un.",
  reward_saved: "Votre choix est enregistré. La boutique s’occupe de la suite.",
  seller_suspended: "Votre lien vendeur est suspendu. Écrivez-nous pour en savoir plus.",
  unknown_class: "Cette classe n’existe plus. Rechargez la page, puis réessayez.",
  invalid_classes:
    "Vérifiez les classes : la première commence à 0, chacune demande plus de commandes et de ventes que la précédente, sans commission plus basse, et le cadeau maximum n’est pas sous le minimum.",
  invalid_settings:
    "Vérifiez les valeurs : frais sous 20 %, marge sous 90 %, montants positifs et au moins un moyen de paiement.",
  missing_credentials: "Enregistrez les identifiants avant d’activer ce fournisseur.",
  supplier_error: "Le fournisseur n’a pas répondu correctement. Consultez le journal.",
  supplier_disabled: "Activez d’abord le fournisseur.",
  already_imported: "Ce modèle est déjà dans le catalogue.",
  link_unreadable:
    "Impossible de lire cette page : le site refuse la lecture automatique ou ne publie pas les informations du produit. Remplissez le formulaire à la main.",
  price_required:
    "Le fournisseur ne donne pas de coût pour ce modèle : saisissez un prix de vente.",
  exchange_rate_missing:
    "Aucun taux de change enregistré pour la devise du fournisseur : ajoutez-le dans Prix, ou saisissez un prix.",
  evidence_missing: "Il manque une preuve pour valider cet article (voir les éléments manquants).",
  destination_not_served: "Le fournisseur ne livre pas l’un des pays cochés.",
  review_not_verified:
    "Seul un client dont la commande de ce produit a été livrée peut donner un avis.",
  destination_not_supported:
    "Un article de votre panier ne peut pas être livré à cette adresse (pays ou province). Retirez-le ou changez d’adresse.",
  shipping_review_incomplete:
    "Pour approuver, il faut la preuve écrite, la classe de transport, la réponse sur l’alcool, la fiche de sécurité, les transporteurs et les pays (et une restriction si l’approbation est restreinte).",
  no_shipping_rates: "Ce fournisseur ne publie pas de frais de port.",
  payment_not_confirmed: "Aucun paiement confirmé pour cette commande.",
  invalid_status: "Action impossible dans l’état actuel de la commande.",
  manual_reconciliation: "Vérifiez cette commande directement auprès du fournisseur.",
  already_requested: "Une demande existe déjà pour cet article.",
  already_reviewed: "Cette demande a déjà été traitée.",
  final_sale:
    "Cet article est en vente finale : il est repris seulement s’il est défectueux, abîmé ou si ce n’est pas le bon.",
  no_return_for_reason:
    "Cet article n’est pas repris pour une question de taille, de couleur ou un changement d’avis. Un défaut reste toujours pris en charge.",
  return_window_over:
    "Le délai de retour pour la taille, la couleur ou un changement d’avis est passé. Un défaut reste toujours pris en charge.",
  exchange_not_offered: "Cet article n’est pas échangé : demandez plutôt un retour.",
  invalid_exchange: "Choisissez une autre taille ou couleur du même article.",
  not_approved: "Seul un retour accepté peut avoir un colis retour.",
  no_payment: "Aucun paiement Stripe à rembourser pour cette commande : remboursez à la main.",
  refund_too_large: "Ce remboursement dépasserait le montant payé.",
  not_returnable: "Cette commande ne peut pas faire l’objet d’un retour.",
  conflict: "Cette valeur existe déjà (adresse web ou référence en double).",
  unsupported_media: "Format refusé. Utilisez JPEG, PNG, WebP, MP4 ou WebM.",
  file_too_large: "Fichier trop lourd : 8 Mo par photo, 50 Mo par vidéo.",
  too_many_media: "Un produit accepte 20 fichiers au maximum.",
  no_file: "Choisissez au moins un fichier.",
  no_product_ids: "Saisissez au moins un identifiant de produit Syncee.",
  too_many_product_ids: "250 identifiants au plus par envoi.",
  invalid_product_ids: "Identifiant refusé : lettres, chiffres, tirets et soulignés seulement.",
  price_file_too_large: "Fichier trop lourd : 5 Mo au plus.",
  file_empty: "Ce fichier ne contient aucun article.",
  file_too_long: "Ce fichier dépasse 20 000 lignes : découpez-le.",
  file_unreadable:
    "Fichier illisible. Depuis Excel, choisissez « Enregistrer sous » puis « CSV UTF-8 ».",
  columns_missing:
    "Colonnes non reconnues : il faut une référence (sku ou ean), puis un coût, un stock ou les deux.",
  file_refused:
    "Rien n’a été enregistré : corrigez les lignes ci-dessous, puis renvoyez le fichier.",
  english_missing:
    "Publication impossible : écrivez le nom et la description en français et en anglais.",
  publication_blocked: "Il manque des éléments avant la mise en vente.",
  invalid_variant:
    "Modèle non enregistré. Le code-barres compte 8, 12, 13 ou 14 chiffres et le dernier doit être exact ; la longueur est en pouces entiers (1 à 60), le volume en ml, le poids en grammes, les dimensions en millimètres entiers.",
  no_combination: "Cochez au moins une combinaison à créer.",
  not_a_fragrance: "Cet article n’est pas un parfum.",
  not_fashion: "Cet article n’est pas un article de mode.",
  invalid_size_guide:
    "Vérifiez le guide : une marque, une catégorie, la source, au moins une taille, chaque taille une seule fois, des mesures en centimètres et le conseil dans les deux langues.",
  size_without_name: "Une ligne a des mesures mais pas de taille : donnez sa taille ou videz-la.",
  bag_fields: "La fermeture, les compartiments et la bandoulière ne concernent que les sacs.",
  invalid_fashion:
    "Vérifiez la fiche : indiquez la source dès qu’une matière ou une origine est donnée, et des parts qui font 100 % pour chaque partie.",
  invalid_supplier:
    "Fiche non enregistrée. Vérifiez les adresses web (https://…), les codes de pays à deux lettres et la date ; un statut « Vérifié » exige une preuve.",
  api_docs_required:
    "Une API n’est disponible qu’avec l’adresse de sa documentation officielle : ajoutez-la à la fiche.",
  supplier_blocked: "Ce fournisseur est inactif ou refusé : changez d’abord son statut.",
  invalid_brand: "Vérifiez la marque : une autorisation vérifiée exige un justificatif.",
  brand_supplier_required: "Choisissez le fournisseur qui distribue cette marque.",
  authorization_expired: "Cette date est déjà passée.",
  last_variant: "Un article garde au moins un modèle.",
  synced_stock: "Ce stock vient du fournisseur et ne peut pas être modifié ici.",
  payment_unavailable: "Le paiement n’est pas encore configuré.",
  payment_error: "Le service de paiement ne répond pas. Aucun montant n’a été prélevé.",
  payment_cancelled: "Paiement interrompu. Votre panier est conservé.",
  checkout_in_progress: "Un paiement est déjà en préparation. Réessayez dans deux minutes.",
  empty_cart: "Votre panier est vide.",
  bundle_incomplete: "Cet ensemble ne peut pas encore être vendu : voir les points à régler.",
  bundle_unavailable:
    "Un ensemble de votre panier ne peut plus être préparé comme prévu. Retirez-le ou modifiez-le.",
  invalid_bundle_choice: "Choisissez un article pour chaque emplacement.",
  card_required: "Ajoutez une carte pour y écrire un message.",
  invalid_packaging:
    "Vérifiez l’emballage : preuve écrite pour « Confirmé », page du fournisseur pour « Annoncé », date passée.",
  rate_jump:
    "Taux refusé : il s’écarte de plus de 20 % du précédent. Vérifiez la virgule, puis cochez la confirmation si le chiffre est juste.",
  invalid_rate: "Taux invalide : saisissez un nombre positif, par exemple 1,3850.",
  rates_are_manual: "Aucune source automatique n’est configurée : saisissez les taux.",
  rate_source_unavailable:
    "La Banque du Canada n’a pas répondu. Les taux enregistrés restent en vigueur ; réessayez plus tard.",
  invalid_margin: "La marge visée doit être comprise entre 1 et 80 %.",
  invalid_category: "Choisissez une catégorie.",
  invalid_return_terms:
    "Le délai doit être compris entre 0 et 365 jours, et les conditions écrites en français et en anglais.",
  invalid_quote:
    "Vérifiez les montants (nombres positifs) et les pourcentages (marge et taxes sous 100 %).",
  nothing_picked: "Cochez au moins un article.",
  guest_known:
    "Cette adresse a déjà servi ici. Connectez-vous ; si vous n’avez pas encore de mot de passe, choisissez-en un avec « Mot de passe oublié ».",
  invalid_email: "Vérifiez votre courriel : il doit ressembler à nom@exemple.com.",
  payout_too_large: "Ce montant dépasse ce qui reste à verser à ce vendeur.",
  invalid_payout: "Vérifiez le versement : un montant positif et une date déjà passée.",
  reward_paid: "L’argent de ce cadeau est déjà versé : il ne peut plus être retiré.",
  account_locked:
    "Trop d’essais manqués : ce compte est bloqué 15 minutes. Attendez, ou réinitialisez votre mot de passe.",
  invalid_code:
    "Ce code n’est pas valable. Attendez le code suivant dans votre application, puis saisissez-le.",
  invalid_token: "Ce lien n’est plus valable : il a expiré ou a déjà servi. Demandez-en un nouveau.",
  mfa_setup_required:
    "L’administration demande la connexion en deux étapes. Activez-la ici, puis reconnectez-vous avec un code.",
  mfa_enabled: "La connexion en deux étapes est déjà activée.",
  mfa_disabled: "La connexion en deux étapes est déjà désactivée.",
  mfa_staff: "Un compte de l’équipe doit garder la connexion en deux étapes.",
  invalid_address:
    "Vérifiez l’adresse : nom, rue, ville, province ou État et code postal sont nécessaires.",
  account_staff:
    "Ce compte fait partie de l’équipe : un administrateur doit d’abord retirer son accès.",
  account_in_use:
    "Une commande ou un retour est encore en cours. Réessayez quand tout sera terminé.",
  account_seller:
    "Votre lien vendeur a rapporté des commissions : écrivez-nous pour les régler avant la suppression.",
  account_deleted: "Votre compte est supprimé. Vos renseignements personnels ont été effacés.",
  ok: "Enregistré.",
  password_changed: "Mot de passe changé. Connectez-vous avec le nouveau.",
  reset_sent:
    "Si un compte existe à cette adresse, un courriel vient de partir. Son lien est valable une heure ; regardez aussi dans les indésirables.",
  email_sent:
    "Courriel envoyé. Son lien est valable deux jours ; regardez aussi dans les indésirables.",
  email_verified: "Votre adresse est confirmée.",
  mfa_on: "Connexion en deux étapes activée. Connectez-vous avec un code de votre application.",
  mfa_off: "Connexion en deux étapes désactivée. Reconnectez-vous.",
};

const SUCCESS = new Set([
  "ok",
  "reward_saved",
  "account_deleted",
  "password_changed",
  "reset_sent",
  "email_sent",
  "email_verified",
  "mfa_on",
  "mfa_off",
]);

export const isSuccess = (code: string | undefined) => SUCCESS.has(code ?? "");

export function message(code: string | undefined): string | null {
  if (!code) return null;
  return MESSAGES[code] ?? "Une erreur est survenue. Réessayez.";
}
