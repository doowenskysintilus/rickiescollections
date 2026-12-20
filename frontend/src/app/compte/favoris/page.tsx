import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { ProductCard } from "@/components/catalog/ProductCard";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { toggleFavorite } from "@/features/catalog/shopper-actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import type { Product } from "@/types/catalog";

export const generateMetadata = titled("Mes favoris");

export default async function FavoritesPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  await requireUser();
  const currency = toCurrency((await readParams(searchParams)).currency);
  const result = await api<{ items: Product[] }>(`/account/favorites?currency=${currency}`);
  if (!result.ok) return <Notice code={result.code} />;
  const items = result.data.items;

  return (
    <>
      <PageHeader title={t("Mes favoris")} count={items.length} />
      {items.length === 0 ? (
        <EmptyState
          title={t("Aucun favori pour l’instant")}
          detail={t("Sur la fiche d’un produit, choisissez « Ajouter aux favoris » pour le retrouver ici.")}
        >
          <Link href="/produits" className="btn btn-primary">
            {t("Voir la boutique")}
          </Link>
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
          {items.map((product) => (
            <li key={product.id} className="flex flex-col gap-2">
              <ProductCard product={product} currency={currency} />
              <form action={toggleFavorite}>
                <input type="hidden" name="product_id" value={product.id} />
                <input type="hidden" name="on" value="1" />
                <input type="hidden" name="back" value="/compte/favoris" />
                <SubmitButton className="btn btn-secondary btn-sm w-full">{t("Retirer")}</SubmitButton>
              </form>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
