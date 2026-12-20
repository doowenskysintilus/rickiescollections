import { useT } from "#i18n";
import Link from "@/components/ui/link";

import { PageHeader } from "@/components/layout/page-header";
import { INFO_PAGES } from "@/lib/company";

/** A fact from lib/company.ts, or a visible gap while the owner has not given it. */
export function Fact({ value, label }: { value: string; label: string }) {
  const t = useT();
  return value ? value : <mark className="rounded bg-or/25 px-1 text-ink">{t("[à compléter : {0}]", label)}</mark>;
}

export type Section = [title: string, content: React.ReactNode];

export function LegalPage({
  path,
  title,
  intro,
  draft = false,
  sections,
}: {
  path: string;
  title: string;
  intro: string;
  draft?: boolean;
  sections: Section[];
}) {
  const t = useT();
  return (
    <>
      <PageHeader title={title}>
        <p className="max-w-prose text-muted">{intro}</p>
      </PageHeader>
      <div className="grid items-start gap-8 lg:grid-cols-[16rem_1fr]">
        <nav aria-label={t("Informations")} className="card p-3 lg:sticky lg:top-24">
          <ul className="flex flex-wrap gap-1 lg:block">
            {INFO_PAGES.map(([href, label]) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={href === path ? "page" : undefined}
                  className="flex min-h-11 items-center rounded-control px-3 text-sm font-semibold text-muted transition-colors hover:text-ink aria-[current=page]:bg-ebene aria-[current=page]:text-white"
                >
                  {t(label)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <article className="min-w-0 max-w-prose">
          {draft && (
            <p className="mb-8 rounded-control border border-or/60 bg-or/10 p-4 text-sm">
              {t("Brouillon : ce texte doit être complété et validé par un conseiller juridique avant l’ouverture de la boutique.")}
            </p>
          )}
          {sections.map(([heading, content]) => (
            <section key={heading} className="mb-8">
              <h2 className="titre-section mb-3">{heading}</h2>
              <div className="space-y-3 leading-relaxed [&_li]:ml-5 [&_li]:list-disc">{content}</div>
            </section>
          ))}
        </article>
      </div>
    </>
  );
}
