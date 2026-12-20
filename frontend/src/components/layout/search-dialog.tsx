"use client";

import { useRef, useState } from "react";

import { useT } from "#i18n";
import { PhotoButtons, PhotoResults, PhotoSearch } from "@/components/catalog/photo-search";
import { localPath } from "@/lib/i18n/core";
import { CloseIcon, SearchIcon } from "@/components/ui/icons";

/** The magnifier of the menu, on every page and every screen size. */
export function SearchDialog() {
  const t = useT();
  const dialog = useRef<HTMLDialogElement>(null);
  const [visit, setVisit] = useState(0); // a closed dialog forgets its photo
  const close = () => dialog.current?.close();

  return (
    <>
      <button
        type="button"
        className="btn btn-ghost btn-sm size-11 !p-0 !text-ink"
        aria-label={t("Rechercher")}
        aria-haspopup="dialog"
        onClick={() => dialog.current?.showModal()}
      >
        <SearchIcon />
      </button>
      <dialog
        ref={dialog}
        className="modale recherche"
        aria-label={t("Rechercher dans la boutique")}
        // React also reports here the closing of the camera dialog inside.
        onClose={(event) => event.target === dialog.current && setVisit(visit + 1)}
        onClick={(event) => {
          // Outside the box, or on an article found from a photo.
          const target = event.target as Element;
          if (target === dialog.current || target.closest("a")) close();
        }}
      >
        <div className="relative p-5 sm:p-6">
          <PhotoSearch key={visit} currency="CAD">
            {/* First in the dialog, so it receives the focus when it opens. */}
            <form action={localPath(t.locale, "/produits")} role="search">
              <label htmlFor="recherche-menu" className="label">
                {t("Que cherchez-vous ?")}
              </label>
              <div className="flex gap-2">
                <div className="relative min-w-0 flex-1">
                  <input
                    id="recherche-menu"
                    name="q"
                    type="search"
                    required
                    maxLength={100}
                    autoComplete="off"
                    enterKeyHint="search"
                    placeholder={t("Perruque lisse, bague…")}
                    className="input !pr-24 text-ellipsis"
                  />
                  <PhotoButtons />
                </div>
                <button type="submit" className="btn btn-primary shrink-0" aria-label={t("Rechercher")}>
                  <SearchIcon />
                </button>
              </div>
            </form>
            <div className="mt-4">
              <PhotoResults />
            </div>
          </PhotoSearch>
          <button
            type="button"
            className="btn btn-ghost btn-sm absolute right-2 top-1.5 size-11 !p-0"
            aria-label={t("Fermer la recherche")}
            onClick={close}
          >
            <CloseIcon />
          </button>
        </div>
      </dialog>
    </>
  );
}
