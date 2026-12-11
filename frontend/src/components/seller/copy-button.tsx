"use client";

import { useState } from "react";

import { CheckIcon } from "@/components/ui/icons";

export function CopyButton({ value }: { value: string }) {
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
      <span aria-live="polite">{copied ? "Lien copié" : "Copier le lien"}</span>
    </button>
  );
}
