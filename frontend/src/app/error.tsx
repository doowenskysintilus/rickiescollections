"use client";

import { useT } from "#i18n";
import { EmptyState } from "@/components/ui/empty-state";

export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  const t = useT();
  return (
    <EmptyState
      title={t("La page n’a pas pu s’afficher")}
      detail={t("Le service ne répond pas pour le moment. Réessayez dans quelques instants.")}
    >
      <button type="button" className="btn btn-primary" onClick={retry}>
        {t("Réessayer")}
      </button>
    </EmptyState>
  );
}
