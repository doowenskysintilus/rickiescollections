import type { SupplierCard } from "@/types/suppliers";

const STATES = {
  IMPLEMENTED: ["Intégration prête", "badge-succes"],
  WAITING_FOR_SUPPLIER_ACCESS: ["En attente du fournisseur", ""],
  MANUAL_ONLY: ["Sans intégration", ""],
  CONNECTED: ["Connexion vérifiée", "badge-succes"],
  FAILED: ["Connexion en échec", "badge-danger"],
  NEVER_TESTED: ["Connexion non testée", ""],
  CONFIGURED: ["Identifiants enregistrés", "badge-succes"],
  MISSING: ["Identifiants manquants", "badge-danger"],
} as const;

export function SupplierBadges({ supplier }: { supplier: SupplierCard }) {
  const keys = [supplier.integration, supplier.connection, supplier.credentials] as const;
  return (
    <ul className="flex flex-wrap gap-2">
      <li className={`badge ${supplier.is_active ? "badge-succes" : "badge-danger"}`}>
        {supplier.is_active ? "Activé" : "Désactivé"}
      </li>
      {supplier.mode === "MANUAL_MODE" && <li className="badge">Mode manuel</li>}
      {keys.map(
        (key) =>
          key !== "NOT_APPLICABLE" &&
          // A supplier without an API has no connection to report.
          !(supplier.integration !== "IMPLEMENTED" && key === "NEVER_TESTED") && (
            <li key={key} className={`badge ${STATES[key][1]}`}>
              {STATES[key][0]}
            </li>
          ),
      )}
    </ul>
  );
}
