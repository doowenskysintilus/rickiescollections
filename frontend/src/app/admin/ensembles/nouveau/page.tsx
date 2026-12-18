import type { Metadata } from "next";
import Link from "next/link";

import { BundleForm } from "@/components/admin/bundle-form";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";
import type { BundleChoices } from "@/types/bundles";

export const metadata: Metadata = { title: "Nouvel ensemble" };

export default async function NewBundlePage() {
  await requirePermission("catalog.write");
  const choices = await api<BundleChoices>("/admin/bundle-choices");
  if (!choices.ok) return <Notice code={choices.code} />;

  return (
    <>
      <PageHeader title="Nouvel ensemble">
        <Link href="/admin/ensembles" className="lien inline-block py-1 text-sm">
          Tous les ensembles
        </Link>
      </PageHeader>
      <BundleForm choices={choices.data} suppliers={choices.data.suppliers} />
    </>
  );
}
