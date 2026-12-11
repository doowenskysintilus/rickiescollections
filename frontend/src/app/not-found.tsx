import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  return (
    <>
      <PageHeader title="Erreur 404" />
      <EmptyState
        title="Page introuvable"
      detail="Ce produit ou cette page n’existe plus. La boutique, elle, est toujours là."
    >
      <Link href="/produits" className="btn btn-primary">
        Aller à la boutique
      </Link>
      <Link href="/" className="btn btn-secondary">
        Retour à l’accueil
      </Link>
      </EmptyState>
    </>
  );
}
