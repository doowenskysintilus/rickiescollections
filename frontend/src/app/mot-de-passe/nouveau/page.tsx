import type { Metadata } from "next";
import Link from "@/components/ui/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { resetPassword } from "@/features/authentication/actions";
import { getT } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Nouveau mot de passe"), robots: { index: false } };
}

export default async function ResetPage({ searchParams }: { searchParams: SearchParams }) {
  const t = await getT();
  const { jeton, m } = await readParams(searchParams);
  const unusable = !jeton || m === "invalid_token";
  return (
    <AuthShell
      title={t("Nouveau mot de passe")}
      intro={t("Vous devrez ensuite vous reconnecter sur tous vos appareils.")}
    >
      <Notice code={unusable ? "invalid_token" : m} />
      {unusable ? (
        <Link href="/mot-de-passe/oublie" className="btn btn-primary w-full">
          {t("Demander un nouveau lien")}
        </Link>
      ) : (
        <form action={resetPassword} className="space-y-4">
          <input type="hidden" name="token" value={jeton} />
          <PasswordField
            label={t("Nouveau mot de passe")}
            hint={t("12 caractères minimum.")}
            name="new_password"
            autoComplete="new-password"
            minLength={12}
            required
          />
          <SubmitButton className="btn btn-primary w-full">{t("Changer le mot de passe")}</SubmitButton>
        </form>
      )}
    </AuthShell>
  );
}
