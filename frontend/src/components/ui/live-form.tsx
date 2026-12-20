"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

import { useT } from "#i18n";
import { localPath } from "@/lib/i18n/core";

const TYPING_PAUSE_MS = 350;

/**
 * A GET form that applies itself: at once for a choice, after a short pause for typing.
 * The URL holds the state. Fields must not be keyed by their value, or typing loses the focus.
 */
export function LiveForm({ action: path, ...props }: React.ComponentProps<"form"> & { action: string }) {
  const action = localPath(useT().locale, path);
  const router = useRouter();
  const params = useSearchParams();
  const ref = useRef<HTMLFormElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    const form = ref.current!;
    const apply = () => {
      window.clearTimeout(timer.current);
      timer.current = undefined;
      if (!form.checkValidity()) return; // a half-typed price
      const query = new URLSearchParams();
      for (const [name, value] of new FormData(form)) {
        if (typeof value === "string" && value.trim()) query.set(name, value.trim());
      }
      startTransition(() => router.replace(`${action}?${query}`, { scroll: false }));
    };
    // On the document: some fields sit outside the form and join it by their form attribute.
    const onInput = ({ target }: Event) => {
      const field = target as HTMLInputElement;
      if (field.form !== form) return;
      window.clearTimeout(timer.current);
      const typed = field.tagName === "INPUT" && field.type !== "checkbox";
      timer.current = window.setTimeout(apply, typed ? TYPING_PAUSE_MS : 0);
    };
    const onSubmit = (event: Event) => {
      event.preventDefault();
      apply();
    };
    document.addEventListener("input", onInput);
    form.addEventListener("submit", onSubmit);
    return () => {
      window.clearTimeout(timer.current);
      timer.current = undefined;
      document.removeEventListener("input", onInput);
      form.removeEventListener("submit", onSubmit);
    };
  }, [action, router]);

  // Once settled, the fields follow the URL: a filter removed by its link, the Back button.
  useEffect(() => {
    if (pending || timer.current !== undefined) return;
    for (const field of ref.current!.elements) {
      const wanted = params.get((field as HTMLInputElement).name) ?? "";
      if (field instanceof HTMLSelectElement) {
        field.value = wanted;
        if (field.selectedIndex < 0) field.selectedIndex = 0;
      } else if (field instanceof HTMLInputElement && field.type === "checkbox") {
        field.checked = field.value === wanted;
      } else if (field instanceof HTMLInputElement && field.type !== "hidden") {
        if (field.value.trim() !== wanted.trim()) field.value = wanted;
      }
    }
  }, [params, pending]);

  return <form {...props} ref={ref} action={action} aria-busy={pending} />;
}
