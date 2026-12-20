"use client";

import { useT } from "#i18n";
import Link from "@/components/ui/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useLayoutEffect, useRef, useState } from "react";

import { LanguageSwitch } from "@/components/layout/language-switch";
import { withoutLocale } from "@/lib/i18n/core";
import { CloseIcon, MenuIcon } from "@/components/ui/icons";

export interface NavLink {
  href: string;
  label: string;
}

function useIsCurrent() {
  const path = withoutLocale(usePathname());
  const onSale = useSearchParams().get("on_sale") === "true";
  return (href: string) => {
    const [target, query] = href.split("?");
    if (query) return path === target && onSale;
    if (target === "/produits") return path.startsWith(target) && !onSale;
    return path.startsWith(target);
  };
}

export function DesktopNav({ links }: { links: NavLink[] }) {
  const t = useT();
  const isCurrent = useIsCurrent();
  const list = useRef<HTMLUListElement>(null);
  const current = links.find((link) => isCurrent(link.href))?.href;
  const [mark, setMark] = useState({ left: 0, width: 0 });

  useLayoutEffect(() => {
    const active = list.current?.querySelector<HTMLElement>("[aria-current=page]");
    if (active) setMark({ left: active.offsetLeft, width: active.offsetWidth });
    else setMark((previous) => ({ ...previous, width: 0 }));
  }, [current]);

  return (
    <nav aria-label={t("Navigation principale")} className="hidden lg:block">
      <ul ref={list} className="relative flex gap-1">
        <li
          aria-hidden="true"
          className="absolute inset-y-0 left-0 -z-10 rounded-control bg-prune-pale transition-[transform,width,opacity] duration-300 ease-sortie"
          style={{
            width: mark.width,
            transform: `translateX(${mark.left}px)`,
            opacity: mark.width ? 1 : 0,
          }}
        />
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              aria-current={isCurrent(link.href) ? "page" : undefined}
              className="block rounded-control px-2 py-2 text-[0.9375rem] xl:px-3 font-semibold text-muted transition-colors hover:text-ink aria-[current=page]:text-prune"
            >
              {t.text(link.label)}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function MobileNav({ links }: { links: NavLink[] }) {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const isCurrent = useIsCurrent();
  const close = () => dialog.current?.close();

  return (
    <div className="lg:hidden">
      <button
        type="button"
        className="btn btn-ghost btn-sm size-11 !p-0"
        aria-label={t("Ouvrir le menu")}
        aria-haspopup="dialog"
        onClick={() => dialog.current?.showModal()}
      >
        <MenuIcon className="size-6" />
      </button>
      <dialog
        ref={dialog}
        className="tiroir"
        aria-label={t("Menu")}
        onClick={(event) => event.target === dialog.current && close()}
      >
        <div className="flex h-full flex-col p-5">
          <button
            type="button"
            className="btn btn-ghost btn-sm size-11 self-end !p-0"
            aria-label={t("Fermer le menu")}
            onClick={close}
          >
            <CloseIcon className="size-6" />
          </button>
          <nav aria-label={t("Navigation mobile")}>
            <ul className="cascade mt-4 space-y-1">
              {links.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    onClick={close}
                    aria-current={isCurrent(link.href) ? "page" : undefined}
                    className="block rounded-control px-4 py-3 text-lg font-semibold aria-[current=page]:bg-prune-pale aria-[current=page]:text-prune"
                  >
                    {t.text(link.label)}
                  </Link>
                </li>
              ))}
              <li>
                <LanguageSwitch className="block rounded-control px-4 py-3 text-lg font-semibold text-muted" />
              </li>
            </ul>
          </nav>
        </div>
      </dialog>
    </div>
  );
}
