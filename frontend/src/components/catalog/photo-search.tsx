"use client";

/* eslint-disable @next/next/no-img-element */
import Link from "next/link";
import { startTransition, useActionState, useEffect, useState } from "react";

import { ProductCard } from "@/components/catalog/ProductCard";
import { EmptyState } from "@/components/ui/empty-state";
import { CameraIcon, ImageIcon } from "@/components/ui/icons";
import { searchByPhoto } from "@/features/catalog/photo-actions";
import type { Currency } from "@/types/catalog";

const SIDE = 640;

/** A small copy is enough to compare, uploads fast, and leaves out the place the photo was taken. */
async function shrink(file: File): Promise<Blob> {
  const picture = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, SIDE / Math.max(picture.width, picture.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(picture.width * scale));
  canvas.height = Math.max(1, Math.round(picture.height * scale));
  const context = canvas.getContext("2d");
  if (!context) throw new Error("canvas");
  context.fillStyle = "white"; // a transparent PNG would turn black
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("blob"))), "image/jpeg", 0.85),
  );
}

export function PhotoSearch({ currency }: { currency: Currency }) {
  const [result, search, pending] = useActionState(searchByPhoto, { items: null, error: "" });
  const [preview, setPreview] = useState("");
  const [unreadable, setUnreadable] = useState(false);

  useEffect(() => () => URL.revokeObjectURL(preview), [preview]);

  async function pick(event: React.ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    try {
      const photo = await shrink(file);
      const form = new FormData();
      form.set("photo", photo, "photo.jpg");
      form.set("currency", currency);
      setUnreadable(false);
      setPreview(URL.createObjectURL(photo));
      startTransition(() => search(form));
    } catch {
      setPreview("");
      setUnreadable(true);
    }
    input.value = ""; // the same photo can be chosen again
  }

  const error = unreadable
    ? "Ce fichier n’a pas pu être ouvert. Choisissez une photo JPEG, PNG ou WebP."
    : pending
      ? ""
      : result.error;
  const items = unreadable || pending ? null : result.items;
  const field = "btn relative cursor-pointer has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-prune has-[:disabled]:opacity-55";

  return (
    <>
      <div className="card flex flex-col gap-5 p-5 sm:flex-row sm:items-center sm:p-6">
        {preview && (
          <img
            src={preview}
            alt="Votre photo"
            className="size-32 shrink-0 rounded-control bg-canvas object-cover sm:size-36"
          />
        )}
        <div className="min-w-0 flex-1">
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            {/* Phones and tablets open the camera; computers only have the second button. */}
            <label className={`${field} btn-primary !hidden pointer-coarse:!inline-flex`}>
              <CameraIcon />
              Prendre une photo
              <input
                type="file"
                accept="image/*"
                capture="environment"
                className="sr-only"
                disabled={pending}
                onChange={pick}
              />
            </label>
            <label className={`${field} btn-secondary`}>
              <ImageIcon />
              {preview ? "Choisir une autre image" : "Choisir une image"}
              <input
                type="file"
                accept="image/*"
                className="sr-only"
                disabled={pending}
                onChange={pick}
              />
            </label>
          </div>
          <p className="mt-3 max-w-prose text-sm text-muted">
            Cadrez un seul article, de près et bien éclairé. Votre photo sert à cette recherche et
            n’est pas conservée.
          </p>
        </div>
      </div>

      <div aria-live="polite" aria-busy={pending} className="mt-8">
        {pending && (
          <>
            <p className="sr-only">Recherche en cours</p>
            <div aria-hidden="true" className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="skeleton aspect-[4/5]" />
              ))}
            </div>
          </>
        )}
        {error && (
          <p role="alert" className="rounded-control bg-danger-pale px-4 py-3 text-danger">
            {error}
          </p>
        )}
        {items && items.length > 0 && (
          <>
            <h2 className="titre-section mb-4">Les articles les plus ressemblants</h2>
            <div className="cascade grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
              {items.map((product) => (
                <ProductCard key={product.id} product={product} currency={currency} />
              ))}
            </div>
          </>
        )}
        {items?.length === 0 && (
          <EmptyState
            title="Aucun article ne ressemble à cette photo"
            detail="Essayez une photo plus nette de l’article seul, ou cherchez avec des mots."
          >
            <Link href="/produits" className="btn btn-primary">
              Voir la boutique
            </Link>
          </EmptyState>
        )}
      </div>
    </>
  );
}
