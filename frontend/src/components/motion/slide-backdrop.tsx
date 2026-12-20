"use client";

import { useEffect, useState } from "react";

import { useT } from "#i18n";

/** Photos sliding sideways behind a banner. Decorative: the banner text carries the meaning. */
export function SlideBackdrop({ images, every = 5000 }: { images: string[]; every?: number }) {
  const t = useT();
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);

  // Starts on its own unless the visitor asked for less motion; the button always works.
  useEffect(() => {
    setPlaying(!window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }, []);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setIndex((i) => (i + 1) % images.length), every);
    return () => clearInterval(timer);
  }, [playing, images.length, every]);

  return (
    <>
      <div className="diapo" aria-hidden="true">
        <div className="diapo-piste" style={{ transform: `translateX(-${index * 100}%)` }}>
          {images.map((src, n) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img key={src} src={src} alt="" loading={n === 0 ? "eager" : "lazy"} />
          ))}
        </div>
      </div>
      <div className="diapo-commandes">
        <button
          type="button"
          className="diapo-bouton"
          aria-label={playing ? t("Mettre le diaporama en pause") : t("Lancer le diaporama")}
          onClick={() => setPlaying((value) => !value)}
        >
          <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden="true">
            <path d={playing ? "M7 5h3v14H7zM14 5h3v14h-3z" : "M8 5l11 7-11 7z"} />
          </svg>
        </button>
        {images.map((src, n) => (
          <button
            key={src}
            type="button"
            className="diapo-point"
            aria-label={t("Image {0} sur {1}", n + 1, images.length)}
            aria-current={n === index ? "true" : undefined}
            onClick={() => setIndex(n)}
          />
        ))}
      </div>
    </>
  );
}
