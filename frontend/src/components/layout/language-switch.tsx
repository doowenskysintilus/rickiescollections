"use client";

import { usePathname, useSearchParams } from "next/navigation";

import { useT } from "#i18n";
import { localPath, withoutLocale } from "@/lib/i18n/core";

/** The same page in the other language. A plain link: the whole page, frame included, reloads. */
export function LanguageSwitch({ className }: { className: string }) {
  const { locale } = useT();
  const path = withoutLocale(usePathname());
  const query = useSearchParams().toString();
  if (path.startsWith("/admin")) return null;
  const other = locale === "fr" ? "en" : "fr";
  return (
    <a
      href={localPath(other, path) + (query && `?${query}`)}
      hrefLang={other}
      lang={other}
      className={className}
    >
      {/* On a small computer screen, the header only has room for the code. */}
      <span aria-hidden="true" className="hidden uppercase lg:max-xl:inline">
        {other}
      </span>
      <span className="lg:max-xl:sr-only">{other === "en" ? "English" : "Français"}</span>
    </a>
  );
}
