import type { Metadata } from "next";
import Link from "next/link";

import { CollectionForm } from "@/components/admin/collection-form";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { ProductChoice } from "@/types/collections";

export const metadata: Metadata = { title: "Nouvelle collection" };

export default async function NewCollectionPage() {
  await requirePermission("catalog.write");
  const products = await api<{ items: ProductChoice[] }>("/admin/products");
  if (!products.ok) return <Notice code={products.code} />;
  return (
    <>
      <PageHeader title="Nouvelle collection ou nouveau look">
        <Link href="/admin/collections" className="lien inline-block py-1 text-sm">
          Toutes les collections et les looks
        </Link>
      </PageHeader>
      <CollectionForm products={products.data.items} />
    </>
  );
}
