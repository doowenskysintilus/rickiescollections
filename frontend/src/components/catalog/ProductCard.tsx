import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { Strand } from "@/components/catalog/strand";
import { Tilt } from "@/components/motion/tilt";
import { Price } from "@/components/product/Price";
import type { Currency, Product } from "@/types/catalog";

export function ProductCard({ product, currency }: { product: Product; currency: Currency }) {
  const t = useT();
  const variant = product.variants[0];
  const image = product.images[0];
  const onSale = product.variants.some((v) => v.compare_at_price);
  const soldOut = product.variants.length > 0 && product.variants.every((v) => !v.in_stock);

  return (
    <Tilt className="min-w-0">
    <Link
      href={`/produits/${product.slug}?currency=${currency}`}
      className="group card flex h-full min-w-0 flex-col overflow-hidden transition-shadow duration-300 hover:shadow-raised"
    >
      <div className="relative aspect-[4/5] overflow-hidden bg-prune-pale">
        {image && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={image.url}
            alt={image.alt_text || product.title}
            width={400}
            height={500}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-500 ease-sortie [@media(hover:hover)]:group-hover:scale-[1.09]"
          />
        )}
        <div className="absolute left-3 top-3 flex gap-2">
          {onSale && <span className="badge badge-promo">{t("Promo")}</span>}
          {soldOut && <span className="badge badge-neutre">{t("Épuisé")}</span>}
        </div>
      </div>
      <div className="flex flex-1 flex-col gap-1 p-3 sm:p-4">
        <p className="truncate text-sm text-muted">{product.brand.name}</p>
        <h3 className="line-clamp-2 text-base font-semibold leading-snug sm:text-lg">
          {product.title}
        </h3>
        <div className="mt-auto flex items-end justify-between gap-2 pt-2">
          {variant && (
            <p className="min-w-0">
              <Price
                price={variant.price}
                compareAt={variant.compare_at_price}
                currency={variant.currency}
              />
            </p>
          )}
          {variant?.texture && (
            <Strand texture={variant.texture} className="meche-survol hidden h-4 w-14 text-or sm:block" />
          )}
        </div>
      </div>
    </Link>
    </Tilt>
  );
}
