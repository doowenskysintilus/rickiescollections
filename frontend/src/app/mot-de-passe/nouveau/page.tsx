import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { resetPassword } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Nouveau mot de passe", robots: { index: false } };

export default async function ResetPage({ searchParams }: { searchParams: SearchParams }) {
  const { jeton, m } = await readParams(searchParams);
  const unusable = !jeton || m === "invalid_token";
  return (
    <AuthShell
      title="Nouveau mot de passe"
      intro="Vous devrez ensuite vous reconnecter sur tous vos appareils."
    >
      <Notice code={unusable ? "invalid_token" : m} />
      {unusable ? (
        <Link href="/mot-de-passe/oublie" className="btn btn-primary w-full">
          Demander un nouveau lien
        </Link>
      ) : (
        <form action={resetPassword} className="space-y-4">
          <input type="hidden" name="token" value={jeton} />
          <PasswordField
            label="Nouveau mot de passe"
            hint="12 caractères minimum."
            name="new_password"
            autoComplete="new-password"
            minLength={12}
            required
          />
          <SubmitButton className="btn btn-primary w-full">Changer le mot de passe</SubmitButton>
        </form>
      )}
    </AuthShell>
  );
}
