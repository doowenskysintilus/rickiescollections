import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { login } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Connexion" };

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const { m } = await readParams(searchParams);
  return (
    <AuthShell title="Connexion" intro="Accédez à votre compte et à votre panier.">
      <Notice code={m} />
      <form action={login} className="space-y-4">
        <Field label="Courriel" name="email" type="email" autoComplete="email" required />
        <PasswordField
          label="Mot de passe"
          name="password"
          autoComplete="current-password"
          required
        />
        <SubmitButton className="btn btn-primary w-full">Se connecter</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        Pas de compte ?{" "}
        <Link href="/inscription" className="lien">
          Créer un compte
        </Link>
      </p>
    </AuthShell>
  );
}
