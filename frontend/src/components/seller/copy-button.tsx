"use client";

import { useState } from "react";

import { useT } from "#i18n";
import { CheckIcon } from "@/components/ui/icons";

export function CopyButton({ value }: { value: string }) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="btn btn-primary"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }}
    >
      {copied && <CheckIcon className="entree size-5" />}
      <span aria-live="polite">{copied ? t("Lien copié") : t("Copier le lien")}</span>
    </button>
  );
}
