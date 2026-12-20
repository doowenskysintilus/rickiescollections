"use client";

import NextLink from "next/link";

import { useT } from "#i18n";
import { localPath } from "@/lib/i18n/core";

/** next/link that keeps the visitor's language. */
export default function Link({
  href,
  replace,
  scroll,
  ...props
}: Omit<React.ComponentProps<"a">, "href"> & {
  href: string;
  replace?: boolean;
  scroll?: boolean;
}) {
  const { locale } = useT();
  // From English to the French back office: a full load, or the frame would stay in English.
  if (locale === "en" && href.startsWith("/admin")) return <a href={href} {...props} />;
  return (
    <NextLink href={localPath(locale, href)} replace={replace} scroll={scroll} {...props} />
  );
}
