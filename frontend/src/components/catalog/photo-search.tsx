"use client";

/* eslint-disable @next/next/no-img-element */
import { createContext, useContext, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { useT } from "#i18n";
import { CameraScanner } from "@/components/catalog/camera-scanner";
import { ProductCard } from "@/components/catalog/ProductCard";
import { EmptyState } from "@/components/ui/empty-state";
import { CloseIcon, ImageIcon } from "@/components/ui/icons";
import { searchByPhoto, type PhotoResult } from "@/features/catalog/photo-actions";
import { shrink } from "@/lib/picture";
import type { Currency } from "@/types/catalog";

interface Search {
  preview: string;
  result: PhotoResult | null; // null: still searching
}

interface PhotoContext {
  currency: Currency;
  search: Search | null;
  analyse: (photo: Blob) => void;
  fail: (error: string) => void;
  clear: () => void;
}

const Context = createContext<PhotoContext | null>(null);
const usePhoto = () => useContext(Context)!;

/**
 * Search by photo or barcode, in place: PhotoButtons go in a search field and PhotoResults
 * takes the place of the list. A new `query` or a submitted search puts the list back.
 */
export function PhotoSearch({
  currency,
  query = "",
  children,
}: {
  currency: Currency;
  query?: string;
  children: React.ReactNode;
}) {
  const t = useT();
  const [search, setSearch] = useState<Search | null>(null);
  const latest = useRef(0); // an answer that comes after another search is ignored
  const preview = search?.preview ?? "";

  useEffect(() => () => URL.revokeObjectURL(preview), [preview]);

  const clear = () => {
    latest.current++;
    setSearch(null);
  };
  useEffect(() => clear, [query]);

  async function analyse(photo: Blob) {
    const id = ++latest.current;
    const form = new FormData();
    form.set("photo", photo, "photo.jpg");
    form.set("currency", currency);
    const preview = URL.createObjectURL(photo);
    setSearch({ preview, result: null });
    const result = await searchByPhoto(form).catch(() => ({
      items: null,
      error: t("La recherche par photo n’a pas répondu. Vérifiez votre connexion, puis réessayez."),
    }));
    if (id === latest.current) setSearch({ preview, result });
  }

  function fail(error: string) {
    latest.current++;
    setSearch({ preview: "", result: { items: null, error } });
  }

  return (
    <Context value={{ currency, search, analyse, fail, clear }}>
      <div onSubmit={clear}>{children}</div>
    </Context>
  );
}

/** Two icons at the end of a search field: its parent is `relative`, the field has `pr-24`. */
export function PhotoButtons() {
  const t = useT();
  const { search, analyse, fail } = usePhoto();
  const pending = search !== null && search.result === null;

  async function pick(event: React.ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    try {
      analyse(await shrink(file));
    } catch {
      fail(t("Ce fichier n’a pas pu être ouvert. Choisissez une photo JPEG, PNG ou WebP."));
    }
    input.value = ""; // the same photo can be chosen again
  }

  return (
    <div className="absolute inset-y-0 right-0.5 flex items-center">
      <CameraScanner onCapture={analyse} disabled={pending} />
      <label
        title={t("Importer une image")}
        className="btn btn-ghost relative size-11 cursor-pointer !p-0 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-prune has-[:disabled]:opacity-55"
      >
        <ImageIcon />
        <input
          type="file"
          accept="image/*"
          aria-label={t("Importer une image de l’article ou de son code-barres")}
          className="sr-only"
          disabled={pending}
          onChange={pick}
        />
      </label>
    </div>
  );
}

/** The articles found from the photo, in place of its children while a photo is used. */
export function PhotoResults({ children }: { children?: React.ReactNode }) {
  const t = useT();
  const { currency, search, clear } = usePhoto();
  const result = search?.result;
  const items = result?.items;
  const list = useRef<HTMLDivElement>(null);

  return (
    <>
      {/* Hidden, not removed: the sort order in it belongs to the filter form. */}
      <div ref={list} tabIndex={-1} hidden={search !== null} className="outline-none">
        {children}
      </div>
      <div aria-live="polite" aria-busy={search !== null && !result}>
        {search && (
          <>
            <div className="mb-5 flex items-center gap-4">
              {search.preview && (
                <img
                  src={search.preview}
                  alt={t("Votre photo")}
                  className="size-20 shrink-0 rounded-control bg-canvas object-cover"
                />
              )}
              <div className="min-w-0">
                <h2 className="font-semibold">
                  {!result
                    ? t("Recherche en cours…")
                    : !items?.length
                      ? t("Recherche par photo")
                      : result.barcode
                        ? t("Article au code-barres {0}", result.barcode)
                        : t("Articles les plus ressemblants ({0})", items.length)}
                </h2>
                <p className="text-sm text-muted">{t("Votre photo n’est pas conservée.")}</p>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm mt-2 !rounded-full"
                  onClick={() => {
                    flushSync(clear);
                    list.current?.focus({ preventScroll: true }); // this button is gone
                  }}
                >
                  {t("Retirer la photo")}
                  <CloseIcon className="size-4" />
                </button>
              </div>
            </div>
            {!result && (
              <div aria-hidden="true" className="grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-3">
                {[0, 1, 2].map((i) => (
                  <div key={i} className="skeleton aspect-[4/5]" />
                ))}
              </div>
            )}
            {result?.error && (
              <p role="alert" className="rounded-control bg-danger-pale px-4 py-3 text-danger">
                {result.error}
              </p>
            )}
            {items && items.length > 0 && (
              <div className="cascade grid grid-cols-2 gap-3 sm:gap-5 xl:grid-cols-3">
                {items.map((product) => (
                  <ProductCard key={product.id} product={product} currency={currency} />
                ))}
              </div>
            )}
            {items?.length === 0 && (
              <EmptyState
                title={t("Aucun article ne ressemble à cette photo")}
                detail={t("Essayez une photo plus nette de l’article seul, ou cherchez avec des mots.")}
              />
            )}
          </>
        )}
      </div>
    </>
  );
}
