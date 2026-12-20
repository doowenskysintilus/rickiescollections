"use client";

import { useT } from "#i18n";
import Link from "@/components/ui/link";
import { useActionState } from "react";

import { CodeField } from "@/components/account/code-field";
import { Field, Notice } from "@/components/ui/form";
import { PasswordField } from "@/components/ui/password-field";
import { SubmitButton } from "@/components/ui/submit-button";
import { login } from "@/features/authentication/actions";

interface State {
  code: string;
  email: string;
  password: string;
  /** The password was right: only the authenticator code is missing. */
  second: boolean;
}

// The password stays in this page's memory between the two steps, never in the address or storage.
async function signIn(last: State, form: FormData): Promise<State> {
  if (last.second) {
    form.set("email", last.email);
    form.set("password", last.password);
  }
  const code = await login(form);
  const second =
    code === "mfa_code_required" ||
    (last.second && code !== "invalid_credentials" && code !== "account_locked");
  return {
    code: code === "mfa_code_required" ? "" : code,
    email: String(form.get("email")),
    password: second ? String(form.get("password")) : "",
    second,
  };
}

/** `checkout`: the currency of the order to go back to, instead of the account. */
export function LoginForm({ notice, checkout }: { notice?: string; checkout?: string }) {
  const t = useT();
  const [state, action] = useActionState(signIn, {
    code: notice ?? "",
    email: "",
    password: "",
    second: false,
  });

  if (state.second) {
    return (
      <form action={action} className="space-y-4">
        {checkout && <input type="hidden" name="checkout" value={checkout} />}
        <Notice code={state.code} />
        <p>
          {t("Ouvrez votre application d’authentification et saisissez le code de Rickie Collection pour")}{" "}
          <strong className="break-words">{state.email}</strong>.
        </p>
        <CodeField autoFocus />
        <SubmitButton className="btn btn-primary w-full">{t("Valider le code")}</SubmitButton>
      </form>
    );
  }
  return (
    <>
      <Notice code={state.code} />
      <form action={action} className="space-y-4">
        {checkout && <input type="hidden" name="checkout" value={checkout} />}
        <Field
          label={t("Courriel")}
          name="email"
          type="email"
          autoComplete="email"
          defaultValue={state.email}
          required
        />
        <PasswordField
          label={t("Mot de passe")}
          name="password"
          autoComplete="current-password"
          required
        />
        <SubmitButton className="btn btn-primary w-full">{t("Se connecter")}</SubmitButton>
      </form>
      <p className="mt-6 text-sm">
        <Link href="/mot-de-passe/oublie" className="lien">
          {t("Mot de passe oublié ?")}
        </Link>
      </p>
    </>
  );
}
