/* eslint-disable @next/next/no-img-element */
import { useT } from "#i18n";
import Link from "@/components/ui/link";

import type { Currency } from "@/types/catalog";
import type { PublicCollection } from "@/types/collections";

export function CollectionCard({
  collection,
  currency,
}: {
  collection: PublicCollection;
  currency: Currency;
}) {
  const t = useT();
  const look = collection.kind === "LOOK";
  return (
    <Link
      href={`/collections/${collection.slug}?currency=${currency}`}
      className="group card flex h-full flex-col overflow-hidden transition-shadow duration-300 hover:shadow-raised"
    >
      <span className={`block overflow-hidden bg-prune-pale ${look ? "aspect-[4/5]" : "aspect-[4/3]"}`}>
        {collection.image_url && (
          <img
            src={collection.image_url}
            alt=""
            width={400}
            height={look ? 500 : 300}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-500 ease-sortie [@media(hover:hover)]:group-hover:scale-[1.05]"
          />
        )}
      </span>
      <span className="flex flex-1 flex-col p-4 sm:p-5">
        <h3 className="text-lg font-semibold leading-snug">{collection.title}</h3>
        <span className="mt-auto pt-2 text-sm text-muted">
          {look
            ? t("{0} pièce{1}", collection.pieces, collection.pieces > 1 ? "s" : "")
            : t("{0} article{1}", collection.pieces, collection.pieces > 1 ? "s" : "")}
        </span>
      </span>
    </Link>
  );
}
