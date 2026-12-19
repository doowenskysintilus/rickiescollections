import type { Metadata } from "next";
import Link from "next/link";

import { AuthShell } from "@/components/layout/auth-shell";
import { Field, Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { forgotPassword } from "@/features/authentication/actions";
import { readParams, type SearchParams } from "@/lib/params";

export const metadata: Metadata = { title: "Mot de passe oublié" };

export default async function ForgotPage({ searchParams }: { searchParams: SearchParams }) {
  const { m } = await readParams(searchParams);
  return (
    <AuthShell
      title="Mot de passe oublié"
      intro="Nous vous envoyons un lien pour en choisir un nouveau."
    >
      <Notice code={m} />
      <form action={forgotPassword} className="space-y-4">
        <Field label="Courriel" name="email" type="email" autoComplete="email" required />
        <SubmitButton className="btn btn-primary w-full">Recevoir le lien</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        <Link href="/connexion" className="lien">
          Retour à la connexion
        </Link>
      </p>
    </AuthShell>
  );
}
