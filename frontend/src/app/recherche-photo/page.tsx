import type { Metadata } from "next";

import { PhotoSearch } from "@/components/catalog/photo-search";
import { PageHeader } from "@/components/layout/page-header";
import { readParams, toCurrency, type SearchParams } from "@/lib/params";

export const metadata: Metadata = {
  title: "Recherche par photo ou code-barres",
  description:
    "Retrouvez un article de la boutique en scannant son code-barres ou à partir d’une photo.",
};

export default async function PhotoSearchPage({ searchParams }: { searchParams: SearchParams }) {
  const currency = toCurrency((await readParams(searchParams)).currency);
  return (
    <>
      <PageHeader title="Photo ou code-barres">
        <p className="max-w-prose text-muted">
          Scannez le code-barres d’un article avec la caméra, ou montrez-nous une photo : nous
          cherchons ce qui lui ressemble dans la boutique.
        </p>
      </PageHeader>
      <PhotoSearch currency={currency} />
    </>
  );
}
