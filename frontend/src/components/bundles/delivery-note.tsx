/** Says how a bundle arrives. A virtual bundle is never described as one assembled box. */
export function DeliveryNote({
  physical,
  maxParcels,
  className = "",
}: {
  physical: boolean;
  maxParcels: number;
  className?: string;
}) {
  return (
    <p className={`text-sm ${className}`}>
      <strong>{physical ? "Un seul colis, assemblé avant l’envoi." : "Articles non assemblés."}</strong>{" "}
      {physical
        ? "Tous les articles arrivent ensemble."
        : maxParcels > 1
          ? `Ils peuvent arriver en ${maxParcels} colis séparés, à des dates différentes. Chaque colis a son propre suivi, visible dans votre commande.`
          : "Ils sont envoyés sans coffret commun. Le suivi est visible dans votre commande."}
    </p>
  );
}
