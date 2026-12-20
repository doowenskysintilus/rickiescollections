import { useT } from "#i18n";

export default function Loading() {
  const t = useT();
  return (
    <div role="status">
      <span className="sr-only">{t("Chargement…")}</span>
      <div className="skeleton h-10 w-56" />
      <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
        {[0, 1, 2, 3].map((card) => (
          <div key={card}>
            <div className="skeleton aspect-[4/5]" />
            <div className="skeleton mt-3 h-4 w-3/4" />
            <div className="skeleton mt-2 h-4 w-1/3" />
          </div>
        ))}
      </div>
    </div>
  );
}
