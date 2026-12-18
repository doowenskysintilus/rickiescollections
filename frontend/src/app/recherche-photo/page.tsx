import type { Metadata } from "next";

import { PhotoSearch } from "@/components/catalog/photo-search";
import { PageHeader } from "@/components/layout/page-header";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";

export const metadata: Metadata = {
  title: "Recherche par photo",
  description: "Retrouvez un article de la boutique à partir d’une photo.",
};

export default async function PhotoSearchPage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  return (
    <>
      <PageHeader title="Recherche par photo">
        <p className="max-w-prose text-muted">
          Un bijou ou une coiffure vous plaît ? Montrez-nous une photo, nous cherchons ce qui lui
          ressemble dans la boutique.
        </p>
      </PageHeader>
      <PhotoSearch currency={currency} />
    </>
  );
}
