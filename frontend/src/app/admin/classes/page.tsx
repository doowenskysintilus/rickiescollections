import type { Metadata } from "next";

import { ClassEditor, type Program } from "@/components/admin/class-editor";
import { PageHeader } from "@/components/layout/page-header";
import { Notice } from "@/components/ui/form";
import { getT } from "@/lib/i18n/server";
import { readParams, type SearchParams } from "@/lib/params";
import { api } from "@/services/api";
import { requirePermission } from "@/services/session";

export const metadata: Metadata = { title: "Classes des vendeurs" };

interface Settings {
  current: Program;
  upcoming: Program | null;
  upcoming_on: string;
  sellers: number[];
}

export default async function ClassesPage({ searchParams }: { searchParams: SearchParams }) {
  await requirePermission("sellers.manage");
  const [t, { m }] = await Promise.all([getT(), readParams(searchParams)]);
  const result = await api<Settings>("/admin/seller-classes");
  if (!result.ok) return <Notice code={result.code} />;
  const { current, upcoming, upcoming_on, sellers } = result.data;
  const program = upcoming ?? current;

  return (
    <>
      <PageHeader title="Classes des vendeurs" />
      <Notice code={m} />
      <p className="mb-6 max-w-prose text-sm text-muted">
        Un vendeur monte dès qu’il atteint les deux minimums dans le trimestre. Il descend d’une
        seule classe s’il en manque un, 15 jours après la fin du trimestre. Montants en dollars
        canadiens.
      </p>

      <section aria-labelledby="repartition" className="mb-8">
        <h2 id="repartition" className="titre-section mb-4">
          Vendeurs actifs dans chaque classe
        </h2>
        <dl className="card grid grid-cols-2 overflow-hidden sm:grid-cols-3 lg:grid-cols-6">
          {current.classes.map((row, index) => (
            <div key={row.key} className="p-4">
              <dt className="break-words text-sm text-muted">
                {row.name}, {Number(row.commission).toLocaleString("fr-CA")} %
              </dt>
              <dd className="text-2xl font-bold tabular-nums">{sellers[index]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <h2 className="titre-section mb-2">Modifier les classes</h2>
      <p className="mb-4 max-w-prose text-sm text-muted">
        {upcoming
          ? `Vous voyez les règles déjà enregistrées pour le ${t.day(upcoming_on)}. Celles d’aujourd’hui restent en vigueur jusque-là.`
          : `Un changement s’applique à partir du ${t.day(upcoming_on)} : les règles du trimestre en cours ne bougent pas.`}
      </p>
      <ClassEditor
        key={JSON.stringify(program)}
        program={program}
        startsOn={t.day(upcoming_on)}
      />
    </>
  );
}
