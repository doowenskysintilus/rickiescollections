import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { verifyEmail } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Confirmer mon adresse", robots: { index: false } };

// A button, not an automatic check: mail scanners open links and would use this one up.
export default async function ConfirmPage({ searchParams }: { searchParams: SearchParams }) {
  const { jeton, m } = await readParams(searchParams);
  return (
    <AuthShell title="Confirmer mon adresse" intro="Pour recevoir vos suivis de commande.">
      {jeton ? (
        <form action={verifyEmail}>
          <input type="hidden" name="token" value={jeton} />
          <SubmitButton className="btn btn-primary w-full">Confirmer mon adresse</SubmitButton>
        </form>
      ) : (
        <>
          <Notice code={m || "invalid_token"} />
          <Link href="/compte" className="btn btn-primary w-full">
            Aller à mon compte
          </Link>
        </>
      )}
    </AuthShell>
  );
}
