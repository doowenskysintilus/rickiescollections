"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { useT } from "#i18n";
import { withoutLocale } from "@/lib/i18n/core";

// First match wins. Photos and video in public/fonds, credited in CREDITS.txt there.
const IMAGES: [prefix: string, name: string][] = [
  ["/marques", "bijoux"],
  ["/panier", "soie"],
  ["/commande", "soie"],
  ["/compte", "soie"],
  ["/connexion", "soie"],
  ["/inscription", "soie"],
  ["/a-propos", "argan"],
  ["/conditions", "argan"],
  ["/confidentialite", "argan"],
  ["/retours", "argan"],
  ["/livraison", "argan"],
  ["/contact", "argan"],
];

/** Decorative photo or video behind a page header. */
export function HeaderBackdrop() {
  const path = withoutLocale(usePathname());
  const video = path === "/" || path === "/vendeur";
  const image = IMAGES.find(([prefix]) => path.startsWith(prefix))?.[1] ?? "extensions";

  // The dashboard is a work screen: a plain title, no photo to download.
  if (path.startsWith("/admin")) return null;
  return video ? (
    <Video />
  ) : (
    <div className="fond" aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img key={image} src={`/fonds/${image}.jpg`} alt="" />
    </div>
  );
}

function Video() {
  const t = useT();
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);

  // The video is heavy (14 MB): small screens, data saving and reduced motion get the poster,
  // and the file is only fetched if they press play.
  useEffect(() => {
    const video = ref.current;
    if (!video) return;
    video.muted = true;
    video.src = "/fonds/tresses.webm";
    const saveData = (navigator as { connection?: { saveData?: boolean } }).connection?.saveData;
    if (!saveData && window.matchMedia("(min-width: 768px) and (prefers-reduced-motion: no-preference)").matches) {
      video.play().catch(() => {});
    }
  }, []);

  return (
    <>
      <div className="fond" aria-hidden="true">
        <video
          ref={ref}
          poster="/fonds/tresses.jpg"
          preload="none"
          loop
          muted
          playsInline
          tabIndex={-1}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
        />
      </div>
      <button
        type="button"
        className="fond-pause"
        aria-label={playing ? t("Mettre la vidéo en pause") : t("Lire la vidéo")}
        onClick={() => (playing ? ref.current?.pause() : ref.current?.play())}
      >
        <svg viewBox="0 0 24 24" className="size-4" fill="currentColor" aria-hidden="true">
          <path d={playing ? "M7 5h3v14H7zM14 5h3v14h-3z" : "M8 5l11 7-11 7z"} />
        </svg>
      </button>
    </>
  );
}
