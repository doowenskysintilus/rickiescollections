import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { register } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Créer un compte" };

export default async function RegisterPage({ searchParams }: { searchParams: SearchParams }) {
  const { m } = await readParams(searchParams);
  return (
    <AuthShell title="Créer un compte" intro="Quelques informations suffisent.">
      <Notice code={m} />
      <form action={register} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Prénom" name="first_name" autoComplete="given-name" required />
          <Field label="Nom" name="last_name" autoComplete="family-name" required />
        </div>
        <Field label="Courriel" name="email" type="email" autoComplete="email" required />
        <PasswordField
          label="Mot de passe"
          hint="12 caractères minimum."
          name="password"
          autoComplete="new-password"
          minLength={12}
          required
        />
        <SubmitButton className="btn btn-primary w-full">Créer mon compte</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        Déjà un compte ?{" "}
        <Link href="/connexion" className="lien">
          Se connecter
        </Link>
      </p>
    </AuthShell>
  );
}
