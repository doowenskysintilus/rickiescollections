/* eslint-disable @next/next/no-img-element */
import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { Price } from "@/components/product/Price";
import type { PublicBundle } from "@/types/bundles";
import type { Currency } from "@/types/catalog";

export function BundleCard({ bundle, currency }: { bundle: PublicBundle; currency: Currency }) {
  const t = useT();
  const photos = bundle.image_url
    ? [bundle.image_url]
    : bundle.items.flatMap((i) => i.choices[0]?.image_url ?? []).slice(0, 4);
  const cheaper = Number(bundle.separate_price) > Number(bundle.price);
  return (
    <Link
      href={`/ensembles/${bundle.slug}?currency=${currency}`}
      className="card flex h-full flex-col overflow-hidden transition-shadow duration-300 hover:shadow-raised"
    >
      <span
        className={`grid aspect-[4/3] gap-0.5 bg-prune-pale ${photos.length > 1 ? "grid-cols-2" : ""}`}
      >
        {photos.map((url, i) => (
          <img
            key={i}
            src={url}
            alt=""
            width={400}
            height={300}
            loading="lazy"
            className={`h-full min-h-0 w-full object-cover ${photos.length === 3 && i === 0 ? "row-span-2" : ""}`}
          />
        ))}
      </span>
      <span className="flex flex-1 flex-col p-5">
        <h2 className="text-lg font-semibold leading-snug">{bundle.title}</h2>
        <span className="mt-1 text-sm text-muted">
          {bundle.items
            .map((i) => i.label || i.choices[0]?.title)
            .filter(Boolean)
            .join(", ")}
        </span>
        <span className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-4">
          {bundle.price && (
            <span className="text-lg">
              {bundle.price_varies && <span className="text-sm">{t("Dès")}{" "}</span>}
              <Price
                price={bundle.price}
                compareAt={cheaper ? bundle.separate_price : null}
                currency={bundle.currency}
              />
            </span>
          )}
          <span className={`badge ${bundle.in_stock ? "badge-neutre" : "badge-danger"}`}>
            {!bundle.in_stock
              ? t("Épuisé")
              : bundle.physical
                ? t("Un colis assemblé")
                : bundle.max_parcels > 1
                  ? t("Jusqu’à {0} colis", bundle.max_parcels)
                  : t("Non assemblé")}
          </span>
        </span>
      </span>
    </Link>
  );
}
