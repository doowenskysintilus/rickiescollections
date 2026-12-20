import { useT } from "#i18n";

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
  const t = useT();
  return (
    <p className={`text-sm ${className}`}>
      <strong>{physical ? t("Un seul colis, assemblé avant l’envoi.") : t("Articles non assemblés.")}</strong>{" "}
      {physical
        ? t("Tous les articles arrivent ensemble.")
        : maxParcels > 1
          ? t("Ils peuvent arriver en {0} colis séparés, à des dates différentes. Chaque colis a son propre suivi, visible dans votre commande.", maxParcels)
          : t("Ils sont envoyés sans coffret commun. Le suivi est visible dans votre commande.")}
    </p>
  );
}
