"use client";

import { useRef, useState } from "react";

import { useT } from "#i18n";
import { SubmitButton } from "@/components/ui/submit-button";

/**
 * Submit button for a destructive action: asks first, then submits its form.
 * Without JavaScript it stays a plain submit button.
 */
export function ConfirmButton({
  children,
  title,
  detail,
  className = "btn btn-danger btn-sm",
  formAction,
}: {
  children: string;
  title: string;
  detail: string;
  className?: string;
  /** Another action of the same form; its other fields are then not required. */
  formAction?: (form: FormData) => Promise<void>;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const confirmed = useRef(false);
  const trigger = useRef<HTMLSpanElement>(null);

  return (
    <span ref={trigger}>
      <SubmitButton
        className={className}
        formAction={formAction}
        formNoValidate={formAction !== undefined}
        onClick={(event) => {
          if (confirmed.current) {
            confirmed.current = false;
            return;
          }
          event.preventDefault();
          // A missing field is pointed out now: behind the dialog the browser could not show it.
          if (formAction || event.currentTarget.form?.reportValidity()) setOpen(true);
        }}
      >
        {children}
      </SubmitButton>
      {open && (
        <dialog
          ref={(node) => {
            if (node && !node.open) node.showModal();
          }}
          className="modale p-6 text-left"
          aria-labelledby="confirmation-titre"
          onClose={() => setOpen(false)}
        >
          <h2 id="confirmation-titre" className="titre-section">
            {title}
          </h2>
          <p className="mt-2 text-sm text-muted">{detail}</p>
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setOpen(false)}
            >
              {t("Annuler")}
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                confirmed.current = true;
                setOpen(false);
                trigger.current?.querySelector<HTMLButtonElement>("button[type=submit]")?.click();
              }}
            >
              {children}
            </button>
          </div>
        </dialog>
      )}
    </span>
  );
}
