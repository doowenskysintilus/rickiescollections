"use client";

import { useState } from "react";

import { useT } from "#i18n";

export function PasswordField({
  label,
  hint,
  name,
  ...input
}: { label: string; hint?: string; name: string } & React.ComponentProps<"input">) {
  const t = useT();
  const [visible, setVisible] = useState(false);
  const id = `champ-${name}`;
  return (
    <div>
      <label htmlFor={id} className="label">
        {label}
      </label>
      <div className="relative">
        <input
          {...input}
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          spellCheck={false}
          className="input pr-24"
          aria-describedby={hint ? `${id}-aide` : undefined}
        />
        <button
          type="button"
          className="absolute inset-y-1 right-1 rounded-lg px-3 text-sm font-semibold text-prune"
          aria-pressed={visible}
          aria-controls={id}
          onClick={() => setVisible((v) => !v)}
        >
          {visible ? t("Masquer") : t("Afficher")}
        </button>
      </div>
      {hint && (
        <p id={`${id}-aide`} className="mt-1.5 text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}
