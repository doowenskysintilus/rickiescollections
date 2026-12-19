"use client";

import { useActionState } from "react";

import { CodeField } from "@/components/account/code-field";
import { Notice } from "@/components/ui/form";
import { SubmitButton } from "@/components/ui/submit-button";
import { enableMfa, startMfa, type MfaSecret } from "@/features/authentication/actions";

export function MfaSetup() {
  const [{ code, setup }, start] = useActionState<{ code: string; setup?: MfaSecret }>(startMfa, {
    code: "",
  });
  const [refused, enable] = useActionState((_: string, form: FormData) => enableMfa(form), "");

  if (!setup) {
    return (
      <form action={start} className="mt-5">
        <Notice code={code} />
        <SubmitButton className="btn btn-primary">Activer</SubmitButton>
      </form>
    );
  }
  return (
    <ol className="mt-6 list-decimal space-y-6 pl-5">
      <li>
        <p>Dans votre application, ajoutez un compte et scannez ce code.</p>
        <img
          src={setup.qr}
          alt="Code QR à scanner avec l’application d’authentification"
          width={200}
          height={200}
          className="mt-3 rounded-control border border-line"
        />
        <p className="mt-3 text-sm">
          <a href={setup.uri} className="lien">
            Ouvrir l’application sur ce téléphone
          </a>
        </p>
        <p className="mt-3 text-sm text-muted">Ou saisissez cette clé à la main :</p>
        <p translate="no" className="mt-1 break-words font-semibold">
          {setup.secret.match(/.{1,4}/g)?.join(" ")}
        </p>
      </li>
      <li>
        <p>Saisissez le code affiché par l’application.</p>
        <form action={enable} className="mt-3 max-w-xs space-y-4">
          <Notice code={refused} />
          <CodeField />
          <SubmitButton className="btn btn-primary">Valider et activer</SubmitButton>
        </form>
        <p className="mt-3 text-sm text-muted">
          Vous devrez ensuite vous reconnecter sur tous vos appareils.
        </p>
      </li>
    </ol>
  );
}
