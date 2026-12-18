import { VERIFICATION, type SupplierCard } from "@/types/suppliers";

const STATES = {
  // Integration state: never further than what a real call has proven.
  WAITING_FOR_ACCESS: ["En attente d’accès", ""],
  WAITING_FOR_DOCUMENTATION: ["En attente de documentation", ""],
  TESTED: ["Testé", "badge-succes"],
  ACTIVE: ["Intégration active", "badge-succes"],
  MANUAL_MODE: ["Sans intégration", ""],
  DISABLED: ["Intégration testée, fournisseur désactivé", ""],
  CONNECTED: ["Connexion vérifiée", "badge-succes"],
  FAILED: ["Connexion en échec", "badge-danger"],
  NEVER_TESTED: ["Connexion non testée", ""],
  CONFIGURED: ["Identifiants enregistrés", "badge-succes"],
  MISSING: ["Identifiants manquants", "badge-danger"],
} as const;

export function SupplierBadges({ supplier }: { supplier: SupplierCard }) {
  // CONFIGURED and CONNECTED are already said by the credentials and connection badges.
  const state = ["CONFIGURED", "CONNECTED"].includes(supplier.state) ? null : supplier.state;
  const keys = [state, supplier.connection, supplier.credentials] as const;
  return (
    <ul className="flex flex-wrap gap-2">
      <li className={`badge ${supplier.is_active ? "badge-succes" : "badge-danger"}`}>
        {supplier.is_active ? "Activé" : "Désactivé"}
      </li>
      <li className={`badge ${VERIFICATION[supplier.verification][1]}`}>
        {VERIFICATION[supplier.verification][0]}
      </li>
      {supplier.mode === "MANUAL_MODE" && <li className="badge">Mode manuel</li>}
      {supplier.cosmetics && <li className="badge">Cosmétiques</li>}
      {keys.map(
        (key) =>
          key &&
          key !== "NOT_APPLICABLE" &&
          // A supplier without an API has no connection to report.
          !(supplier.integration !== "IMPLEMENTED" && key === "NEVER_TESTED") && (
            <li key={key} className={`badge ${STATES[key as keyof typeof STATES][1]}`}>
              {STATES[key as keyof typeof STATES][0]}
            </li>
          ),
      )}
    </ul>
  );
}
