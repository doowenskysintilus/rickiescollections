export const ORDER_STATUS: Record<string, string> = {
  PENDING_PAYMENT: "En attente de paiement",
  PAID: "Payée",
  PROCESSING: "En préparation",
  PARTIALLY_SHIPPED: "Expédiée en partie",
  SHIPPED: "Expédiée",
  DELIVERED: "Livrée",
  CANCELLED: "Annulée",
  REFUNDED: "Remboursée",
  // The customer does not need our supplier troubles spelled out.
  REQUIRES_ATTENTION: "En cours de traitement",
};
