"use client";

import { EmptyState } from "@/components/ui/empty-state";

export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <EmptyState
      title="La page n’a pas pu s’afficher"
      detail="Le service ne répond pas pour le moment. Réessayez dans quelques instants."
    >
      <button type="button" className="btn btn-primary" onClick={retry}>
        Réessayer
      </button>
    </EmptyState>
  );
}
