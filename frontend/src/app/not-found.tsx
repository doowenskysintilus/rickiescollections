import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export default function NotFound() {
  const t = useT();
  return (
    <>
      <PageHeader title={t("Erreur 404")} />
      <EmptyState
        title={t("Page introuvable")}
      detail={t("Ce produit ou cette page n’existe plus. La boutique, elle, est toujours là.")}
    >
      <Link href="/produits" className="btn btn-primary">
        {t("Aller à la boutique")}
      </Link>
      <Link href="/" className="btn btn-secondary">
        {t("Retour à l’accueil")}
      </Link>
      </EmptyState>
    </>
  );
}
