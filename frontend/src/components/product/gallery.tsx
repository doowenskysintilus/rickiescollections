"use client";

/* eslint-disable @next/next/no-img-element */
import { useState } from "react";

type File = { url: string; alt_text: string };

/** Photos then videos of a product; thumbnails choose what the large frame shows. */
export function Gallery({
  title,
  images,
  videos,
}: {
  title: string;
  images: File[];
  videos: File[];
}) {
  const files = [
    ...images.map((file) => ({ ...file, video: false })),
    ...videos.map((file) => ({ ...file, video: true })),
  ];
  const [index, setIndex] = useState(0);
  const current = files[index] ?? files[0];
  if (!current) return null;
  const frame = "card aspect-[4/5] max-h-[70vh] w-full md:max-h-[75vh]";

  return (
    <div className="space-y-3 md:sticky md:top-24">
      {current.video ? (
        <video
          key={current.url}
          src={current.url}
          controls
          playsInline
          preload="metadata"
          aria-label={current.alt_text || `Vidéo : ${title}`}
          className={`${frame} bg-ebene object-contain`}
        />
      ) : (
        <img
          key={current.url}
          src={current.url}
          alt={current.alt_text || title}
          width={400}
          height={500}
          fetchPriority="high"
          className={`devoile ${frame} object-cover`}
        />
      )}
      {files.length > 1 && (
        <ul className="grid grid-cols-4 gap-3 sm:grid-cols-5">
          {files.map((file, i) => (
            <li key={file.url}>
              <button
                type="button"
                onClick={() => setIndex(i)}
                aria-current={i === index}
                aria-label={`${file.video ? "Vidéo" : "Photo"} ${i + 1} sur ${files.length}`}
                className="relative block w-full overflow-hidden rounded-control border-2 border-transparent transition-transform active:scale-95 aria-[current=true]:border-prune"
              >
                {file.video ? (
                  <>
                    <video
                      src={`${file.url}#t=0.1`}
                      muted
                      playsInline
                      preload="metadata"
                      tabIndex={-1}
                      className="aspect-square w-full bg-ebene object-cover"
                    />
                    <span
                      aria-hidden="true"
                      className="absolute inset-0 grid place-items-center"
                    >
                      <span className="grid size-8 place-items-center rounded-full bg-ebene/80 text-sm text-white">
                        ▶
                      </span>
                    </span>
                  </>
                ) : (
                  <img
                    src={file.url}
                    alt=""
                    width={120}
                    height={120}
                    loading="lazy"
                    className="aspect-square w-full object-cover"
                  />
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
