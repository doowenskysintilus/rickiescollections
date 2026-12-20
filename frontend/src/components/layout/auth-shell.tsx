import { useT } from "#i18n";
import { PageHeader } from "@/components/layout/page-header";
import { Strand, TEXTURES } from "@/components/catalog/strand";

/** Shared frame of the sign-in and sign-up screens. */
export function AuthShell({
  title,
  intro,
  children,
}: {
  title: string;
  intro: string;
  children: React.ReactNode;
}) {
  const t = useT();
  return (
    <>
      <PageHeader title={title}>
        <p className="text-muted">{intro}</p>
      </PageHeader>
      <div className="card mx-auto grid max-w-4xl overflow-hidden md:grid-cols-2">
      <div className="hidden flex-col justify-between bg-ebene p-10 text-white md:flex">
        <p className="font-display text-3xl font-semibold leading-tight">
          {t("Votre panier vous suit, d’un appareil à l’autre.")}
        </p>
        <div className="space-y-6 text-or">
          {TEXTURES.map((texture, index) => (
            <Strand
              key={texture.value}
              texture={texture.value}
              draw
              delay={index * 160}
              className="h-10 w-full"
            />
          ))}
        </div>
      </div>
      <div className="cascade p-6 sm:p-10">
        {children}
      </div>
      </div>
    </>
  );
}
