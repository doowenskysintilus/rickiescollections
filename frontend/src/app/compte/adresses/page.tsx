import { AddressFields } from "@/components/account/address-fields";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Notice } from "@/components/ui/form";
import Link from "@/components/ui/link";
import { SubmitButton } from "@/components/ui/submit-button";
import { addAddress, removeAddress } from "@/features/account/actions";
import { getT, titled } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requireUser } from "@/services/session";
import type { SavedAddress } from "@/types/shop";

export const generateMetadata = titled("Mes adresses");

export default async function AddressesPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  await requireUser();
  const { m } = await readParams(searchParams);
  const result = await api<{ items: SavedAddress[] }>("/account/addresses");
  if (!result.ok) return <Notice code={result.code} />;
  const addresses = result.data.items;

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={t("Mes adresses")}>
        <p className="text-muted">
          {t("La dernière adresse utilisée est proposée en premier au moment de commander.")}
        </p>
        <Link href="/compte" className="lien">
          {t("Retour à mon compte")}
        </Link>
      </PageHeader>
      <Notice code={m} />
      {addresses.length === 0 ? (
        <EmptyState
          title={t("Aucune adresse enregistrée")}
          detail={t("Ajoutez-en une ici, ou cochez la case au moment de commander.")}
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {addresses.map((address) => (
            <li key={address.id} className="card flex flex-col items-start gap-4 p-5">
              <address className="min-w-0 max-w-full flex-1 break-words not-italic leading-relaxed">
                <strong className="block">{address.name}</strong>
                {address.line1}
                {address.line2 && `, ${address.line2}`}
                <br />
                {address.city} ({address.region}) {address.postal_code}
                <br />
                {t(address.country === "US" ? "États-Unis" : "Canada")}
                {address.phone && <span className="block text-muted">{address.phone}</span>}
              </address>
              <form action={removeAddress}>
                <input type="hidden" name="id" value={address.id} />
                <SubmitButton className="btn btn-secondary btn-sm">
                  {t("Supprimer")}
                  <span className="sr-only">
                    {" "}
                    {address.name}, {address.line1}
                  </span>
                </SubmitButton>
              </form>
            </li>
          ))}
        </ul>
      )}
      {/* Keyed: the fields empty themselves once the address is in the list. */}
      <form action={addAddress} key={addresses[0]?.id} className="card mt-6 p-6 sm:p-8">
        <h2 className="titre-section">{t("Ajouter une adresse")}</h2>
        <AddressFields />
        <SubmitButton className="btn btn-primary mt-6">{t("Enregistrer")}</SubmitButton>
      </form>
    </div>
  );
}
